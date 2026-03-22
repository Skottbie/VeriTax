from __future__ import annotations

from typing import Any, TypedDict


class MonitorOnboardingState(TypedDict, total=False):
    onboarding_id: str
    source_snapshot: dict[str, Any]
    jurisdiction: str
    tax_constraints: dict[str, Any]
    realized_gains: int | float | None
    input_pack: dict[str, Any]
    phase: str
    candidate: dict[str, Any] | None
    candidate_hash: str | None
    approval_candidate_hash: str | None
    approved_candidate_hash: str | None
    approved_at: str | None
    repair_count: int
    validation_errors: list[str]
    validation_history: list[list[str]]
    user_decision: str | None
    write_intent: dict[str, Any] | None
    pre_write_result: dict[str, Any] | None
    final_config: dict[str, Any] | None
    write_result: dict[str, Any] | None
    cron_result: dict[str, Any] | None
    cron_idempotency_key: str | None
    final_status: str | None
    audit_record: dict[str, Any] | None
