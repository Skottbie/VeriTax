#!/usr/bin/env python3
"""OptimizerClaw — TLH (Tax-Loss Harvesting) Strategy Engine.

Identifies unrealized losses, checks wash sale eligibility,
estimates tax savings, and generates action plans.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

# Add compliance-claw and scanner-claw to path for reuse
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "compliance-claw"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scanner-claw"))
from compliance import load_dataset, load_rule, aggregate_metrics, to_decimal, apply_progressive_tax
from price_utils import fetch_current_prices, fetch_prices_binance
from binance_web3_utils import query_token_audit, query_token_info, fetch_trading_signal, fetch_market_rank
from monitor_config import load_config, save_config, find_position, is_in_wash_sale_cooldown
from scanner import fetch_spot_balances, fetch_recent_trades, place_spot_order


# Jurisdictions where TLH is applicable
TLH_JURISDICTIONS = {"japan", "australia", "canada"}


def scan_unrealized_losses(
    acb_positions: list[dict],
    prices: dict[str, Decimal],
    threshold: float = 100,
) -> list[dict]:
    """Identify positions with unrealized losses exceeding threshold.

    Args:
        acb_positions: From aggregate_metrics() — [{asset, units, cost, acb_per_unit}].
        prices: Current market prices in USD — {asset: Decimal}.
        threshold: Minimum absolute loss in USD to include.

    Returns:
        List of loss candidates sorted by loss (largest first).
    """
    candidates = []
    for pos in acb_positions:
        asset = pos["asset"]
        units = to_decimal(pos["units"])
        cost = to_decimal(pos["cost"])
        if units <= 0:
            continue
        current_price = prices.get(asset, Decimal("0"))
        if current_price <= 0:
            continue
        market_value = units * current_price
        pnl = market_value - cost
        if pnl >= 0:
            continue  # Not a loss
        if abs(pnl) < Decimal(str(threshold)):
            continue  # Below threshold
        candidates.append({
            "asset": asset,
            "units": str(units),
            "cost_basis": str(cost),
            "acb_per_unit": pos.get("acb_per_unit", "0"),
            "current_price": str(current_price),
            "market_value": str(market_value),
            "unrealized_pnl": str(pnl),
            "pnl_pct": str((pnl / cost * Decimal("100")).quantize(Decimal("0.01"))) if cost > 0 else "0",
        })
    candidates.sort(key=lambda x: to_decimal(x["unrealized_pnl"]))
    return candidates


def check_wash_sale(jurisdiction: str, rule: dict) -> dict:
    """Check wash sale / anti-avoidance rules for a jurisdiction.

    Returns:
        Dict with eligibility info and warnings.
    """
    if jurisdiction == "japan":
        return {
            "eligible": True,
            "restriction": "none",
            "cooldown_days": 0,
            "warning": None,
            "note": "日本には wash sale rule なし。即時回購可能。",
        }
    if jurisdiction == "australia":
        anti = rule.get("anti_avoidance", {})
        return {
            "eligible": True,
            "restriction": "substance_over_form",
            "cooldown_days": 0,
            "warning": anti.get("note", "ATO Part IVA anti-avoidance may apply to wash sales."),
            "note": "ATO does not have a formal wash sale rule, but Part IVA general anti-avoidance provisions apply. Use substitute assets recommended.",
        }
    if jurisdiction == "canada":
        days = rule.get("rules", {}).get("superficial_loss_days", 30)
        return {
            "eligible": False,
            "restriction": "superficial_loss",
            "cooldown_days": days,
            "warning": f"ITA s.54: loss denied if same property reacquired within {days} days. Use substitute asset or wait {days} days.",
            "note": f"Superficial loss rule: {days}-day cooldown or use non-identical substitute asset.",
        }
    return {"eligible": False, "restriction": "unknown", "cooldown_days": 0, "warning": "Unknown jurisdiction"}


def check_pre_sale_window(jurisdiction: str, asset: str, days: int = 30) -> dict:
    """Check Canada superficial loss pre-sale window (design.md §7.3.5).

    For Canada: checks if the same asset was bought within the last 30 days.
    If so, selling now would trigger superficial loss rule.
    Other jurisdictions: no pre-sale check needed.

    Args:
        jurisdiction: Tax jurisdiction code.
        asset: Asset symbol (e.g., "ETH").
        days: Pre-sale window days (default 30 for Canada).

    Returns:
        Dict with has_recent_buy, trades_found, warning.
    """
    if jurisdiction.lower() not in ("canada", "ca"):
        return {"has_recent_buy": False, "trades_found": 0, "warning": None}

    import time

    symbol = f"{asset}USDT"
    now_ms = int(time.time() * 1000)
    window_start_ms = now_ms - (days * 24 * 60 * 60 * 1000)

    try:
        recent_trades = fetch_recent_trades(symbol, window_start_ms, testnet=False)
        recent_buys = [t for t in recent_trades if t.get("isBuyer", False)]
    except Exception:
        return {"has_recent_buy": False, "trades_found": 0, "warning": "Failed to check pre-sale window"}

    if recent_buys:
        return {
            "has_recent_buy": True,
            "trades_found": len(recent_buys),
            "warning": f"⚠ Superficial loss: {len(recent_buys)} buy(s) of {asset} in last {days} days. "
                       f"Selling now may trigger ITA §54 denial. Consider waiting or using substitute.",
        }
    return {"has_recent_buy": False, "trades_found": 0, "warning": None}


def estimate_tax_savings(
    total_harvestable_loss: Decimal,
    jurisdiction: str,
    rule: dict,
) -> dict:
    """Estimate tax savings from harvesting losses.

    Uses marginal tax rate for each jurisdiction to calculate
    approximate tax reduction.
    """
    if total_harvestable_loss >= 0:
        return {"estimated_tax_reduction": "0", "marginal_rate": "0", "note": "No losses to harvest."}

    loss = abs(total_harvestable_loss)

    if jurisdiction == "japan":
        # Japan: 雑所得 progressive + 住民税10% + 復興2.1%
        # Marginal rate depends on income level. Use top bracket as conservative estimate.
        surcharges = rule.get("surcharges", {})
        resident_rate = to_decimal(surcharges.get("resident_tax_rate", "0.10"))
        reconstruction_rate = to_decimal(surcharges.get("reconstruction_surcharge_rate", "0.021"))
        brackets = rule.get("tax_brackets", [])
        # Use highest bracket rate as marginal estimate
        top_rate = to_decimal(brackets[-1].get("rate", "0.45")) if brackets else Decimal("0.45")
        effective = top_rate * (Decimal("1") + reconstruction_rate) + resident_rate
        reduction = loss * effective
        return {
            "estimated_tax_reduction": str(reduction.quantize(Decimal("0.01"))),
            "marginal_rate": str(effective),
            "note": f"Marginal: income_tax {top_rate} × (1+{reconstruction_rate}) + resident {resident_rate} = {effective}. Actual savings depend on your total income bracket.",
        }

    if jurisdiction == "australia":
        # Australia: CGT offset. Loss reduces net capital gain.
        # Use 30% marginal bracket as estimate (middle bracket).
        brackets = rule.get("tax_brackets", [])
        medicare = to_decimal(rule.get("rates", {}).get("medicare_levy", "0.02"))
        marginal = Decimal("0.30")  # Common mid-bracket
        effective = marginal + medicare
        reduction = loss * effective
        return {
            "estimated_tax_reduction": str(reduction.quantize(Decimal("0.01"))),
            "marginal_rate": str(effective),
            "note": f"Estimated at {marginal} marginal rate + {medicare} Medicare levy. Actual depends on total income.",
        }

    if jurisdiction == "canada":
        # Canada: 50% inclusion × marginal federal rate
        inclusion = to_decimal(rule.get("rates", {}).get("inclusion_rate", "0.5"))
        marginal = Decimal("0.205")  # Second bracket (common)
        taxable_loss = loss * inclusion
        reduction = taxable_loss * marginal
        return {
            "estimated_tax_reduction": str(reduction.quantize(Decimal("0.01"))),
            "marginal_rate": str(marginal),
            "inclusion_rate": str(inclusion),
            "taxable_loss_after_inclusion": str(taxable_loss),
            "note": f"Loss × {inclusion} inclusion × {marginal} federal marginal. Provincial tax savings additional.",
        }

    return {"estimated_tax_reduction": "0", "marginal_rate": "0", "note": "Unknown jurisdiction"}


# Substitute asset mapping for same-sector exposure without triggering wash sale
_SUBSTITUTES = {
    "BTC": ["WBTC", "BTCB"],
    "ETH": ["stETH", "WETH"],
    "SOL": ["JitoSOL", "mSOL"],
    "BNB": ["CAKE", "XVS"],
    "AVAX": ["JOE", "GMX"],
    "MATIC": ["AAVE", "LINK"],
}


def suggest_substitutes(asset: str) -> list[str]:
    """Suggest substitute assets to maintain sector exposure after selling.

    Attempts Binance Web3 Skills (query-token-audit, query-token-info) for
    real-time safety screening. Falls back to static mapping when unavailable.
    """
    candidates = _SUBSTITUTES.get(asset.upper(), [])
    if not candidates:
        return []

    # Try to filter via Binance Web3 audit (graceful fallback)
    safe = []
    for sub in candidates:
        audit = query_token_audit("56", sub)  # BSC chain_id=56 default
        if audit.get("source") == "binance-web3":
            if audit.get("is_safe") is True:
                safe.append(sub)
            # Skip unsafe tokens
        else:
            # API unavailable — include all static candidates
            safe.append(sub)
    return safe if safe else candidates


def build_tlh_plan(
    losses: list[dict],
    wash_sale: dict,
    savings: dict,
    jurisdiction: str,
    config: dict | None = None,
) -> dict:
    """Build a complete TLH action plan with per-asset actions.

    Includes substitute suggestions and Launchpool Hook.
    """
    actions = []
    for loss in losses:
        asset = loss["asset"]
        subs = suggest_substitutes(asset)
        # Apply substitute_blacklist from monitor_config if available
        if config:
            pos = find_position(config, asset)
            blacklist = pos.get("substitute_blacklist", []) if pos else []
            subs = [s for s in subs if s not in blacklist]
        action = {
            "action": "SELL",
            "asset": asset,
            "units": loss["units"],
            "unrealized_pnl": loss["unrealized_pnl"],
            "pnl_pct": loss["pnl_pct"],
            "substitutes": subs,
        }
        if wash_sale.get("restriction") == "superficial_loss":
            action["warning"] = f"Wait {wash_sale['cooldown_days']} days before repurchasing {asset}, or use substitute: {', '.join(subs) if subs else 'N/A'}"
        elif wash_sale.get("restriction") == "substance_over_form":
            action["warning"] = "Ensure economic substance — use substitute asset to avoid Part IVA challenge."
        actions.append(action)

    # Launchpool Hook (AC-8)
    launchpool_hook = (
        "💡 Launchpool Tip: After selling loss positions, consider staking proceeds "
        "into Binance Launchpool for yield while maintaining market exposure. "
        "Use `binance/spot` skill to check active Launchpool events."
    )

    # Trading signal check (Binance Web3 integration)
    timing_note = None
    if losses:
        top_asset = losses[0]["asset"]
        signal = fetch_trading_signal(top_asset)
        if signal.get("source") == "binance-web3" and signal.get("signals"):
            timing_note = f"Trading signal data available for {top_asset}. Review before executing."
        elif signal.get("note"):
            timing_note = signal["note"]

    plan = {
        "jurisdiction": jurisdiction,
        "total_harvestable_loss": str(sum(to_decimal(l["unrealized_pnl"]) for l in losses)),
        "estimated_tax_savings": savings.get("estimated_tax_reduction", "0"),
        "wash_sale_status": wash_sale,
        "actions": actions,
        "launchpool_hook": launchpool_hook,
        "timing_note": timing_note,
        "disclaimer": "This is an estimate only. Consult a qualified tax advisor before executing trades.",
    }
    return plan


def tlh_decision(triggered: list[dict], jurisdiction: str, config: dict) -> dict:
    """TLH decision logic — step3 in design.md §7.3.

    Called by OpenClaw sessions_spawn(Pro) when monitor_check triggers.
    Validates loss persistence, checks wash sale, audits substitutes.

    Args:
        triggered: List of triggered candidates from monitor_check.
        jurisdiction: Tax jurisdiction code.
        config: Current monitor_config.

    Returns:
        Decision dict with recommended actions or skip reasons.
    """
    decisions = []
    rule_dir = Path(__file__).resolve().parent.parent.parent / "rules"
    rule = load_rule(rule_dir, jurisdiction)

    for candidate in triggered:
        symbol = candidate["symbol"]
        pnl = candidate["unrealized_pnl"]
        in_cooldown = candidate.get("wash_sale_cooldown", False)

        # Skip if in wash sale cooldown
        if in_cooldown:
            decisions.append({
                "symbol": symbol,
                "action": "skip",
                "reason": f"wash_sale_cooldown active for {symbol}",
            })
            continue

        # Canada: check pre-sale window
        if jurisdiction.lower() in ("canada", "ca"):
            pre_check = check_pre_sale_window(jurisdiction, symbol)
            if pre_check.get("has_recent_buy"):
                decisions.append({
                    "symbol": symbol,
                    "action": "skip",
                    "reason": pre_check["warning"],
                })
                continue

        # Find substitute (use static mapping as fallback)
        pos = find_position(config, symbol)
        sector = pos.get("asset_sector", "") if pos else ""
        blacklist = pos.get("substitute_blacklist", []) if pos else []
        substitutes = suggest_substitutes(symbol)
        # Filter blacklist
        substitutes = [s for s in substitutes if s not in blacklist]

        # Estimate tax savings for this position
        total_loss = Decimal(str(pnl))
        savings = estimate_tax_savings(total_loss, jurisdiction, rule)

        decisions.append({
            "symbol": symbol,
            "action": "recommend_sell",
            "unrealized_pnl": pnl,
            "pnl_pct": candidate.get("pnl_pct"),
            "substitutes": substitutes[:3],
            "estimated_tax_savings": savings.get("estimated_tax_reduction", "0"),
            "sector": sector,
        })

    return {
        "ok": True,
        "step": "step3_decision",
        "jurisdiction": jurisdiction,
        "decisions": decisions,
        "total_candidates": len(triggered),
        "actionable": len([d for d in decisions if d["action"] == "recommend_sell"]),
        "skipped": len([d for d in decisions if d["action"] == "skip"]),
    }


def update_tlh_state(
    sell_asset: str,
    buy_asset: str,
    sell_qty: float,
    sell_price: float,
    buy_price: float,
    loss_amount: float,
    jurisdiction: str,
    config: dict,
    config_path=None,
) -> dict:
    """Atomic TLH execution state update (design.md §7.3.6 Steps C-E).

    Called AFTER Binance Spot Skill completes Steps A (sell) and B (buy).
    This function handles Steps C (cost basis), D (config), E (notify).

    Args:
        sell_asset: Asset sold (e.g., "ETH").
        buy_asset: Substitute bought (e.g., "AVAX").
        sell_qty: Quantity sold.
        sell_price: Execution price of sell order.
        buy_price: Execution price of buy order.
        loss_amount: Realized loss (negative number).
        jurisdiction: Tax jurisdiction.
        config: Current monitor_config dict.
        config_path: Path to config file (None = default).

    Returns:
        Execution result with status and details.
    """
    from monitor_config import (
        remove_position, upsert_position, add_executed_tlh,
        save_config, make_position_entry,
    )

    now = datetime.now(timezone.utc)
    wash_days = {"ca": 30, "gb": 30}.get(jurisdiction.lower(), 0)
    wash_sale_end = None
    if wash_days > 0:
        from datetime import timedelta
        wash_sale_end = (now + timedelta(days=wash_days)).isoformat()

    try:
        # Step C: Update cost basis — remove old, add new
        remove_position(config, sell_asset)

        # Buy qty (approximate: same USD value at buy_price)
        buy_qty = (sell_qty * sell_price) / buy_price if buy_price > 0 else 0

        new_pos = make_position_entry(
            symbol=buy_asset,
            quantity=buy_qty,
            cost_basis_unit=buy_price,
            asset_sector=_get_sector_for_asset(sell_asset, config),
        )
        if wash_sale_end:
            new_pos["wash_sale_cooldown_until"] = wash_sale_end

        # Step D: Update config
        upsert_position(config, new_pos)

        add_executed_tlh(config, {
            "symbol": sell_asset,
            "executed_at": now.isoformat(),
            "loss_harvested": loss_amount,
            "substitute": buy_asset,
            "sell_qty": sell_qty,
            "sell_price": sell_price,
            "buy_qty": buy_qty,
            "buy_price": buy_price,
            "wash_sale_end": wash_sale_end,
        })

        save_config(config, config_path)

        # Step E: Notification message (stdout → cron announce → TG)
        msg = (
            f"✅ TLH 执行完成\n"
            f"  卖出: {sell_qty} {sell_asset} @ {sell_price}\n"
            f"  买入: {buy_qty:.6f} {buy_asset} @ {buy_price}\n"
            f"  实现亏损: {loss_amount} USD\n"
        )
        if wash_sale_end:
            msg += f"  Wash sale 冷却至: {wash_sale_end[:10]}\n"
        print(msg)

        return {
            "ok": True,
            "step": "step3.1_executed",
            "sell": {"asset": sell_asset, "qty": sell_qty, "price": sell_price},
            "buy": {"asset": buy_asset, "qty": buy_qty, "price": buy_price},
            "loss_harvested": loss_amount,
            "wash_sale_end": wash_sale_end,
        }

    except Exception as exc:
        # Failure handling: mark state dirty
        config.setdefault("_state_dirty", True)
        try:
            save_config(config, config_path)
        except Exception:
            pass
        print(f"⚠ TLH 状态更新失败: {exc}")
        return {"ok": False, "error": str(exc), "status": "partial_executed"}


def _get_sector_for_asset(asset: str, config: dict) -> str:
    """Get asset sector from config or return empty string."""
    from monitor_config import find_position
    pos = find_position(config, asset)
    return pos.get("asset_sector", "") if pos else ""


def monitor_check(args) -> int:
    """Single TLH monitor check cycle (design.md §7.3 step2).

    Reads monitor_config.json → fetches current spot balances + prices →
    calculates unrealized PnL → compares against thresholds →
    returns triggered candidates (if any).

    This function runs as Flash (0.33x) in cron. When thresholds trigger,
    the caller (OpenClaw cron) spawns Pro for decision (step3).
    """
    config_path = Path(args.config) if args.config else None
    config = load_config(config_path)

    positions = config.get("positions_watch", [])
    if not positions:
        if args.as_json:
            print(json.dumps({"ok": True, "triggered": [], "message": "No positions to monitor."}))
        else:
            print("[Optimizer-Monitor] No positions to monitor.")
        return 0

    # Step 2a: Fetch current spot balances (or load demo overrides)
    demo_balances_env = os.getenv("VERITAX_DEMO_BALANCES", "")
    demo_prices_env = os.getenv("VERITAX_DEMO_PRICES", "")
    demo_mode = os.getenv("VERITAX_DEMO", "") == "1"

    if demo_mode and demo_balances_env:
        try:
            demo_bal = json.loads(demo_balances_env)
            balances = [{"asset": k, "total": str(v)} for k, v in demo_bal.items()]
            print("[Optimizer-Monitor] DEMO balances loaded", flush=True)
        except json.JSONDecodeError:
            print("[Optimizer-Monitor] DEMO balances JSON invalid, falling back to API")
            balances = fetch_spot_balances(testnet=False, omit_zero=True)
    elif demo_mode:
        # Demo mode but no balance/price data provided → graceful termination
        print("[Optimizer-Monitor] DEMO: no more price data available. Demo monitoring cycle complete.", flush=True)
        result = {
            "ok": True,
            "mode": "monitor",
            "checked": 0,
            "triggered": [],
            "message": "Demo: no more price data available. Demo monitoring cycle complete.",
        }
        if args.as_json:
            print(json.dumps(result))
        return 0
    else:
        try:
            balances = fetch_spot_balances(testnet=False, omit_zero=True)
        except Exception as exc:
            print(f"[Optimizer-Monitor] Failed to fetch balances: {exc}")
            return 1

    balance_map = {b["asset"]: float(b["total"]) for b in balances}

    # Step 2b: Fetch current prices for all watched assets (or load demo overrides)
    watched_assets = [p["symbol"] for p in positions]
    if demo_mode and demo_prices_env:
        try:
            demo_px = json.loads(demo_prices_env)
            prices = {k: Decimal(str(v)) for k, v in demo_px.items()}
            print("[Optimizer-Monitor] DEMO prices loaded", flush=True)
        except json.JSONDecodeError:
            print("[Optimizer-Monitor] DEMO prices JSON invalid, falling back to API")
            prices = fetch_prices_binance(watched_assets)
    else:
        prices = fetch_prices_binance(watched_assets)

    # Step 2c: Calculate unrealized PnL and compare thresholds
    triggered = []
    all_clear = []

    for pos in positions:
        symbol = pos["symbol"]
        stored_qty = float(pos.get("quantity", 0))
        cost_unit = Decimal(str(pos.get("cost_basis_unit", 0)))
        threshold_pnl = float(pos.get("tlh_threshold_pnl", -500))
        threshold_pct = float(pos.get("tlh_threshold_pct", -15))

        current_qty = balance_map.get(symbol, 0.0)
        current_price = prices.get(symbol, Decimal("0"))

        if current_price <= 0 or current_qty <= 0:
            all_clear.append({"symbol": symbol, "reason": "no_balance_or_price"})
            continue

        # Detect quantity change (design.md §7.3.1 incremental sync)
        qty_changed = abs(current_qty - stored_qty) > 1e-8

        # Calculate unrealized PnL
        market_value = current_price * Decimal(str(current_qty))
        cost_total = cost_unit * Decimal(str(current_qty))
        unrealized_pnl = float(market_value - cost_total)
        pnl_pct = (unrealized_pnl / float(cost_total) * 100) if float(cost_total) > 0 else 0.0

        # Check thresholds
        pnl_triggered = unrealized_pnl <= threshold_pnl
        pct_triggered = pnl_pct <= threshold_pct

        if pnl_triggered or pct_triggered:
            # Check wash sale cooldown
            in_cooldown = is_in_wash_sale_cooldown(config, symbol)
            triggered.append({
                "symbol": symbol,
                "current_qty": current_qty,
                "current_price": str(current_price),
                "cost_basis_unit": str(cost_unit),
                "unrealized_pnl": round(unrealized_pnl, 2),
                "pnl_pct": round(pnl_pct, 2),
                "threshold_pnl": threshold_pnl,
                "threshold_pct": threshold_pct,
                "pnl_triggered": pnl_triggered,
                "pct_triggered": pct_triggered,
                "qty_changed": qty_changed,
                "wash_sale_cooldown": in_cooldown,
            })
        else:
            all_clear.append({"symbol": symbol, "unrealized_pnl": round(unrealized_pnl, 2)})

    # Update last_evaluated
    config["last_evaluated"] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "results": {
            "checked": len(positions),
            "triggered": len(triggered),
            "all_clear": len(all_clear),
        },
    }
    save_config(config, config_path)

    # Output
    result = {
        "ok": True,
        "mode": "monitor",
        "checked": len(positions),
        "triggered": triggered,
        "all_clear": all_clear,
    }

    # Compute step_hash for audit chain
    import hashlib as _hl
    result["step_hash"] = _hl.sha256(
        json.dumps(result, sort_keys=True).encode()
    ).hexdigest()

    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        if triggered:
            print(f"[Optimizer-Monitor] ⚠ {len(triggered)} TLH candidate(s) triggered:")
            for t in triggered:
                cooldown_note = " (WASH SALE COOLDOWN)" if t["wash_sale_cooldown"] else ""
                print(f"  • {t['symbol']}: PnL={t['unrealized_pnl']} USD ({t['pnl_pct']}%){cooldown_note}")
        else:
            print(f"[Optimizer-Monitor] All clear. {len(positions)} positions checked.")

    return 0


def execute_tlh(args) -> int:
    """Simulate TLH execution: sell loss assets + buy substitutes.

    In demo mode, this produces a simulated execution report.
    In real mode, this would place orders via Binance spot skills.
    """
    if not args.dataset:
        print("[Optimizer-Execute] error: --dataset is required for execute mode")
        return 1

    # Parse price overrides
    price_overrides = None
    if args.prices:
        try:
            price_overrides = json.loads(args.prices)
        except json.JSONDecodeError:
            print("[Optimizer-Execute] error: invalid --prices JSON")
            return 1

    # Parse --actions whitelist (from analyze output)
    allowed_assets = None
    if args.actions:
        try:
            allowed_assets = set(a.upper() for a in json.loads(args.actions))
        except (json.JSONDecodeError, TypeError):
            print("[Optimizer-Execute] error: invalid --actions JSON (expected list of asset symbols)")
            return 1

    # Load dataset + compute positions
    loaded = load_dataset(Path(args.dataset))
    rule_dir = Path(__file__).resolve().parent.parent.parent / "rules"
    rule = load_rule(rule_dir, args.jurisdiction)
    cost_method = rule.get("cost_basis_method", "fifo")
    metrics = aggregate_metrics(loaded["data"], cost_basis_method=cost_method)
    acb_positions = metrics.get("acb_positions", [])

    assets = [p["asset"] for p in acb_positions]
    # Also include potential substitutes so their prices are available
    for a in list(assets):
        assets.extend(suggest_substitutes(a))
    assets = list(set(assets))
    prices = fetch_current_prices(assets, overrides=price_overrides)

    # Scan losses
    losses = scan_unrealized_losses(acb_positions, prices, threshold=args.threshold)

    # Filter by --actions whitelist if provided
    if allowed_assets is not None:
        losses = [l for l in losses if l["asset"].upper() in allowed_assets]

    if not losses:
        result = {"ok": True, "mode": "execute", "executed": [], "message": "No losses to execute."}
        if args.as_json:
            print(json.dumps(result, ensure_ascii=False))
        else:
            print("[Optimizer-Execute] No losses to execute.")
        return 0

    # Load monitor config for substitute blacklist
    config = None
    try:
        config_path = Path(args.config) if args.config else None
        config = load_config(config_path)
    except Exception:
        pass

    # Collect all assets being sold (to prevent circular substitute conflicts)
    sell_assets = {l["asset"].upper() for l in losses}

    # Simulate execution
    executed = []
    for loss in losses:
        asset = loss["asset"]
        qty = float(loss["units"])
        sell_price = float(loss["current_price"])
        realized_loss = float(loss["unrealized_pnl"])

        # Pick a substitute (same sector, filtered by blacklist + sell conflict)
        subs = suggest_substitutes(asset)
        if config:
            pos = find_position(config, asset)
            blacklist = pos.get("substitute_blacklist", []) if pos else []
            subs = [s for s in subs if s not in blacklist]
        # Filter out any substitute that is itself being sold in this batch
        subs = [s for s in subs if s.upper() not in sell_assets]
        substitute = subs[0] if subs else "USDT"
        sub_price = float(prices.get(substitute.upper(), Decimal("1"))) if substitute != "USDT" else 1.0
        sub_qty = round((qty * sell_price) / sub_price, 2) if sub_price > 0 else 0

        entry = {
            "action": "SELL",
            "asset": asset,
            "quantity": qty,
            "price": sell_price,
            "proceeds": round(qty * sell_price, 2),
            "realized_loss": round(realized_loss, 2),
            "substitute": {
                "action": "BUY",
                "asset": substitute,
                "quantity": sub_qty,
                "price": sub_price,
                "cost": round(sub_qty * sub_price, 2),
            },
        }

        # Real order placement via Binance Spot API (binance/spot skill)
        if getattr(args, "confirm", False):
            testnet = getattr(args, "testnet", False)
            try:
                sell_order = place_spot_order(
                    symbol=f"{asset}USDT", side="SELL",
                    quantity=qty, testnet=testnet,
                )
                entry["sell_order"] = sell_order
                actual_sell_price = float(sell_order.get("fills", [{}])[0].get("price", sell_price))
                print(f"[Optimizer-Execute] ✅ SELL {qty} {asset} filled @ {actual_sell_price}", flush=True)
            except Exception as exc:
                entry["sell_order"] = {"error": str(exc)}
                print(f"[Optimizer-Execute] ❌ SELL {asset} failed: {exc}", flush=True)
                executed.append(entry)
                continue

            if substitute != "USDT":
                try:
                    buy_order = place_spot_order(
                        symbol=f"{substitute}USDT", side="BUY",
                        quantity=sub_qty, testnet=testnet,
                    )
                    entry["substitute"]["buy_order"] = buy_order
                    actual_buy_price = float(buy_order.get("fills", [{}])[0].get("price", sub_price))
                    print(f"[Optimizer-Execute] ✅ BUY {sub_qty} {substitute} filled @ {actual_buy_price}", flush=True)
                except Exception as exc:
                    entry["substitute"]["buy_order"] = {"error": str(exc)}
                    print(f"[Optimizer-Execute] ⚠ BUY {substitute} failed: {exc}", flush=True)

            # Post-trade state update (design.md §7.3.6 Steps C-E)
            if config is not None:
                actual_sell = float(entry.get("sell_order", {}).get("fills", [{}])[0].get("price", sell_price))
                actual_buy = float(entry.get("substitute", {}).get("buy_order", {}).get("fills", [{}])[0].get("price", sub_price)) if substitute != "USDT" else 1.0
                update_tlh_state(
                    sell_asset=asset, buy_asset=substitute,
                    sell_qty=qty, sell_price=actual_sell,
                    buy_price=actual_buy, loss_amount=realized_loss,
                    jurisdiction=args.jurisdiction, config=config,
                    config_path=Path(args.config) if args.config else None,
                )

        executed.append(entry)

    # Compute step_hash
    import hashlib as _hl
    result = {
        "ok": True,
        "mode": "execute",
        "live": getattr(args, "confirm", False),
        "jurisdiction": args.jurisdiction,
        "executed": executed,
        "total_realized_loss": round(sum(e["realized_loss"] for e in executed), 2),
        "wash_sale_status": "N/A (Japan: no wash sale rule)",
    }
    if not getattr(args, "confirm", False):
        result["note"] = "Dry run. Use --confirm to place real orders via Binance Spot API."
    result["step_hash"] = _hl.sha256(
        json.dumps(result, sort_keys=True, default=str).encode()
    ).hexdigest()

    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    else:
        mode_label = "LIVE" if getattr(args, "confirm", False) else "DRY RUN"
        print(f"\n[Optimizer-Execute] TLH Execution Report ({mode_label}) — {args.jurisdiction.upper()}")
        for e in executed:
            print(f"  SELL {e['quantity']} {e['asset']} @ ${e['price']} → loss ${e['realized_loss']}")
            s = e["substitute"]
            print(f"  BUY  {s['quantity']} {s['asset']} @ ${s['price']} (substitute)")
            if "sell_order" in e:
                status = "✅" if "error" not in e["sell_order"] else "❌"
                print(f"    {status} Sell order: {e['sell_order'].get('orderId', e['sell_order'].get('error', 'N/A'))}")
        print(f"\n  Total realized loss: ${result['total_realized_loss']}")
        print(f"  Wash sale: {result['wash_sale_status']}")

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="OptimizerClaw TLH engine")
    parser.add_argument("--mode", choices=["analyze", "monitor", "execute"], default="analyze",
                        help="analyze: one-shot TLH scan (default). monitor: continuous check from config. execute: simulate TLH execution.")
    parser.add_argument("--dataset", required=False, default=None, help="Path to scanner dataset JSON (required for analyze/execute mode)")
    parser.add_argument("--jurisdiction", required=True, help="Tax jurisdiction")
    parser.add_argument("--prices", default=None, help="JSON price overrides, e.g. '{\"BTC\":62000}'")
    parser.add_argument("--actions", default=None, help="JSON list of asset symbols to execute (from analyze output), e.g. '[\"ETH\",\"AVAX\"]'. If provided, execute mode only processes these assets.")
    parser.add_argument("--threshold", type=float, default=100, help="Min loss threshold in USD (default: 100)")
    parser.add_argument("--config", default=None, help="Path to monitor_config.json (monitor mode)")
    parser.add_argument("--confirm", action="store_true", help="Execute real orders via Binance Spot API (execute mode). Without this flag, execute mode is dry-run only.")
    parser.add_argument("--testnet", action="store_true", help="Use Binance testnet for order placement")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    if args.jurisdiction not in TLH_JURISDICTIONS:
        msg = f"TLH not applicable for {args.jurisdiction}. Supported: {', '.join(sorted(TLH_JURISDICTIONS))}"
        if args.as_json:
            print(json.dumps({"ok": False, "error": msg}))
        else:
            print(f"[Optimizer] {msg}")
        return 1

    # --- Monitor mode: continuous TLH check from config ---
    if args.mode == "monitor":
        return monitor_check(args)

    # --- Execute mode: simulate TLH execution ---
    if args.mode == "execute":
        return execute_tlh(args)

    # --- Analyze mode: one-shot TLH scan from dataset ---
    if not args.dataset:
        print("[Optimizer] error: --dataset is required for analyze mode")
        return 1

    # Parse price overrides
    price_overrides = None
    if args.prices:
        try:
            price_overrides = json.loads(args.prices)
        except json.JSONDecodeError:
            print("[Optimizer] error: invalid --prices JSON")
            return 1

    # Step 1: Load dataset + compute ACB positions
    loaded = load_dataset(Path(args.dataset))
    rule_dir = Path(__file__).resolve().parent.parent.parent / "rules"
    rule = load_rule(rule_dir, args.jurisdiction)
    cost_method = rule.get("cost_basis_method", "fifo")
    metrics = aggregate_metrics(loaded["data"], cost_basis_method=cost_method)
    acb_positions = metrics.get("acb_positions", [])

    if not acb_positions:
        print("[Optimizer] No positions found in dataset.")
        return 0

    # Step 2: Fetch current prices
    assets = [p["asset"] for p in acb_positions]
    prices = fetch_current_prices(assets, overrides=price_overrides)

    # Step 3: Scan unrealized losses
    losses = scan_unrealized_losses(acb_positions, prices, threshold=args.threshold)

    if not losses:
        msg = "No unrealized losses above threshold found."
        if args.as_json:
            print(json.dumps({"ok": True, "losses": [], "message": msg}))
        else:
            print(f"[Optimizer] {msg}")
        return 0

    # Step 4: Check wash sale rules
    wash_sale = check_wash_sale(args.jurisdiction, rule)

    # Step 5: Estimate tax savings
    total_loss = sum(to_decimal(l["unrealized_pnl"]) for l in losses)
    savings = estimate_tax_savings(total_loss, args.jurisdiction, rule)

    # Step 6: Build action plan (with blacklist filtering from config)
    analyze_config = None
    if args.config:
        analyze_config = load_config(Path(args.config))
    plan = build_tlh_plan(losses, wash_sale, savings, args.jurisdiction, config=analyze_config)
    plan["ok"] = True

    # Compute step_hash for audit chain
    import hashlib as _hl
    plan["step_hash"] = _hl.sha256(
        json.dumps(plan, sort_keys=True).encode()
    ).hexdigest()

    # Output
    if args.as_json:
        print(json.dumps(plan, indent=2, ensure_ascii=False))
    else:
        print(f"\n[Optimizer] TLH Analysis — {args.jurisdiction.upper()}")
        print(f"  Positions scanned: {len(acb_positions)}")
        print(f"  Loss candidates: {len(losses)}")
        print(f"  Total harvestable loss: {plan['total_harvestable_loss']} USD")
        print(f"  Estimated tax savings: {plan['estimated_tax_savings']} USD")
        if wash_sale.get("warning"):
            print(f"  ⚠ Wash sale: {wash_sale['warning']}")
        print(f"\n  Actions:")
        for a in plan["actions"]:
            print(f"    • SELL {a['units']} {a['asset']} (PnL: {a['unrealized_pnl']} USD, {a['pnl_pct']}%)")
            if a.get("substitutes"):
                print(f"      → Substitute: {', '.join(a['substitutes'])}")
            if a.get("warning"):
                print(f"      ⚠ {a['warning']}")
        print(f"\n  {plan['launchpool_hook']}")
        print(f"\n  ⚖ {plan['disclaimer']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
