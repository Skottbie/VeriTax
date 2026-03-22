from __future__ import annotations

from typing import Any, Literal, TypedDict


Decision = Literal[
    "DISMISS",
    "WATCH",
    "NEED_MORE_DATA",
    "RECOMMEND_HARVEST",
    "RECOMMEND_PARTIAL_HARVEST",
]


class TLHState(TypedDict, total=False):
    opportunity_id: str
    phase: str
    opportunity_pack: dict[str, Any]
    strategy: dict[str, Any] | None
    validation_errors: list[str]
    repair_count: int
    user_decision: str | None
    execution_intent: dict[str, Any] | None
    execution_result: dict[str, Any] | None
    final_status: str | None
    audit_record: dict[str, Any] | None


VALID_DECISIONS: set[str] = {
    "DISMISS",
    "WATCH",
    "NEED_MORE_DATA",
    "RECOMMEND_HARVEST",
    "RECOMMEND_PARTIAL_HARVEST",
}

EXECUTABLE_DECISIONS: set[str] = {
    "RECOMMEND_HARVEST",
    "RECOMMEND_PARTIAL_HARVEST",
}

