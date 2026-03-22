from __future__ import annotations

import unittest

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from harness.demo import demo_input
from harness.adapters import MockExecutionAdapter
from harness.tlh_graph import HarnessDependencies, build_graph


class InvalidStrategist:
    def analyze(self, opportunity_pack):
        return self._invalid_strategy(opportunity_pack)

    def repair(self, opportunity_pack, strategy, errors):
        return self._invalid_strategy(opportunity_pack)

    @staticmethod
    def _invalid_strategy(opportunity_pack):
        return {
            "opportunity_id": opportunity_pack["opportunity_id"],
            "decision": "RECOMMEND_HARVEST",
            "required_user_confirmation": True,
            "recommended_actions": [
                {
                    "sell_symbol": "ETH",
                    "sell_quantity": 999,
                    "replacement_symbol": "WETH",
                    "evidence_refs": ["position_demo"],
                }
            ],
        }


class TLHHarnessTest(unittest.TestCase):
    def setUp(self) -> None:
        self.graph = build_graph(InMemorySaver())

    def test_approval_reaches_simulated_execution(self) -> None:
        config = {"configurable": {"thread_id": "approve-test"}}
        self.graph.invoke(demo_input("approve-test"), config=config)
        result = self.graph.invoke(Command(resume={"approved": True}), config=config)

        self.assertEqual(result["final_status"], "executed")
        self.assertEqual(result["execution_result"]["status"], "simulated")
        self.assertTrue(result["execution_result"]["dry_run"])
        self.assertIsNotNone(result["audit_record"])

    def test_rejection_cannot_execute(self) -> None:
        config = {"configurable": {"thread_id": "reject-test"}}
        self.graph.invoke(demo_input("reject-test"), config=config)
        result = self.graph.invoke(Command(resume={"approved": False}), config=config)

        self.assertEqual(result["final_status"], "closed")
        self.assertIsNone(result.get("execution_result"))
        self.assertEqual(result["user_decision"], "rejected")

    def test_invalid_strategy_is_blocked_after_one_repair(self) -> None:
        graph = build_graph(
            InMemorySaver(),
            HarnessDependencies(
                strategist=InvalidStrategist(),
                executor=MockExecutionAdapter(),
            ),
        )
        config = {"configurable": {"thread_id": "invalid-test"}}
        result = graph.invoke(demo_input("invalid-test"), config=config)

        self.assertEqual(result["final_status"], "manual_review")
        self.assertEqual(result["repair_count"], 1)
        self.assertIn(
            "recommended_actions[0].sell_quantity exceeds verified holdings",
            result["validation_errors"],
        )
        self.assertIsNone(result.get("execution_result"))


if __name__ == "__main__":
    unittest.main()
