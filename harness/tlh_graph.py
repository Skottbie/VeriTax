from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Literal

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from harness.adapters import (
    ExecutionAdapter,
    MockExecutionAdapter,
    MockStrategistAdapter,
    StrategistAdapter,
)
from harness.models import EXECUTABLE_DECISIONS, TLHState, VALID_DECISIONS


def _canonical_hash(value: dict[str, Any]) -> str:
    payload = json.dumps(
        value, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _validate_strategy(state: TLHState) -> list[str]:
    pack = state["opportunity_pack"]
    strategy = state.get("strategy") or {}
    errors: list[str] = []

    if strategy.get("opportunity_id") != state["opportunity_id"]:
        errors.append("opportunity_id does not match the current workflow")

    decision = strategy.get("decision")
    if decision not in VALID_DECISIONS:
        errors.append("decision is not a supported enum")

    if strategy.get("required_user_confirmation") is not True:
        errors.append("required_user_confirmation must be true")

    allowed_assets = set(
        pack.get("hard_constraints", {}).get("allowed_sell_assets", [])
    )
    max_quantities = pack.get("hard_constraints", {}).get("max_sell_quantity", {})
    blocked_replacements = set(
        pack.get("hard_constraints", {}).get("blocked_replacement_assets", [])
    )
    source_refs = set(pack.get("source_refs", []))

    actions = strategy.get("recommended_actions", [])
    if decision in EXECUTABLE_DECISIONS and not actions:
        errors.append("an executable decision requires at least one action")
    if decision not in EXECUTABLE_DECISIONS and actions:
        errors.append("a non-executable decision cannot contain execution actions")

    for index, action in enumerate(actions):
        sell_symbol = action.get("sell_symbol")
        sell_quantity = action.get("sell_quantity")
        replacement = action.get("replacement_symbol")
        prefix = f"recommended_actions[{index}]"

        if sell_symbol not in allowed_assets:
            errors.append(f"{prefix}.sell_symbol is not allowed")
        if not isinstance(sell_quantity, (int, float)) or sell_quantity <= 0:
            errors.append(f"{prefix}.sell_quantity must be positive")
        elif sell_quantity > max_quantities.get(sell_symbol, 0):
            errors.append(f"{prefix}.sell_quantity exceeds verified holdings")
        if replacement in blocked_replacements:
            errors.append(f"{prefix}.replacement_symbol is blocked")

        for evidence_ref in action.get("evidence_refs", []):
            if evidence_ref not in source_refs:
                errors.append(f"{prefix} references unknown evidence {evidence_ref}")

    return errors


@dataclass
class HarnessDependencies:
    strategist: StrategistAdapter
    executor: ExecutionAdapter
    dry_run: bool = True


def build_graph(checkpointer: Any, dependencies: HarnessDependencies | None = None):
    deps = dependencies or HarnessDependencies(
        strategist=MockStrategistAdapter(),
        executor=MockExecutionAdapter(),
    )

    def build_opportunity_pack(state: TLHState) -> dict[str, Any]:
        pack = dict(state["opportunity_pack"])
        pack["opportunity_id"] = state["opportunity_id"]
        return {
            "phase": "strategy_analysis",
            "opportunity_pack": pack,
            "repair_count": 0,
            "validation_errors": [],
        }

    def run_strategist(state: TLHState) -> dict[str, Any]:
        return {
            "phase": "strategy_validation",
            "strategy": deps.strategist.analyze(state["opportunity_pack"]),
        }

    def validate_strategy(state: TLHState) -> dict[str, Any]:
        errors = _validate_strategy(state)
        return {
            "phase": "strategy_invalid" if errors else "strategy_valid",
            "validation_errors": errors,
        }

    def route_after_validation(
        state: TLHState,
    ) -> Literal["repair_strategy", "manual_review", "route_decision"]:
        if not state.get("validation_errors"):
            return "route_decision"
        if state.get("repair_count", 0) < 1:
            return "repair_strategy"
        return "manual_review"

    def repair_strategy(state: TLHState) -> dict[str, Any]:
        return {
            "phase": "strategy_repair",
            "repair_count": state.get("repair_count", 0) + 1,
            "strategy": deps.strategist.repair(
                state["opportunity_pack"],
                state.get("strategy") or {},
                state.get("validation_errors", []),
            ),
        }

    def route_decision(
        state: TLHState,
    ) -> Literal["wait_for_approval", "close", "schedule_review", "manual_review"]:
        decision = (state.get("strategy") or {}).get("decision")
        if decision in EXECUTABLE_DECISIONS:
            return "wait_for_approval"
        if decision == "WATCH":
            return "schedule_review"
        if decision == "NEED_MORE_DATA":
            return "manual_review"
        return "close"

    def decision_gate(state: TLHState) -> dict[str, Any]:
        return {"phase": "decision_routing"}

    def prepare_approval(state: TLHState) -> dict[str, Any]:
        return {"phase": "awaiting_user_approval"}

    def wait_for_approval(
        state: TLHState,
    ) -> Command[Literal["pre_execution_check", "close"]]:
        strategy = state["strategy"] or {}
        approval = interrupt(
            {
                "type": "tlh_approval",
                "opportunity_id": state["opportunity_id"],
                "strategy": strategy,
                "question": "Approve this TLH strategy for dry-run execution?",
            }
        )
        approved = bool(approval.get("approved")) if isinstance(approval, dict) else False
        return Command(
            update={
                "phase": "pre_execution_check" if approved else "closed",
                "user_decision": "approved" if approved else "rejected",
                "execution_intent": (
                    {
                        "opportunity_id": state["opportunity_id"],
                        "strategy_hash": _canonical_hash(strategy),
                        "actions": strategy.get("recommended_actions", []),
                    }
                    if approved
                    else None
                ),
            },
            goto="pre_execution_check" if approved else "close",
        )

    def pre_execution_check(state: TLHState) -> dict[str, Any]:
        intent = state.get("execution_intent") or {}
        refreshed = deps.executor.refresh(intent)
        valid = all(
            refreshed.get(key) is True
            for key in ("valid", "balance_sufficient", "price_fresh", "authorization_valid")
        )
        return {
            "phase": "ready_to_execute" if valid else "review_scheduled",
            "execution_result": {"pre_execution_check": refreshed},
        }

    def route_after_precheck(
        state: TLHState,
    ) -> Literal["execute_approved_intent", "schedule_review"]:
        return (
            "execute_approved_intent"
            if state.get("phase") == "ready_to_execute"
            else "schedule_review"
        )

    def execute_approved_intent(state: TLHState) -> dict[str, Any]:
        intent = state["execution_intent"] or {}
        idempotency_key = _canonical_hash(
            {
                "opportunity_id": state["opportunity_id"],
                "strategy_hash": intent.get("strategy_hash"),
                "user_decision": state.get("user_decision"),
            }
        )
        result = deps.executor.execute(
            intent, idempotency_key=idempotency_key, dry_run=deps.dry_run
        )
        return {"phase": "executed", "execution_result": result}

    def persist_audit(state: TLHState) -> dict[str, Any]:
        audit_record = {
            "opportunity_id": state["opportunity_id"],
            "opportunity_pack_hash": _canonical_hash(state["opportunity_pack"]),
            "strategy_hash": (
                _canonical_hash(state["strategy"]) if state.get("strategy") else None
            ),
            "user_decision": state.get("user_decision"),
            "execution_result": state.get("execution_result"),
            "final_phase": state.get("phase"),
        }
        return {
            "audit_record": audit_record,
            "final_status": state.get("phase"),
        }

    def close(state: TLHState) -> dict[str, Any]:
        return {"phase": "closed", "final_status": "closed"}

    def schedule_review(state: TLHState) -> dict[str, Any]:
        return {"phase": "review_scheduled", "final_status": "review_scheduled"}

    def manual_review(state: TLHState) -> dict[str, Any]:
        return {"phase": "manual_review", "final_status": "manual_review"}

    builder = StateGraph(TLHState)
    builder.add_node("build_opportunity_pack", build_opportunity_pack)
    builder.add_node("run_strategist", run_strategist)
    builder.add_node("validate_strategy", validate_strategy)
    builder.add_node("repair_strategy", repair_strategy)
    builder.add_node("decision_gate", decision_gate)
    builder.add_node("prepare_approval", prepare_approval)
    builder.add_node("wait_for_approval", wait_for_approval)
    builder.add_node("pre_execution_check", pre_execution_check)
    builder.add_node("execute_approved_intent", execute_approved_intent)
    builder.add_node("persist_audit", persist_audit)
    builder.add_node("close", close)
    builder.add_node("schedule_review", schedule_review)
    builder.add_node("manual_review", manual_review)

    builder.add_edge(START, "build_opportunity_pack")
    builder.add_edge("build_opportunity_pack", "run_strategist")
    builder.add_edge("run_strategist", "validate_strategy")
    builder.add_conditional_edges(
        "validate_strategy",
        route_after_validation,
        {
            "repair_strategy": "repair_strategy",
            "manual_review": "manual_review",
            "route_decision": "decision_gate",
        },
    )
    builder.add_edge("repair_strategy", "validate_strategy")
    builder.add_conditional_edges(
        "decision_gate",
        route_decision,
        {
            "wait_for_approval": "prepare_approval",
            "close": "close",
            "schedule_review": "schedule_review",
            "manual_review": "manual_review",
        },
    )
    builder.add_edge("prepare_approval", "wait_for_approval")
    builder.add_conditional_edges("pre_execution_check", route_after_precheck)
    builder.add_edge("execute_approved_intent", "persist_audit")
    builder.add_edge("close", "persist_audit")
    builder.add_edge("schedule_review", "persist_audit")
    builder.add_edge("manual_review", "persist_audit")
    builder.add_edge("persist_audit", END)

    return builder.compile(checkpointer=checkpointer)
