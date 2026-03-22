from __future__ import annotations

from copy import deepcopy
from typing import Any, Protocol


class StrategistAdapter(Protocol):
    def analyze(self, opportunity_pack: dict[str, Any]) -> dict[str, Any]:
        """Return a structured TLH strategy."""

    def repair(
        self,
        opportunity_pack: dict[str, Any],
        strategy: dict[str, Any],
        errors: list[str],
    ) -> dict[str, Any]:
        """Repair one invalid strategy."""


class ExecutionAdapter(Protocol):
    def refresh(self, execution_intent: dict[str, Any]) -> dict[str, Any]:
        """Return current facts needed before execution."""

    def execute(
        self,
        execution_intent: dict[str, Any],
        idempotency_key: str,
        *,
        dry_run: bool,
    ) -> dict[str, Any]:
        """Execute or simulate an approved intent."""


class MockStrategistAdapter:
    """Stand-in for the Pro model plus tlh-strategist-claw."""

    def analyze(self, opportunity_pack: dict[str, Any]) -> dict[str, Any]:
        positions = opportunity_pack.get("triggered_positions", [])
        if not positions:
            return {
                "opportunity_id": opportunity_pack["opportunity_id"],
                "decision": "DISMISS",
                "confidence": 0.98,
                "evidence_sufficient": True,
                "analysis_summary": "No triggered position remains.",
                "recommended_actions": [],
                "alternatives_considered": [],
                "risks": [],
                "missing_information": [],
                "tool_trace": [],
                "required_user_confirmation": True,
                "next_review_at": None,
            }

        position = positions[0]
        candidates = opportunity_pack.get("initial_replacement_candidates", {}).get(
            position["symbol"], []
        )
        replacement = candidates[0] if candidates else None
        decision = "RECOMMEND_PARTIAL_HARVEST" if replacement else "NEED_MORE_DATA"

        return {
            "opportunity_id": opportunity_pack["opportunity_id"],
            "decision": decision,
            "confidence": 0.82 if replacement else 0.45,
            "evidence_sufficient": bool(replacement),
            "analysis_summary": (
                "A partial harvest preserves optionality while realizing a material loss."
                if replacement
                else "A replacement asset must be investigated before recommending execution."
            ),
            "recommended_actions": (
                [
                    {
                        "sell_symbol": position["symbol"],
                        "sell_quantity": position["quantity"] / 2,
                        "replacement_symbol": replacement,
                        "timing": "NOW",
                        "estimated_tax_benefit_ref": "tax_calc_demo",
                        "reason_codes": ["MATERIAL_LOSS", "REPLACEMENT_AVAILABLE"],
                        "evidence_refs": ["position_demo", "replacement_demo"],
                    }
                ]
                if replacement
                else []
            ),
            "alternatives_considered": [
                {
                    "strategy": "WATCH",
                    "reason_not_selected": "The loss already exceeds the configured materiality threshold.",
                    "evidence_refs": ["position_demo"],
                }
            ],
            "risks": ["Market conditions may change before execution."],
            "missing_information": [] if replacement else ["replacement_asset_evidence"],
            "tool_trace": [],
            "required_user_confirmation": True,
            "next_review_at": None,
        }

    def repair(
        self,
        opportunity_pack: dict[str, Any],
        strategy: dict[str, Any],
        errors: list[str],
    ) -> dict[str, Any]:
        repaired = deepcopy(strategy)
        repaired["opportunity_id"] = opportunity_pack["opportunity_id"]
        repaired["required_user_confirmation"] = True
        repaired["repair_notes"] = errors
        return repaired


class MockExecutionAdapter:
    """Dry-run execution adapter with a deterministic refresh result."""

    def refresh(self, execution_intent: dict[str, Any]) -> dict[str, Any]:
        return {
            "valid": True,
            "balance_sufficient": True,
            "price_fresh": True,
            "authorization_valid": True,
        }

    def execute(
        self,
        execution_intent: dict[str, Any],
        idempotency_key: str,
        *,
        dry_run: bool,
    ) -> dict[str, Any]:
        if not dry_run:
            raise RuntimeError("The prototype execution adapter only supports dry-run mode.")
        return {
            "status": "simulated",
            "dry_run": True,
            "idempotency_key": idempotency_key,
            "intent": execution_intent,
        }

