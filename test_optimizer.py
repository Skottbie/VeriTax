#!/usr/bin/env python3
"""Test suite for OptimizerClaw TLH engine — ≥5 test cases (AC-11)."""

import json
import subprocess
import sys
import unittest
from decimal import Decimal
from pathlib import Path

# Add optimizer-claw and compliance-claw to path
sys.path.insert(0, str(Path(__file__).resolve().parent / "skills" / "optimizer-claw"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "skills" / "compliance-claw"))

from optimizer import (
    scan_unrealized_losses,
    check_wash_sale,
    estimate_tax_savings,
    suggest_substitutes,
    build_tlh_plan,
)
from compliance import to_decimal


class TestScanUnrealizedLosses(unittest.TestCase):
    """Test 1: Unrealized loss scanning (AC-2)."""

    def test_identifies_loss_positions(self):
        positions = [
            {"asset": "ETH", "units": "5", "cost": "15000", "acb_per_unit": "3000"},
            {"asset": "BTC", "units": "0.5", "cost": "22000", "acb_per_unit": "44000"},
        ]
        prices = {"ETH": Decimal("2100"), "BTC": Decimal("50000")}
        losses = scan_unrealized_losses(positions, prices, threshold=100)
        # ETH: 5*2100=10500, cost=15000, pnl=-4500 → loss
        # BTC: 0.5*50000=25000, cost=22000, pnl=+3000 → profit
        self.assertEqual(len(losses), 1)
        self.assertEqual(losses[0]["asset"], "ETH")
        self.assertEqual(losses[0]["unrealized_pnl"], "-4500")

    def test_respects_threshold(self):
        positions = [
            {"asset": "SOL", "units": "1", "cost": "100", "acb_per_unit": "100"},
        ]
        prices = {"SOL": Decimal("95")}  # pnl = -5, below default 100
        losses = scan_unrealized_losses(positions, prices, threshold=100)
        self.assertEqual(len(losses), 0)
        # Lower threshold
        losses = scan_unrealized_losses(positions, prices, threshold=1)
        self.assertEqual(len(losses), 1)

    def test_empty_positions(self):
        losses = scan_unrealized_losses([], {"ETH": Decimal("2000")}, threshold=0)
        self.assertEqual(losses, [])


class TestCheckWashSale(unittest.TestCase):
    """Test 2: Wash sale rules per jurisdiction (AC-3/4/5)."""

    def test_japan_no_restriction(self):
        result = check_wash_sale("japan", {})
        self.assertTrue(result["eligible"])
        self.assertEqual(result["restriction"], "none")
        self.assertEqual(result["cooldown_days"], 0)

    def test_australia_part_iva(self):
        rule = json.loads(Path("rules/australia.json").read_text(encoding="utf-8-sig"))
        result = check_wash_sale("australia", rule)
        self.assertTrue(result["eligible"])
        self.assertEqual(result["restriction"], "substance_over_form")
        self.assertIn("Part IVA", result["warning"])

    def test_canada_superficial(self):
        rule = json.loads(Path("rules/canada.json").read_text(encoding="utf-8-sig"))
        result = check_wash_sale("canada", rule)
        self.assertFalse(result["eligible"])
        self.assertEqual(result["restriction"], "superficial_loss")
        self.assertEqual(result["cooldown_days"], 30)


class TestEstimateTaxSavings(unittest.TestCase):
    """Test 3: Tax savings estimation (AC-6)."""

    def test_japan_savings(self):
        rule = json.loads(Path("rules/japan.json").read_text(encoding="utf-8-sig"))
        result = estimate_tax_savings(Decimal("-10000"), "japan", rule)
        savings = Decimal(result["estimated_tax_reduction"])
        # 45% * 1.021 + 10% = 55.945% → 5594.50
        self.assertAlmostEqual(float(savings), 5594.50, places=0)

    def test_australia_savings(self):
        rule = json.loads(Path("rules/australia.json").read_text(encoding="utf-8-sig"))
        result = estimate_tax_savings(Decimal("-10000"), "australia", rule)
        savings = Decimal(result["estimated_tax_reduction"])
        # 30% + 2% Medicare = 32% → 3200
        self.assertEqual(float(savings), 3200.00)

    def test_canada_savings(self):
        rule = json.loads(Path("rules/canada.json").read_text(encoding="utf-8-sig"))
        result = estimate_tax_savings(Decimal("-10000"), "canada", rule)
        savings = Decimal(result["estimated_tax_reduction"])
        # 50% inclusion × 20.5% = 1025
        self.assertEqual(float(savings), 1025.00)

    def test_no_loss(self):
        result = estimate_tax_savings(Decimal("5000"), "japan", {})
        self.assertEqual(result["estimated_tax_reduction"], "0")


class TestSuggestSubstitutes(unittest.TestCase):
    """Test 4: Substitute asset suggestions."""

    def test_known_assets(self):
        self.assertEqual(suggest_substitutes("BTC"), ["WBTC", "BTCB"])
        self.assertEqual(suggest_substitutes("ETH"), ["stETH", "WETH"])
        self.assertEqual(suggest_substitutes("SOL"), ["JitoSOL", "mSOL"])

    def test_unknown_asset(self):
        self.assertEqual(suggest_substitutes("DOGE"), [])

    def test_case_insensitive(self):
        self.assertEqual(suggest_substitutes("btc"), ["WBTC", "BTCB"])


class TestCLIPipeline(unittest.TestCase):
    """Test 5: CLI end-to-end pipeline (AC-9, AC-10)."""

    def _run_optimizer(self, *extra_args):
        cmd = [
            sys.executable,
            "skills/optimizer-claw/optimizer.py",
            "--dataset", "tmp_p4_dataset.json",
            *extra_args,
        ]
        return subprocess.run(cmd, capture_output=True, text=True, cwd=str(Path(__file__).parent))

    def test_non_tlh_jurisdiction_rejected(self):
        r = self._run_optimizer("--jurisdiction", "taiwan", "--json")
        self.assertEqual(r.returncode, 1)
        out = json.loads(r.stdout)
        self.assertFalse(out["ok"])
        self.assertIn("not applicable", out["error"])

    def test_japan_json_output_valid(self):
        r = self._run_optimizer(
            "--jurisdiction", "japan",
            "--prices", '{"BTC":40000,"ETH":2100,"SOL":80,"BNB":500,"AVAX":20}',
            "--threshold", "50",
            "--json",
        )
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertTrue(out["ok"])
        self.assertIn("actions", out)
        self.assertGreater(len(out["actions"]), 0)
        self.assertIn("launchpool_hook", out)
        self.assertIn("Launchpool", out["launchpool_hook"])

    def test_singapore_rejected(self):
        r = self._run_optimizer("--jurisdiction", "singapore", "--json")
        self.assertEqual(r.returncode, 1)
        out = json.loads(r.stdout)
        self.assertIn("not applicable", out["error"])


if __name__ == "__main__":
    unittest.main()
