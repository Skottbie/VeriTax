from __future__ import annotations

import hashlib
import json
import math
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from numbers import Real
from typing import Any, Callable, Literal

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from .adapters import OnboardingAdapter, PersistenceAdapter
from .models import MonitorOnboardingState


def canonical_hash(value: Any) -> str:
    payload = json.dumps(
        value, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _finite_number(value: Any) -> bool:
    return isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)


def _metric_number_matches(actual: Any, expected: Any) -> bool:
    if expected is None:
        return actual is None
    return _finite_number(actual) and _finite_number(expected) and math.isclose(
        float(actual), float(expected), rel_tol=1e-9, abs_tol=1e-9
    )


def _tlh_applicable(input_pack: dict[str, Any]) -> bool:
    jurisdiction = str(input_pack.get("jurisdiction", "")).strip().lower()
    if jurisdiction in {"sg", "singapore"}:
        return False
    tax_constraints = input_pack.get("tax_constraints") or {}
    return tax_constraints.get("tlh_applicable") is not False


def derive_metrics_pack(input_pack: dict[str, Any]) -> dict[str, Any]:
    snapshot = input_pack.get("source_snapshot") or {}
    source_positions = snapshot.get("positions") or []
    position_values: list[dict[str, Any]] = []
    sector_values: dict[Any, float] = {}
    total_current_value = 0.0

    for index, source in enumerate(source_positions):
        if not isinstance(source, dict):
            continue
        quantity = source.get("quantity")
        basis = source.get("cost_basis_unit")
        price = source.get("current_price")
        if not (
            _finite_number(quantity)
            and _finite_number(basis)
            and _finite_number(price)
        ):
            cost_exposure = None
            current_value = None
            unrealized_pnl = None
        else:
            cost_exposure = float(quantity) * float(basis)
            current_value = float(quantity) * float(price)
            unrealized_pnl = current_value - cost_exposure
            total_current_value += current_value
            sector_values[source.get("asset_sector")] = (
                sector_values.get(source.get("asset_sector"), 0.0) + current_value
            )
        position_values.append(
            {
                "source_index": index,
                "symbol": source.get("symbol"),
                "asset_sector": source.get("asset_sector"),
                "cost_exposure": cost_exposure,
                "current_value": current_value,
                "unrealized_pnl": unrealized_pnl,
            }
        )

    applicable = _tlh_applicable(input_pack)
    metrics_positions: list[dict[str, Any]] = []
    for values in position_values:
        cost_exposure = values["cost_exposure"]
        current_value = values["current_value"]
        unrealized_pnl = values["unrealized_pnl"]
        loss_pct = (
            unrealized_pnl / cost_exposure * 100
            if _finite_number(cost_exposure) and cost_exposure > 0 and _finite_number(unrealized_pnl)
            else None
        )
        portfolio_weight_pct = (
            current_value / total_current_value * 100
            if _finite_number(current_value) and total_current_value > 0
            else None
        )
        sector_current_value = sector_values.get(values["asset_sector"])
        sector_concentration_pct = (
            sector_current_value / total_current_value * 100
            if _finite_number(sector_current_value) and total_current_value > 0
            else None
        )
        if applicable and _finite_number(cost_exposure) and cost_exposure > 0:
            threshold_bounds = {
                "tlh_threshold_pct": {"min": -50.0, "max": -1.0},
                "tlh_threshold_pnl": {"min": -float(cost_exposure), "max": -1e-9},
            }
        else:
            threshold_bounds = {
                "tlh_threshold_pct": None,
                "tlh_threshold_pnl": None,
            }
        metrics_positions.append(
            {
                **values,
                "loss_pct": loss_pct,
                "portfolio_weight_pct": portfolio_weight_pct,
                "sector_concentration_pct": sector_concentration_pct,
                "tlh_applicable": applicable,
                "threshold_bounds": threshold_bounds,
            }
        )

    return {
        "total_current_value": total_current_value,
        "sector_current_values": {
            str(key): value for key, value in sector_values.items()
        },
        "positions": metrics_positions,
    }


def validate_candidates(
    input_pack: dict[str, Any], candidate: dict[str, Any]
) -> list[str]:
    errors: list[str] = []
    if not isinstance(candidate, dict):
        return ["candidate must be an object"]

    snapshot = input_pack.get("source_snapshot")
    if not isinstance(snapshot, dict):
        return ["source_snapshot must be an object"]
    source_positions = snapshot.get("positions")
    if not isinstance(source_positions, list):
        return ["source_snapshot.positions must be a list"]

    if candidate.get("status") != "CANDIDATES":
        errors.append("status must be CANDIDATES")
    if candidate.get("source_snapshot_id") != snapshot.get("source_snapshot_id"):
        errors.append("source_snapshot_id must match source_snapshot.source_snapshot_id")
    if candidate.get("jurisdiction") != input_pack.get("jurisdiction"):
        errors.append("jurisdiction must match input jurisdiction")
    if candidate.get("valuation_currency") != snapshot.get("valuation_currency"):
        errors.append("valuation_currency must match source_snapshot.valuation_currency")

    positions = candidate.get("positions_watch")
    if not isinstance(positions, list):
        errors.append("positions_watch must be a list")
        return errors

    source_indexes: dict[Any, list[int]] = {}
    for source_index, source in enumerate(source_positions):
        if isinstance(source, dict):
            source_indexes.setdefault(source.get("symbol"), []).append(source_index)

    candidate_indexes: dict[Any, list[int]] = {}
    for index, item in enumerate(positions):
        if not isinstance(item, dict):
            errors.append(f"positions_watch[{index}] must be an object")
            continue
        symbol = item.get("symbol")
        if not isinstance(symbol, str):
            errors.append(f"positions_watch[{index}].symbol must be a string")
            continue
        candidate_indexes.setdefault(symbol, []).append(index)
        if symbol not in source_indexes:
            errors.append(f"positions_watch[{index}].symbol is extra or invented: {symbol!r}")

    for symbol, indexes in source_indexes.items():
        actual = candidate_indexes.get(symbol, [])
        if len(actual) < len(indexes):
            for source_index in indexes[len(actual) :]:
                errors.append(
                    f"positions_watch is missing source_snapshot.positions[{source_index}].symbol {symbol!r}"
                )
        elif len(actual) > len(indexes):
            for duplicate_index in actual[len(indexes) :]:
                errors.append(
                    f"positions_watch[{duplicate_index}].symbol duplicates source symbol {symbol!r}"
                )

    metrics_pack = input_pack.get("metrics") if isinstance(input_pack, dict) else None
    if not isinstance(metrics_pack, dict):
        metrics_pack = derive_metrics_pack(input_pack)
    metrics_positions = metrics_pack.get("positions")
    if not isinstance(metrics_positions, list):
        metrics_positions = []

    seen: dict[Any, int] = {}
    for index, item in enumerate(positions):
        if not isinstance(item, dict):
            continue
        symbol = item.get("symbol")
        if not isinstance(symbol, str):
            continue
        occurrence = seen.get(symbol, 0)
        seen[symbol] = occurrence + 1
        source_matches = source_indexes.get(symbol, [])
        if occurrence >= len(source_matches):
            continue
        source_index = source_matches[occurrence]
        source = source_positions[source_index]
        metrics = (
            metrics_positions[source_index]
            if source_index < len(metrics_positions) and isinstance(metrics_positions[source_index], dict)
            else {}
        )
        prefix = f"positions_watch[{index}]"
        source_prefix = f"source_snapshot.positions[{source_index}]"

        for field in ("quantity", "cost_basis_unit"):
            value = item.get(field)
            if not _finite_number(value) or value != source.get(field):
                errors.append(
                    f"{prefix}.{field} must be a finite number matching {source_prefix}.{field}"
                )
        if item.get("asset_sector") != source.get("asset_sector"):
            errors.append(f"{prefix}.asset_sector must match {source_prefix}.asset_sector")

        for field in (
            "cost_exposure",
            "current_value",
            "unrealized_pnl",
            "loss_pct",
            "portfolio_weight_pct",
            "sector_concentration_pct",
        ):
            if field in item and not _metric_number_matches(item.get(field), metrics.get(field)):
                errors.append(f"{prefix}.{field} must match input_pack.metrics.positions[{source_index}].{field}")

        recommended = item.get("monitoring_recommended")
        if type(recommended) is not bool:
            errors.append(f"{prefix}.monitoring_recommended must be a bool")
        reasoning = item.get("reasoning")
        if not isinstance(reasoning, str) or not reasoning.strip():
            errors.append(f"{prefix}.reasoning must be a non-empty string")

        blacklist = item.get("substitute_blacklist")
        if not isinstance(blacklist, list) or not all(
            isinstance(entry, str) for entry in blacklist
        ):
            errors.append(f"{prefix}.substitute_blacklist must be a list of strings")
        cooldown = item.get("wash_sale_cooldown_until")
        if "wash_sale_cooldown_until" not in item or not (
            cooldown is None or isinstance(cooldown, str)
        ):
            errors.append(f"{prefix}.wash_sale_cooldown_until must be a string or null")

        pnl = item.get("tlh_threshold_pnl")
        pct = item.get("tlh_threshold_pct")
        if "tlh_threshold_pnl" not in item:
            errors.append(f"{prefix}.tlh_threshold_pnl must be present")
        if "tlh_threshold_pct" not in item:
            errors.append(f"{prefix}.tlh_threshold_pct must be present")

        if recommended is True:
            if pnl is None and pct is None:
                errors.append(f"{prefix} must contain at least one threshold when monitoring is recommended")
            if pnl is not None:
                if not _finite_number(pnl) or pnl >= 0:
                    errors.append(f"{prefix}.tlh_threshold_pnl must be a finite negative number")
                else:
                    pnl_bounds = (metrics.get("threshold_bounds") or {}).get("tlh_threshold_pnl")
                    if isinstance(pnl_bounds, dict):
                        minimum = pnl_bounds.get("min")
                        maximum = pnl_bounds.get("max")
                        if (
                            _finite_number(minimum)
                            and _finite_number(maximum)
                            and not (minimum <= pnl <= maximum)
                        ):
                            errors.append(
                                f"{prefix}.tlh_threshold_pnl must be within metrics threshold bounds"
                            )
            if pct is not None:
                if not _finite_number(pct) or pct >= 0:
                    errors.append(f"{prefix}.tlh_threshold_pct must be a finite negative number")
                else:
                    pct_bounds = (metrics.get("threshold_bounds") or {}).get("tlh_threshold_pct")
                    if isinstance(pct_bounds, dict):
                        minimum = pct_bounds.get("min")
                        maximum = pct_bounds.get("max")
                        if (
                            _finite_number(minimum)
                            and _finite_number(maximum)
                            and not (minimum <= pct <= maximum)
                        ):
                            errors.append(f"{prefix}.tlh_threshold_pct must be between -50 and -1")
        elif recommended is False:
            if pnl is not None:
                errors.append(f"{prefix}.tlh_threshold_pnl must be null when monitoring is not recommended")
            if pct is not None:
                errors.append(f"{prefix}.tlh_threshold_pct must be null when monitoring is not recommended")

        if metrics.get("tlh_applicable") is False:
            if recommended is not False:
                errors.append(
                    f"{prefix}.monitoring_recommended must be false when TLH is not applicable"
                )
            if pnl is not None:
                errors.append(f"{prefix}.tlh_threshold_pnl must be null when TLH is not applicable")
            if pct is not None:
                errors.append(f"{prefix}.tlh_threshold_pct must be null when TLH is not applicable")

    return errors


def project_final_config(candidate: dict[str, Any], last_evaluated: str) -> dict[str, Any]:
    return {
        "version": 1,
        "jurisdiction": candidate["jurisdiction"],
        "valuation_currency": candidate["valuation_currency"],
        "source_snapshot_id": candidate["source_snapshot_id"],
        "positions_watch": [
            deepcopy(item)
            for item in candidate["positions_watch"]
            if item.get("monitoring_recommended") is True
        ],
        "executed_tlh": [],
        "last_evaluated": last_evaluated,
    }


def validate_pre_write_integrity(
    input_pack: dict[str, Any],
    candidate: dict[str, Any],
    approved_candidate_hash: str | None,
    approved_at: str | None,
    write_intent: dict[str, Any],
    final_config: dict[str, Any] | None,
) -> list[str]:
    errors = validate_candidates(input_pack, candidate)
    current_candidate_hash = canonical_hash(candidate)
    if current_candidate_hash != approved_candidate_hash:
        errors.append("current candidate hash does not match approved_candidate_hash")
    if write_intent.get("approved_candidate_hash") != approved_candidate_hash:
        errors.append("write_intent.approved_candidate_hash does not match state")
    expected_snapshot_hash = canonical_hash(input_pack.get("source_snapshot"))
    if write_intent.get("snapshot_hash") != expected_snapshot_hash:
        errors.append("write_intent.snapshot_hash does not match the input snapshot")
    if not isinstance(approved_at, str) or write_intent.get("approved_at") != approved_at:
        errors.append("write_intent.approved_at does not match approved state")

    expected_config = (
        project_final_config(candidate, approved_at)
        if isinstance(approved_at, str)
        else None
    )
    expected_config_hash = (
        canonical_hash(expected_config) if expected_config is not None else None
    )
    intent_config = write_intent.get("final_config")
    intent_config_hash = (
        canonical_hash(intent_config) if isinstance(intent_config, dict) else None
    )
    state_config_hash = (
        canonical_hash(final_config) if isinstance(final_config, dict) else None
    )
    if intent_config_hash != expected_config_hash:
        errors.append("write_intent.final_config does not match approved projection")
    if write_intent.get("final_config_hash") != expected_config_hash:
        errors.append("write_intent.final_config_hash does not match approved projection")
    if state_config_hash != expected_config_hash:
        errors.append("state.final_config does not match approved projection")
    return errors


@dataclass
class HarnessDependencies:
    onboarding: OnboardingAdapter
    persistence: PersistenceAdapter
    now: Callable[[], str] = lambda: datetime.now(timezone.utc).isoformat()


def build_graph(checkpointer: Any, dependencies: HarnessDependencies):
    deps = dependencies

    def build_input_pack(state: MonitorOnboardingState) -> dict[str, Any]:
        pack = {
            "source_snapshot": deepcopy(state["source_snapshot"]),
            "jurisdiction": state["jurisdiction"],
            "tax_constraints": deepcopy(state.get("tax_constraints") or {}),
            "realized_gains": state.get("realized_gains"),
        }
        pack["metrics"] = derive_metrics_pack(pack)
        return {
            "phase": "input_pack_built",
            "input_pack": pack,
            "repair_count": 0,
            "validation_errors": [],
            "validation_history": [],
        }

    def run_onboarding_skill(state: MonitorOnboardingState) -> dict[str, Any]:
        return {
            "phase": "candidate_generated",
            "candidate": deps.onboarding.analyze(state["input_pack"]),
        }

    def validate_candidate_node(state: MonitorOnboardingState) -> dict[str, Any]:
        errors = validate_candidates(state["input_pack"], state.get("candidate") or {})
        history = [*state.get("validation_history", []), list(errors)]
        candidate = state.get("candidate")
        return {
            "phase": "candidate_invalid" if errors else "candidate_valid",
            "validation_errors": errors,
            "validation_history": history,
            "candidate_hash": canonical_hash(candidate) if candidate is not None else None,
        }

    def route_after_validation(
        state: MonitorOnboardingState,
    ) -> Literal["repair_candidates", "manual_review", "prepare_approval"]:
        if not state.get("validation_errors"):
            return "prepare_approval"
        if state.get("repair_count", 0) < 1:
            return "repair_candidates"
        return "manual_review"

    def repair_candidates(state: MonitorOnboardingState) -> dict[str, Any]:
        return {
            "phase": "candidate_repair",
            "repair_count": state.get("repair_count", 0) + 1,
            "candidate": deps.onboarding.repair(
                state["input_pack"],
                state.get("candidate") or {},
                list(state.get("validation_errors", [])),
            ),
        }

    def prepare_approval(state: MonitorOnboardingState) -> dict[str, Any]:
        candidate = state["candidate"] or {}
        presentation_hash = canonical_hash(candidate)
        return {
            "phase": "awaiting_user_approval",
            "candidate_hash": presentation_hash,
            "approval_candidate_hash": presentation_hash,
        }

    def wait_for_approval(
        state: MonitorOnboardingState,
    ) -> Command[Literal["pre_write_check", "rejected"]]:
        candidate = state["candidate"] or {}
        approved = interrupt(
            {
                "type": "monitor_onboarding_approval",
                "onboarding_id": state["onboarding_id"],
                "candidate_hash": state["approval_candidate_hash"],
                "candidate_summary": [
                    {
                        "symbol": item.get("symbol"),
                        "monitoring_recommended": item.get("monitoring_recommended"),
                        "tlh_threshold_pnl": item.get("tlh_threshold_pnl"),
                        "tlh_threshold_pct": item.get("tlh_threshold_pct"),
                    }
                    for item in candidate.get("positions_watch", [])
                ],
                "candidate": candidate,
                "question": "Approve writing this monitor configuration?",
            }
        )
        is_approved = isinstance(approved, dict) and approved.get("approved") is True
        if not is_approved:
            return Command(
                update={"phase": "rejected", "user_decision": "rejected"},
                goto="rejected",
            )

        approval_errors: list[str] = []
        presentation_hash = state.get("approval_candidate_hash")
        supplied_hash = approved.get("candidate_hash")
        if not isinstance(presentation_hash, str) or supplied_hash != presentation_hash:
            approval_errors.append(
                "approval.candidate_hash must match the presented candidate hash"
            )
        current_hash = canonical_hash(candidate)
        if current_hash != presentation_hash:
            approval_errors.append("candidate hash changed after approval presentation")
        if approval_errors:
            return Command(
                update={
                    "phase": "approval_invalid",
                    "user_decision": "approval_rejected_by_integrity_check",
                    "validation_errors": approval_errors,
                    "validation_history": [
                        *state.get("validation_history", []),
                        approval_errors,
                    ],
                },
                goto="manual_review",
            )

        approved_at = deps.now()
        final_config = project_final_config(candidate, approved_at)
        final_config_hash = canonical_hash(final_config)
        write_intent = {
            "onboarding_id": state["onboarding_id"],
            "approved_candidate_hash": presentation_hash,
            "snapshot_hash": canonical_hash(state["input_pack"]["source_snapshot"]),
            "approved_at": approved_at,
            "final_config": final_config,
            "final_config_hash": final_config_hash,
        }
        return Command(
            update={
                "phase": "pre_write_check",
                "user_decision": "approved",
                "approved_candidate_hash": presentation_hash,
                "approved_at": approved_at,
                "write_intent": write_intent,
                "final_config": final_config,
            },
            goto="pre_write_check",
        )

    def pre_write_check(state: MonitorOnboardingState) -> dict[str, Any]:
        candidate = state.get("candidate") or {}
        intent = state.get("write_intent") or {}
        approved_hash = state.get("approved_candidate_hash")
        approved_at = state.get("approved_at")
        errors = validate_pre_write_integrity(
            state["input_pack"],
            candidate,
            approved_hash,
            approved_at,
            intent,
            state.get("final_config"),
        )
        try:
            refreshed = deps.persistence.refresh(deepcopy(intent))
            if not isinstance(refreshed, dict):
                refreshed = {"error": "refresh returned a non-object"}
        except Exception as exc:
            refreshed = {"error": f"{type(exc).__name__}: {exc}"}
        for field in (
            "valid",
            "snapshot_current",
            "destination_writable",
            "authorization_valid",
        ):
            if refreshed.get(field) is not True:
                errors.append(f"pre_write_check.{field} must be true")
        return {
            "phase": "pre_write_failed" if errors else "ready_to_write",
            "validation_errors": errors,
            "pre_write_result": refreshed,
        }

    def route_after_pre_write(
        state: MonitorOnboardingState,
    ) -> Literal["persist_config", "manual_review"]:
        return "persist_config" if state.get("phase") == "ready_to_write" else "manual_review"

    def config_write_idempotency_key(state: MonitorOnboardingState) -> str:
        intent = state.get("write_intent") or {}
        config = intent.get("final_config") or {}
        return canonical_hash(
            {
                "onboarding_id": state["onboarding_id"],
                "approved_candidate_hash": intent.get("approved_candidate_hash"),
                "snapshot_hash": intent.get("snapshot_hash"),
                "final_config_hash": canonical_hash(config),
            }
        )

    def persist_config(state: MonitorOnboardingState) -> dict[str, Any]:
        intent = state["write_intent"] or {}
        config = intent.get("final_config") or {}
        idempotency_key = config_write_idempotency_key(state)
        try:
            result = deps.persistence.write_monitor_config(
                deepcopy(config), idempotency_key=idempotency_key
            )
            if not isinstance(result, dict):
                result = {"status": "failed", "error": "write returned a non-object"}
        except Exception as exc:
            result = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}
        succeeded = result.get("status") in {"written", "already_applied"}
        return {
            "phase": "config_persisted" if succeeded else "write_failed",
            "write_result": result,
            "final_status": None if succeeded else "write_failed",
        }

    def route_after_write(
        state: MonitorOnboardingState,
    ) -> Literal["start_monitoring_cron", "persist_audit"]:
        return (
            "start_monitoring_cron"
            if state.get("phase") == "config_persisted"
            else "persist_audit"
        )

    def start_monitoring_cron(state: MonitorOnboardingState) -> dict[str, Any]:
        config = deepcopy(state.get("final_config") or {})
        cron_idempotency_key = canonical_hash(
            {
                "operation": "start_monitoring_cron",
                "write_idempotency_key": config_write_idempotency_key(state),
                "final_config_hash": canonical_hash(config),
            }
        )
        try:
            result = deps.persistence.start_monitoring_cron(
                config,
                cron_idempotency_key,
            )
            if not isinstance(result, dict):
                result = {"status": "failed", "started": False, "error": "cron returned a non-object"}
        except Exception as exc:
            result = {
                "status": "failed",
                "started": False,
                "error": f"{type(exc).__name__}: {exc}",
            }
        if result.get("started") is True:
            phase = "completed"
        elif result.get("status") == "ready" and result.get("started") is False:
            phase = "cron_ready"
        else:
            phase = "cron_failed"
        return {
            "phase": phase,
            "final_status": phase,
            "cron_result": result,
            "cron_idempotency_key": cron_idempotency_key,
        }

    def rejected(state: MonitorOnboardingState) -> dict[str, Any]:
        return {"phase": "rejected", "final_status": "rejected"}

    def manual_review(state: MonitorOnboardingState) -> dict[str, Any]:
        return {"phase": "manual_review", "final_status": "manual_review"}

    def persist_audit(state: MonitorOnboardingState) -> dict[str, Any]:
        input_pack = state.get("input_pack")
        candidate = state.get("candidate")
        final_config = state.get("final_config")
        final_status = state.get("final_status") or state.get("phase")
        audit_record = {
            "onboarding_id": state.get("onboarding_id"),
            "input_pack_hash": canonical_hash(input_pack) if input_pack is not None else None,
            "candidate_hash": canonical_hash(candidate) if candidate is not None else None,
            "approval_candidate_hash": state.get("approval_candidate_hash"),
            "approved_candidate_hash": state.get("approved_candidate_hash"),
            "final_config_hash": canonical_hash(final_config) if final_config is not None else None,
            "repair_count": state.get("repair_count", 0),
            "validation_errors": list(state.get("validation_errors", [])),
            "validation_history": deepcopy(state.get("validation_history", [])),
            "user_decision": state.get("user_decision"),
            "write_result": deepcopy(state.get("write_result")),
            "cron_result": deepcopy(state.get("cron_result")),
            "cron_idempotency_key": state.get("cron_idempotency_key"),
            "pre_write_result": deepcopy(state.get("pre_write_result")),
            "final_phase": state.get("phase"),
            "final_status": final_status,
        }
        return {"audit_record": audit_record, "final_status": final_status}

    builder = StateGraph(MonitorOnboardingState)
    builder.add_node("build_input_pack", build_input_pack)
    builder.add_node("run_onboarding_skill", run_onboarding_skill)
    builder.add_node("validate_candidates", validate_candidate_node)
    builder.add_node("repair_candidates", repair_candidates)
    builder.add_node("prepare_approval", prepare_approval)
    builder.add_node("wait_for_approval", wait_for_approval)
    builder.add_node("pre_write_check", pre_write_check)
    builder.add_node("persist_config", persist_config)
    builder.add_node("start_monitoring_cron", start_monitoring_cron)
    builder.add_node("rejected", rejected)
    builder.add_node("manual_review", manual_review)
    builder.add_node("persist_audit", persist_audit)

    builder.add_edge(START, "build_input_pack")
    builder.add_edge("build_input_pack", "run_onboarding_skill")
    builder.add_edge("run_onboarding_skill", "validate_candidates")
    builder.add_conditional_edges(
        "validate_candidates",
        route_after_validation,
        {
            "repair_candidates": "repair_candidates",
            "manual_review": "manual_review",
            "prepare_approval": "prepare_approval",
        },
    )
    builder.add_edge("repair_candidates", "validate_candidates")
    builder.add_edge("prepare_approval", "wait_for_approval")
    builder.add_conditional_edges(
        "pre_write_check",
        route_after_pre_write,
        {"persist_config": "persist_config", "manual_review": "manual_review"},
    )
    builder.add_conditional_edges(
        "persist_config",
        route_after_write,
        {
            "start_monitoring_cron": "start_monitoring_cron",
            "persist_audit": "persist_audit",
        },
    )
    builder.add_edge("start_monitoring_cron", "persist_audit")
    builder.add_edge("rejected", "persist_audit")
    builder.add_edge("manual_review", "persist_audit")
    builder.add_edge("persist_audit", END)
    return builder.compile(checkpointer=checkpointer)
