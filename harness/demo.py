from __future__ import annotations

import argparse
import json
import os
import sqlite3
from pathlib import Path
from typing import Any

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from harness.tlh_graph import build_graph


def demo_input(opportunity_id: str) -> dict[str, Any]:
    return {
        "opportunity_id": opportunity_id,
        "phase": "detected",
        "opportunity_pack": {
            "opportunity_id": opportunity_id,
            "jurisdiction": "japan",
            "detected_at": "2026-03-31T02:00:00Z",
            "portfolio_snapshot_id": "snapshot-demo",
            "triggered_positions": [
                {
                    "symbol": "ETH",
                    "quantity": 8.5,
                    "current_price": 2450,
                    "cost_basis": 2981,
                    "unrealized_loss": -4514.14,
                    "loss_pct": -24.69,
                    "trigger_reason": "loss_amount_and_percentage",
                }
            ],
            "initial_replacement_candidates": {"ETH": ["WETH", "stETH"]},
            "hard_constraints": {
                "requires_user_confirmation": True,
                "allowed_sell_assets": ["ETH"],
                "blocked_replacement_assets": [],
                "max_sell_quantity": {"ETH": 8.5},
            },
            "source_refs": [
                "position_demo",
                "replacement_demo",
                "tax_calc_demo",
            ],
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the VeriTax TLH harness prototype.")
    parser.add_argument("--opportunity-id", default="tlh-demo-001")
    parser.add_argument(
        "--decision",
        choices=("approve", "reject", "pause"),
        default="approve",
        help="How to handle the human approval interrupt.",
    )
    parser.add_argument(
        "--resume-existing",
        action="store_true",
        help="Resume an already checkpointed opportunity without submitting new input.",
    )
    parser.add_argument(
        "--db",
        default=str(Path(__file__).with_name("tlh_harness.sqlite")),
        help="SQLite checkpoint path.",
    )
    args = parser.parse_args()

    os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")
    connection = sqlite3.connect(args.db, check_same_thread=False)
    checkpointer = SqliteSaver(connection)
    graph = build_graph(checkpointer)
    config = {"configurable": {"thread_id": args.opportunity_id}}

    if args.resume_existing:
        if args.decision == "pause":
            raise SystemExit("--resume-existing requires --decision approve or reject")
        final_result = graph.invoke(
            Command(resume={"approved": args.decision == "approve"}),
            config=config,
        )
        print(json.dumps(final_result, indent=2, ensure_ascii=False))
        return

    graph.invoke(demo_input(args.opportunity_id), config=config)
    if args.decision == "pause":
        print(json.dumps(graph.get_state(config).values, indent=2, ensure_ascii=False))
        return

    final_result = graph.invoke(
        Command(resume={"approved": args.decision == "approve"}),
        config=config,
    )
    print(json.dumps(final_result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
