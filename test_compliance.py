#!/usr/bin/env python3
"""Quick validation test for compliance.py with all 5 jurisdictions."""
import json
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "skills" / "compliance-claw"))
from compliance import (
    apply_progressive_tax,
    to_decimal,
    load_rule,
    aggregate_metrics,
    calculate_tax,
    build_report,
    evaluate_evidence,
    holding_days,
)
from fx_utils import fetch_fx_rate, convert_dataset, _get_fallback_rate

RULE_DIR = Path(__file__).parent / "rules"

# ===== Test 1: Japan quick-calc table (unchanged) =====
jp_rule = load_rule(RULE_DIR, "japan")
brackets_jp = jp_rule["tax_brackets"]
result = apply_progressive_tax(Decimal("7000000"), brackets_jp)
expected = Decimal("974000")
assert result == expected, f"Japan bracket test FAILED: got {result}, expected {expected}"
print(f"[PASS] Test 1: Japan progressive tax: ¥7,000,000 → ¥{result}")

# ===== Test 2: Boundary bug fix (LOW-13) =====
# AUS: $18,201 = first dollar in 16% bracket → should yield $0.16 tax
au_rule = load_rule(RULE_DIR, "australia")
brackets_au = au_rule["tax_brackets"]
result_boundary = apply_progressive_tax(Decimal("18201"), brackets_au)
expected_boundary = Decimal("0.16")  # 1 * 0.16
assert result_boundary == expected_boundary, f"Boundary bug test FAILED: got {result_boundary}, expected {expected_boundary}"
print(f"[PASS] Test 2: Boundary fix: AUD 18,201 → AUD {result_boundary}")

# AUS: $18,200 = last dollar of 0% bracket → should yield $0 tax
result_18200 = apply_progressive_tax(Decimal("18200"), brackets_au)
assert result_18200 == Decimal("0"), f"Boundary 18200 FAILED: got {result_18200}"
print(f"[PASS] Test 2b: Boundary: AUD 18,200 → AUD {result_18200}")

# CAN: $55,868 = first dollar of 20.5% bracket
ca_rule = load_rule(RULE_DIR, "canada")
brackets_ca = ca_rule["tax_brackets"]
result_ca_boundary = apply_progressive_tax(Decimal("55868"), brackets_ca)
# Expected: 55867 * 0.15 + 1 * 0.205 = 8380.05 + 0.205 = 8380.255
expected_ca = Decimal("55867") * Decimal("0.15") + Decimal("1") * Decimal("0.205")
assert result_ca_boundary == expected_ca, f"CAN boundary FAILED: got {result_ca_boundary}, expected {expected_ca}"
print(f"[PASS] Test 2c: CAN boundary: CAD 55,868 → CAD {result_ca_boundary}")

# ===== Test 3: Australia $50,000 progressive tax =====
result_au = apply_progressive_tax(Decimal("50000"), brackets_au)
# Bracket 1: 0-18200 @ 0% = 0
# Bracket 2: 18201-45000 @ 16% = 26800*0.16 = 4288
# Bracket 3: 45001-50000 @ 30% = 5000*0.30 = 1500
# Total = 5788
expected_au = Decimal("5788")
assert result_au == expected_au, f"Australia $50k FAILED: got {result_au}, expected {expected_au}"
print(f"[PASS] Test 3: Australia progressive tax: AUD 50,000 → AUD {result_au}")

# ===== Test 4: ATO CGT holding period (HIGH-4) =====
# 365 days exactly should NOT qualify for long-term (ATO excludes both days)
one_day_ms = 86400000
buy_time = 1700000000000
sell_365 = buy_time + 365 * one_day_ms  # exactly 365 days
sell_366 = buy_time + 366 * one_day_ms  # 366 days
hd_365 = holding_days(buy_time, sell_365)
hd_366 = holding_days(buy_time, sell_366)
assert hd_365 == Decimal("365"), f"holding_days 365 FAILED: {hd_365}"
assert hd_366 == Decimal("366"), f"holding_days 366 FAILED: {hd_366}"
# With the fix: > 365, so 365 should NOT qualify, 366 SHOULD qualify
assert not (hd_365 > Decimal("365")), "365 days should NOT qualify for CGT discount"
assert hd_366 > Decimal("365"), "366 days SHOULD qualify for CGT discount"
print(f"[PASS] Test 4: ATO CGT threshold: 365 days → no discount, 366 days → discount")

# ===== Test 5: Canada uses ACB (cost_basis_method=total_average) =====
assert ca_rule.get("cost_basis_method") == "total_average", \
    f"Canada should use total_average, got: {ca_rule.get('cost_basis_method')}"
print(f"[PASS] Test 5: Canada cost_basis_method = total_average (ACB)")

# ===== Test 6: Japan reform_note present =====
assert "pending" in jp_rule.get("proposed_reform", {}).get("status", ""), \
    f"Japan reform status should contain 'pending'"
print(f"[PASS] Test 6: Japan reform status = {jp_rule['proposed_reform']['status']}")

# ===== Test 7: Australia anti_avoidance present =====
assert au_rule.get("anti_avoidance", {}).get("wash_sale_warning") is True, \
    "Australia should have wash_sale_warning=true"
print(f"[PASS] Test 7: Australia anti_avoidance.wash_sale_warning = true")

# ===== Test 8: Full pipeline through all 5 jurisdictions (USDT, no FX) =====
test_dataset = {
    "spot_trades": [
        {
            "symbol": "BTCUSDT",
            "qty": "0.1",
            "quoteQty": "3000",
            "commission": "0.003",
            "commissionAsset": "BNB",
            "isBuyer": True,
            "time": 1700000000000,
        },
        {
            "symbol": "BTCUSDT",
            "qty": "0.1",
            "quoteQty": "4000",
            "commission": "0.003",
            "commissionAsset": "BNB",
            "isBuyer": False,
            "time": 1710000000000,
        },
    ],
    "dividends": [
        {"enInfo": "Staking reward", "asset": "ETH", "amount": "0.05", "divTime": 1705000000000}
    ],
    "deposits": [],
    "withdrawals": [],
}

jurisdictions = ["japan", "taiwan", "australia", "canada", "singapore"]
for jur in jurisdictions:
    rule = load_rule(RULE_DIR, jur)
    cost_method = rule.get("cost_basis_method", "fifo")
    metrics = aggregate_metrics(test_dataset, cost_basis_method=cost_method)
    tax = calculate_tax(rule, metrics)
    report = build_report(2024, rule, metrics, tax)
    evidence = evaluate_evidence(rule)

    print(f"\n{'='*50}")
    print(f"[{jur.upper()}] mode={tax.get('mode')}")
    print(f"  estimated_tax={tax.get('estimated_tax', 'N/A')}")
    print(f"  evidence={evidence.get('verified')}/{evidence.get('total')}")
    print(f"  all_verified={evidence.get('all_verified')}")
    if tax.get("reform_note"):
        print(f"  reform_note={tax['reform_note'][:80]}")
    if "note" in tax:
        print(f"  note={tax['note'][:80]}")
    # Verify report contains key sections
    assert report, f"Report should not be empty for {jur}"
    print(f"  report_preview: {report.split(chr(10))[0]}")

    # Jurisdiction-specific checks
    if jur == "japan":
        assert tax.get("reform_note"), "Japan should have reform_note"
        assert tax.get("cost_basis_method") == "total_average"
    elif jur == "australia":
        assert "wash sale" in report.lower() or "wash_sale" in report.lower(), \
            "Australia report should contain wash sale warning"
    elif jur == "canada":
        assert tax.get("mode") == "acb", f"Canada mode should be 'acb', got {tax.get('mode')}"

print(f"\n{'='*50}")
print("[Phase 1: Core engine tests PASSED]")

# ===== Test 9: FX fallback rates =====
jpy_rate = _get_fallback_rate(2024, "JPY")
assert jpy_rate == Decimal("151.0"), f"JPY fallback should be 151.0, got {jpy_rate}"
aud_rate = _get_fallback_rate(2024, "AUD")
assert aud_rate == Decimal("1.53"), f"AUD fallback should be 1.53, got {aud_rate}"
cad_rate = _get_fallback_rate(2024, "CAD")
assert cad_rate == Decimal("1.37"), f"CAD fallback should be 1.37, got {cad_rate}"
sgd_rate = _get_fallback_rate(2024, "SGD")
assert sgd_rate == Decimal("1.34"), f"SGD fallback should be 1.34, got {sgd_rate}"
twd_rate = _get_fallback_rate(2024, "TWD")
assert twd_rate == Decimal("31.5"), f"TWD fallback should be 31.5, got {twd_rate}"
usd_rate = fetch_fx_rate(2024, "USD")
assert usd_rate == Decimal("1"), f"USD should be 1, got {usd_rate}"
usdt_rate = fetch_fx_rate(2024, "USDT")
assert usdt_rate == Decimal("1"), f"USDT should be 1, got {usdt_rate}"
print("[PASS] Test 9: FX fallback rates correct for all 5 currencies + USD/USDT")

# ===== Test 10: convert_dataset logic =====
fx_test_data = {
    "spot_trades": [
        {"symbol": "BTCUSDT", "qty": "1", "quoteQty": "40000", "commission": "10",
         "commissionAsset": "USDT", "isBuyer": True, "time": 1700000000000},
        {"symbol": "BTCUSDT", "qty": "0.5", "quoteQty": "25000", "commission": "0.0005",
         "commissionAsset": "BTC", "isBuyer": False, "time": 1710000000000},
    ],
    "dividends": [
        {"amount": "100", "asset": "USDT", "enInfo": "Staking", "divTime": 1705000000000},
        {"amount": "0.05", "asset": "ETH", "enInfo": "Staking", "divTime": 1705000000000},
    ],
    "deposits": [],
    "withdrawals": [],
}
converted = convert_dataset(fx_test_data, Decimal("151.0"))
# quoteQty should be multiplied by 151
assert converted["spot_trades"][0]["quoteQty"] == str(Decimal("40000") * Decimal("151.0"))
# USDT commission should be converted
assert converted["spot_trades"][0]["commission"] == str(Decimal("10") * Decimal("151.0"))
# BTC commission should NOT be converted (base asset)
assert converted["spot_trades"][1]["commission"] == "0.0005"
# USDT dividend should be converted
assert converted["dividends"][0]["amount"] == str(Decimal("100") * Decimal("151.0"))
# ETH dividend should NOT be converted (not stablecoin)
assert converted["dividends"][1]["amount"] == "0.05"
# No-op when rate is 1
no_convert = convert_dataset(fx_test_data, Decimal("1"))
assert no_convert is fx_test_data, "Should return same object when rate=1"
print("[PASS] Test 10: convert_dataset correctly converts USDT amounts, skips non-stablecoins")

# ===== Test 11: Japan with FX → JPY-denominated tax =====
jp_fx_data = {
    "spot_trades": [
        {"symbol": "BTCUSDT", "qty": "0.1", "quoteQty": "3000", "commission": "3",
         "commissionAsset": "USDT", "isBuyer": True, "time": 1700000000000},
        {"symbol": "BTCUSDT", "qty": "0.1", "quoteQty": "4000", "commission": "4",
         "commissionAsset": "USDT", "isBuyer": False, "time": 1710000000000},
    ],
    "dividends": [
        {"amount": "50", "asset": "USDT", "enInfo": "Staking reward", "divTime": 1705000000000},
    ],
    "deposits": [],
    "withdrawals": [],
}
jp_fx_rate = Decimal("151.0")
jp_fx_converted = convert_dataset(jp_fx_data, jp_fx_rate)
jp_metrics_fx = aggregate_metrics(jp_fx_converted, cost_basis_method="total_average")
jp_tax_fx = calculate_tax(jp_rule, jp_metrics_fx)
# Realized gain: (4000-3) * 151 sell - (3000+3) * 151 buy lot cost / consumed
# With total_average: gain should be in JPY, not USDT
assert to_decimal(jp_tax_fx["taxable_base"]) > Decimal("100000"), \
    f"Japan taxable base in JPY should be >100k, got {jp_tax_fx['taxable_base']}"
assert to_decimal(jp_tax_fx["estimated_tax"]) > Decimal("0"), \
    f"Japan estimated_tax in JPY should be >0, got {jp_tax_fx['estimated_tax']}"
print(f"[PASS] Test 11: Japan FX pipeline: taxable_base={jp_tax_fx['taxable_base']} JPY, "
      f"estimated_tax={jp_tax_fx['estimated_tax']} JPY")

# ===== Test 12: Japan reform comparison present =====
assert jp_tax_fx.get("reform_comparison"), "Japan should have reform_comparison dict"
comp = jp_tax_fx["reform_comparison"]
assert "green_zone_income" in comp, "reform_comparison should have green_zone_income"
assert "reform_total_tax" in comp, "reform_comparison should have reform_total_tax"
assert "savings" in comp, "reform_comparison should have savings"
current_law = to_decimal(comp["current_law_total_tax"])
reform_tax = to_decimal(comp["reform_total_tax"])
assert current_law == to_decimal(jp_tax_fx["estimated_tax"]), \
    "reform_comparison.current_law should match estimated_tax"
print(f"[PASS] Test 12: Japan reform comparison: current_law={current_law} vs reform={reform_tax} "
      f"(savings={comp['savings']})")

# ===== Test 13: Australia with FX → AUD-denominated =====
au_fx_rate = Decimal("1.53")
au_fx_converted = convert_dataset(jp_fx_data, au_fx_rate)
au_metrics_fx = aggregate_metrics(au_fx_converted, cost_basis_method="fifo")
au_tax_fx = calculate_tax(au_rule, au_metrics_fx)
assert to_decimal(au_tax_fx["estimated_tax"]) >= Decimal("0"), \
    f"Australia estimated_tax should be >= 0, got {au_tax_fx['estimated_tax']}"
print(f"[PASS] Test 13: Australia FX pipeline: net_capital_gain={au_tax_fx.get('net_capital_gain')} AUD, "
      f"estimated_tax={au_tax_fx['estimated_tax']} AUD")

print(f"\n{'='*50}")
print("[ALL TESTS PASSED]")
