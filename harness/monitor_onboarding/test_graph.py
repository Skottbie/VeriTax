from __future__ import annotations

import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from harness.monitor_onboarding import (
    AtomicMonitorConfigAdapter,
    HarnessDependencies,
    ScriptedOnboardingAdapter,
    build_graph,
    canonical_hash,
    validate_candidates,
    validate_pre_write_integrity,
)


def onboarding_input(onboarding_id: str = "onboarding-1") -> dict:
    return {
        "onboarding_id": onboarding_id,
        "source_snapshot": {
            "source_snapshot_id": "snapshot-1",
            "valuation_currency": "AUD",
            "positions": [
                {
                    "symbol": "ETH",
                    "quantity": 2.0,
                    "cost_basis_unit": 3000.0,
                    "current_price": 2500.0,
                    "asset_sector": "L1",
                },
                {
                    "symbol": "USDT",
                    "quantity": 1000.0,
                    "cost_basis_unit": 1.0,
                    "current_price": 1.0,
                    "asset_sector": "Stablecoin",
                },
            ],
        },
        "jurisdiction": "AU",
        "tax_constraints": {"tlh_applicable": True},
        "realized_gains": 750.0,
    }


def valid_candidate() -> dict:
    return {
        "status": "CANDIDATES",
        "jurisdiction": "AU",
        "valuation_currency": "AUD",
        "source_snapshot_id": "snapshot-1",
        "positions_watch": [
            {
                "symbol": "ETH",
                "quantity": 2.0,
                "cost_basis_unit": 3000.0,
                "asset_sector": "L1",
                "tlh_threshold_pnl": -900.0,
                "tlh_threshold_pct": -12.0,
                "substitute_blacklist": ["WETH"],
                "wash_sale_cooldown_until": None,
                "monitoring_recommended": True,
                "reasoning": "ETH has a supplied 6000 AUD cost exposure and a current loss.",
            },
            {
                "symbol": "USDT",
                "quantity": 1000.0,
                "cost_basis_unit": 1.0,
                "asset_sector": "Stablecoin",
                "tlh_threshold_pnl": None,
                "tlh_threshold_pct": None,
                "substitute_blacklist": [],
                "wash_sale_cooldown_until": None,
                "monitoring_recommended": False,
                "reasoning": "USDT is at its supplied unit basis, so monitoring is not recommended.",
            },
        ],
        "external_evidence": [],
        "evidence_conflicts": [],
    }


def approve(paused: dict, candidate_hash: str | None = None) -> Command:
    presented_hash = paused["__interrupt__"][0].value["candidate_hash"]
    return Command(
        resume={
            "approved": True,
            "candidate_hash": presented_hash if candidate_hash is None else candidate_hash,
        }
    )


class MonitorOnboardingGraphTest(unittest.TestCase):
    def test_metrics_pack_is_passed_to_adapter_before_candidate_generation(self) -> None:
        adapter = ScriptedOnboardingAdapter([valid_candidate()])
        graph = build_graph(
            InMemorySaver(),
            HarnessDependencies(onboarding=adapter, persistence=_NoWritePersistence()),
        )

        graph.invoke(
            onboarding_input("metrics-pack"),
            config={"configurable": {"thread_id": "metrics-pack"}},
        )

        self.assertEqual(len(adapter.analyze_calls), 1)
        metrics = adapter.analyze_calls[0]["metrics"]
        self.assertEqual(metrics["total_current_value"], 6000.0)
        eth_metrics = metrics["positions"][0]
        self.assertEqual(eth_metrics["symbol"], "ETH")
        self.assertEqual(eth_metrics["cost_exposure"], 6000.0)
        self.assertEqual(eth_metrics["current_value"], 5000.0)
        self.assertEqual(eth_metrics["unrealized_pnl"], -1000.0)
        self.assertAlmostEqual(eth_metrics["loss_pct"], -16.666666666666664)
        self.assertAlmostEqual(eth_metrics["portfolio_weight_pct"], 83.33333333333334)
        self.assertAlmostEqual(eth_metrics["sector_concentration_pct"], 83.33333333333334)
        self.assertTrue(eth_metrics["tlh_applicable"])
        self.assertEqual(
            eth_metrics["threshold_bounds"]["tlh_threshold_pnl"]["min"],
            -6000.0,
        )

    def test_valid_candidate_interrupts_before_writing_then_approval_persists(self) -> None:
        source = onboarding_input("approve")
        candidate = valid_candidate()
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "monitor_config.json"
            persistence = AtomicMonitorConfigAdapter(
                config_path,
                current_snapshot_hash=canonical_hash(source["source_snapshot"]),
                authorization_valid=True,
            )
            graph = build_graph(
                InMemorySaver(),
                HarnessDependencies(
                    onboarding=ScriptedOnboardingAdapter([candidate]),
                    persistence=persistence,
                    now=lambda: "2026-07-05T12:00:00+00:00",
                ),
            )
            thread = {"configurable": {"thread_id": "approve"}}

            paused = graph.invoke(source, config=thread)

            self.assertFalse(config_path.exists())
            self.assertEqual(paused["phase"], "awaiting_user_approval")
            payload = paused["__interrupt__"][0].value
            self.assertEqual(payload["onboarding_id"], "approve")
            self.assertEqual(payload["candidate_hash"], canonical_hash(candidate))
            self.assertEqual(payload["candidate"], candidate)
            json.dumps(payload)

            result = graph.invoke(approve(paused), config=thread)

            saved = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(result["final_status"], "cron_ready")
            self.assertEqual(result["cron_result"], {"status": "ready", "started": False})
            self.assertEqual(saved["version"], 1)
            self.assertEqual(saved["last_evaluated"], "2026-07-05T12:00:00+00:00")
            self.assertEqual([item["symbol"] for item in saved["positions_watch"]], ["ETH"])
        self.assertEqual(result["audit_record"]["final_config_hash"], canonical_hash(saved))
        self.assertEqual(result["audit_record"]["final_status"], "cron_ready")

    def test_candidate_wrong_optional_deterministic_metric_fails_validation(self) -> None:
        candidate = valid_candidate()
        candidate["positions_watch"][0]["current_value"] = 1.0

        errors = validate_candidates(onboarding_input(), candidate)

        self.assertIn(
            "positions_watch[0].current_value must match input_pack.metrics.positions[0].current_value",
            errors,
        )

    def test_threshold_exceeding_metric_derived_max_loss_fails_validation(self) -> None:
        candidate = valid_candidate()
        candidate["positions_watch"][0]["tlh_threshold_pnl"] = -6000.01

        errors = validate_candidates(onboarding_input(), candidate)

        self.assertIn(
            "positions_watch[0].tlh_threshold_pnl must be within metrics threshold bounds",
            errors,
        )

    def test_invalid_candidate_errors_are_passed_to_single_repair(self) -> None:
        invalid = valid_candidate()
        invalid["positions_watch"][0]["tlh_threshold_pnl"] = 100.0
        invalid["positions_watch"][0]["tlh_threshold_pct"] = -99.0
        invalid["positions_watch"][0]["reasoning"] = "  "
        invalid["positions_watch"].append(
            {
                "symbol": "SOL",
                "quantity": 1.0,
                "cost_basis_unit": 100.0,
                "asset_sector": "L1",
                "tlh_threshold_pnl": -10.0,
                "tlh_threshold_pct": None,
                "substitute_blacklist": [],
                "wash_sale_cooldown_until": None,
                "monitoring_recommended": True,
                "reasoning": "Invented position.",
            }
        )
        adapter = ScriptedOnboardingAdapter([invalid, valid_candidate()])
        graph = build_graph(
            InMemorySaver(),
            HarnessDependencies(onboarding=adapter, persistence=_NoWritePersistence()),
        )

        paused = graph.invoke(
            onboarding_input("repair-success"),
            config={"configurable": {"thread_id": "repair-success"}},
        )

        self.assertEqual(paused["phase"], "awaiting_user_approval")
        self.assertEqual(paused["repair_count"], 1)
        self.assertEqual(len(adapter.repair_calls), 1)
        errors = adapter.repair_calls[0]["errors"]
        self.assertTrue(any("positions_watch[2].symbol" in error and "extra" in error for error in errors))
        self.assertIn("positions_watch[0].tlh_threshold_pnl must be a finite negative number", errors)
        self.assertIn("positions_watch[0].tlh_threshold_pct must be between -50 and -1", errors)
        self.assertIn("positions_watch[0].reasoning must be a non-empty string", errors)
        self.assertEqual(paused["validation_history"][0], errors)

    def test_invalid_after_repair_goes_to_manual_review_without_side_effects(self) -> None:
        invalid = valid_candidate()
        invalid["positions_watch"][0]["monitoring_recommended"] = "yes"
        adapter = ScriptedOnboardingAdapter([invalid, invalid])
        persistence = _NoWritePersistence()
        graph = build_graph(
            InMemorySaver(),
            HarnessDependencies(onboarding=adapter, persistence=persistence),
        )

        result = graph.invoke(
            onboarding_input("repair-fails"),
            config={"configurable": {"thread_id": "repair-fails"}},
        )

        self.assertEqual(result["final_status"], "manual_review")
        self.assertEqual(result["repair_count"], 1)
        self.assertEqual(len(result["validation_history"]), 2)
        self.assertEqual(persistence.write_calls, [])
        self.assertEqual(persistence.cron_calls, [])
        self.assertIsNotNone(result["audit_record"])

    def test_singapore_cannot_recommend_monitoring_or_thresholds(self) -> None:
        pack = onboarding_input()
        pack["jurisdiction"] = "Singapore"
        candidate = valid_candidate()
        candidate["jurisdiction"] = "Singapore"

        errors = validate_candidates(pack, candidate)

        self.assertIn(
            "positions_watch[0].monitoring_recommended must be false when TLH is not applicable",
            errors,
        )
        self.assertIn(
            "positions_watch[0].tlh_threshold_pnl must be null when TLH is not applicable",
            errors,
        )
        self.assertIn(
            "positions_watch[0].tlh_threshold_pct must be null when TLH is not applicable",
            errors,
        )

    def test_rejection_is_audited_without_write(self) -> None:
        persistence = _NoWritePersistence()
        graph = build_graph(
            InMemorySaver(),
            HarnessDependencies(
                onboarding=ScriptedOnboardingAdapter([valid_candidate()]),
                persistence=persistence,
            ),
        )
        thread = {"configurable": {"thread_id": "reject"}}
        graph.invoke(onboarding_input("reject"), config=thread)

        result = graph.invoke(Command(resume={"approved": False}), config=thread)

        self.assertEqual(result["final_status"], "rejected")
        self.assertEqual(result["user_decision"], "rejected")
        self.assertEqual(persistence.write_calls, [])
        self.assertEqual(persistence.cron_calls, [])
        self.assertEqual(result["audit_record"]["final_status"], "rejected")

    def test_stale_snapshot_at_prewrite_goes_to_manual_review(self) -> None:
        source = onboarding_input("stale")
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "monitor_config.json"
            persistence = AtomicMonitorConfigAdapter(
                config_path,
                current_snapshot_hash="not-current",
                authorization_valid=True,
            )
            graph = build_graph(
                InMemorySaver(),
                HarnessDependencies(
                    onboarding=ScriptedOnboardingAdapter([valid_candidate()]),
                    persistence=persistence,
                ),
            )
            thread = {"configurable": {"thread_id": "stale"}}
            paused = graph.invoke(source, config=thread)

            result = graph.invoke(approve(paused), config=thread)

            self.assertEqual(result["final_status"], "manual_review")
            self.assertFalse(config_path.exists())
            self.assertFalse(result["pre_write_result"]["snapshot_current"])
            self.assertIn("pre_write_check.snapshot_current must be true", result["validation_errors"])
            self.assertEqual(result["audit_record"]["final_status"], "manual_review")

    def test_write_failure_is_audited_and_never_starts_cron(self) -> None:
        persistence = _FailingWritePersistence()
        graph = build_graph(
            InMemorySaver(),
            HarnessDependencies(
                onboarding=ScriptedOnboardingAdapter([valid_candidate()]),
                persistence=persistence,
            ),
        )
        thread = {"configurable": {"thread_id": "write-failure"}}
        paused = graph.invoke(onboarding_input("write-failure"), config=thread)

        result = graph.invoke(approve(paused), config=thread)

        self.assertEqual(result["final_status"], "write_failed")
        self.assertEqual(len(persistence.write_calls), 1)
        self.assertEqual(persistence.cron_calls, [])
        self.assertEqual(result["write_result"]["status"], "failed")
        self.assertEqual(result["audit_record"]["final_status"], "write_failed")

    def test_resume_requires_the_exact_presented_candidate_hash(self) -> None:
        for supplied_hash in (None, "wrong-hash"):
            with self.subTest(supplied_hash=supplied_hash), tempfile.TemporaryDirectory() as tmp:
                source = onboarding_input(f"wrong-hash-{supplied_hash}")
                path = Path(tmp) / "monitor.json"
                graph = build_graph(
                    InMemorySaver(),
                    HarnessDependencies(
                        onboarding=ScriptedOnboardingAdapter([valid_candidate()]),
                        persistence=AtomicMonitorConfigAdapter(
                            path,
                            current_snapshot_hash=canonical_hash(source["source_snapshot"]),
                            authorization_valid=True,
                        ),
                    ),
                )
                thread = {"configurable": {"thread_id": source["onboarding_id"]}}
                paused = graph.invoke(source, config=thread)
                resume = Command(resume={"approved": True, "candidate_hash": supplied_hash})

                result = graph.invoke(resume, config=thread)

                self.assertEqual(result["final_status"], "manual_review")
                self.assertFalse(path.exists())
                self.assertIn(
                    "approval.candidate_hash must match the presented candidate hash",
                    result["validation_errors"],
                )

    def test_candidate_tampering_after_interrupt_blocks_approval(self) -> None:
        source = onboarding_input("candidate-tamper")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "monitor.json"
            graph = build_graph(
                InMemorySaver(),
                HarnessDependencies(
                    onboarding=ScriptedOnboardingAdapter([valid_candidate()]),
                    persistence=AtomicMonitorConfigAdapter(
                        path,
                        current_snapshot_hash=canonical_hash(source["source_snapshot"]),
                        authorization_valid=True,
                    ),
                ),
            )
            thread = {"configurable": {"thread_id": "candidate-tamper"}}
            paused = graph.invoke(source, config=thread)
            tampered = deepcopy(paused["candidate"])
            tampered["positions_watch"][1]["monitoring_recommended"] = True
            tampered["positions_watch"][1]["tlh_threshold_pct"] = -5.0
            graph.update_state(thread, {"candidate": tampered})

            result = graph.invoke(approve(paused), config=thread)

            self.assertEqual(result["final_status"], "manual_review")
            self.assertFalse(path.exists())
            self.assertIn(
                "candidate hash changed after approval presentation",
                result["validation_errors"],
            )

    def test_prewrite_blocks_write_intent_or_final_config_tampering(self) -> None:
        for target in ("write_intent", "final_config"):
            with self.subTest(target=target):
                source = onboarding_input(f"tamper-{target}")
                candidate = valid_candidate()
                approved_at = "2026-07-05T12:00:00+00:00"
                candidate_hash = canonical_hash(candidate)
                final_config = {
                    "version": 1,
                    "jurisdiction": "AU",
                    "valuation_currency": "AUD",
                    "source_snapshot_id": "snapshot-1",
                    "positions_watch": [deepcopy(candidate["positions_watch"][0])],
                    "executed_tlh": [],
                    "last_evaluated": approved_at,
                }
                intent = {
                    "onboarding_id": source["onboarding_id"],
                    "approved_candidate_hash": candidate_hash,
                    "snapshot_hash": canonical_hash(source["source_snapshot"]),
                    "approved_at": approved_at,
                    "final_config": deepcopy(final_config),
                    "final_config_hash": canonical_hash(final_config),
                }
                if target == "write_intent":
                    intent["final_config"]["positions_watch"].append(
                        {"symbol": "SOL", "monitoring_recommended": True}
                    )
                else:
                    final_config["positions_watch"].append(
                        {"symbol": "SOL", "monitoring_recommended": True}
                    )

                errors = validate_pre_write_integrity(
                    source,
                    candidate,
                    candidate_hash,
                    approved_at,
                    intent,
                    final_config,
                )

                self.assertTrue(any("final_config" in error for error in errors), errors)

    def test_canonical_hash_ignores_dictionary_key_order(self) -> None:
        left = {"b": {"y": 2, "x": 1}, "a": [3, 4]}
        right = {"a": [3, 4], "b": {"x": 1, "y": 2}}

        self.assertEqual(canonical_hash(left), canonical_hash(right))

    def test_validation_enforces_exact_facts_and_strict_field_types(self) -> None:
        candidate = valid_candidate()
        item = candidate["positions_watch"][0]
        item["quantity"] = True
        item["cost_basis_unit"] = float("inf")
        item["asset_sector"] = "DeFi"
        item["substitute_blacklist"] = ["WETH", 7]
        item["wash_sale_cooldown_until"] = 123

        errors = validate_candidates(onboarding_input(), candidate)

        self.assertIn("positions_watch[0].quantity must be a finite number matching source_snapshot.positions[0].quantity", errors)
        self.assertIn("positions_watch[0].cost_basis_unit must be a finite number matching source_snapshot.positions[0].cost_basis_unit", errors)
        self.assertIn("positions_watch[0].asset_sector must match source_snapshot.positions[0].asset_sector", errors)
        self.assertIn("positions_watch[0].substitute_blacklist must be a list of strings", errors)
        self.assertIn("positions_watch[0].wash_sale_cooldown_until must be a string or null", errors)

    def test_validation_reports_non_string_symbol_instead_of_raising(self) -> None:
        candidate = valid_candidate()
        candidate["positions_watch"][0]["symbol"] = ["ETH"]

        errors = validate_candidates(onboarding_input(), candidate)

        self.assertIn("positions_watch[0].symbol must be a string", errors)

    def test_atomic_adapter_repeated_identical_write_is_already_applied(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "monitor.json"
            adapter = AtomicMonitorConfigAdapter(
                path,
                current_snapshot_hash="snapshot-hash",
                authorization_valid=True,
            )
            config = {"version": 1, "positions_watch": []}

            first = adapter.write_monitor_config(config, "key-1")
            second = adapter.write_monitor_config(deepcopy(config), "key-2")

            self.assertEqual(first["status"], "written")
            self.assertEqual(second["status"], "already_applied")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), config)

    def test_config_idempotency_key_cannot_replay_old_content_or_change_meaning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "monitor.json"
            adapter = AtomicMonitorConfigAdapter(path, authorization_valid=True)
            old = {"version": 1, "positions_watch": [{"symbol": "ETH"}]}
            new = {"version": 1, "positions_watch": [{"symbol": "BTC"}]}

            adapter.write_monitor_config(old, "old-key")
            adapter.write_monitor_config(new, "new-key")
            replay = adapter.write_monitor_config(old, "old-key")
            conflict = adapter.write_monitor_config(old, "new-key")

            self.assertEqual(replay["status"], "already_applied")
            self.assertEqual(conflict["status"], "failed")
            self.assertEqual(conflict["error"], "idempotency_key_conflict")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), new)
            ledger = json.loads((Path(tmp) / "monitor.json.idempotency.json").read_text("utf-8"))
            self.assertEqual(ledger["config"]["old-key"]["config_hash"], canonical_hash(old))
            self.assertEqual(ledger["config"]["new-key"]["config_hash"], canonical_hash(new))

    def test_unknown_config_key_with_existing_content_is_registered_without_rewrite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "monitor.json"
            adapter = AtomicMonitorConfigAdapter(path, authorization_valid=True)
            config = {"version": 1, "positions_watch": []}
            adapter.write_monitor_config(config, "first-key")
            original_stat = path.stat()

            result = adapter.write_monitor_config(config, "second-key")

            self.assertEqual(result["status"], "already_applied")
            self.assertEqual(path.stat().st_mtime_ns, original_stat.st_mtime_ns)
            ledger = json.loads((Path(tmp) / "monitor.json.idempotency.json").read_text("utf-8"))
            self.assertEqual(ledger["config"]["second-key"]["config_hash"], canonical_hash(config))

    def test_cron_idempotency_calls_starter_once_and_returns_recorded_result(self) -> None:
        calls: list[tuple[dict, str]] = []

        def starter(config: dict, idempotency_key: str) -> dict:
            calls.append((config, idempotency_key))
            return {"status": "started", "started": True, "job_id": "cron-123"}

        with tempfile.TemporaryDirectory() as tmp:
            adapter = AtomicMonitorConfigAdapter(
                Path(tmp) / "monitor.json",
                cron_starter=starter,
            )
            config = {"version": 1, "positions_watch": []}

            first = adapter.start_monitoring_cron(config, "cron-key")
            second = adapter.start_monitoring_cron(config, "cron-key")
            conflict = adapter.start_monitoring_cron(
                {"version": 2, "positions_watch": []}, "cron-key"
            )

            self.assertEqual(first, second)
            self.assertEqual(first["job_id"], "cron-123")
            self.assertEqual(len(calls), 1)
            self.assertEqual(conflict["status"], "failed")
            self.assertEqual(conflict["error"], "idempotency_key_conflict")

    def test_cron_started_without_job_id_is_failed_and_recorded(self) -> None:
        calls = 0

        def starter(config: dict, idempotency_key: str) -> dict:
            nonlocal calls
            calls += 1
            return {"status": "started", "started": True}

        with tempfile.TemporaryDirectory() as tmp:
            adapter = AtomicMonitorConfigAdapter(
                Path(tmp) / "monitor.json",
                cron_starter=starter,
            )
            config = {"version": 1, "positions_watch": []}

            first = adapter.start_monitoring_cron(config, "cron-key")
            second = adapter.start_monitoring_cron(config, "cron-key")

            self.assertEqual(first["status"], "failed")
            self.assertFalse(first["started"])
            self.assertEqual(first["error"], "started cron requires a non-empty job_id")
            self.assertEqual(first, second)
            self.assertEqual(calls, 1)

    def test_graph_passes_a_stable_cron_idempotency_key(self) -> None:
        persistence = _SuccessfulPersistence()
        graph = build_graph(
            InMemorySaver(),
            HarnessDependencies(
                onboarding=ScriptedOnboardingAdapter([valid_candidate()]),
                persistence=persistence,
                now=lambda: "2026-07-05T12:00:00+00:00",
            ),
        )
        thread = {"configurable": {"thread_id": "cron-key"}}
        paused = graph.invoke(onboarding_input("cron-key"), config=thread)

        result = graph.invoke(approve(paused), config=thread)

        self.assertEqual(result["final_status"], "completed")
        self.assertEqual(len(persistence.cron_calls), 1)
        self.assertEqual(
            persistence.cron_calls[0]["idempotency_key"],
            result["cron_result"]["idempotency_key"],
        )
        self.assertTrue(persistence.cron_calls[0]["idempotency_key"])


class _NoWritePersistence:
    def __init__(self) -> None:
        self.write_calls: list[dict] = []
        self.cron_calls: list[dict] = []

    def refresh(self, write_intent: dict) -> dict:
        return {
            "valid": True,
            "snapshot_current": True,
            "destination_writable": True,
            "authorization_valid": True,
        }

    def write_monitor_config(self, config: dict, idempotency_key: str) -> dict:
        self.write_calls.append({"config": config, "idempotency_key": idempotency_key})
        raise AssertionError("write_monitor_config must not be called")

    def start_monitoring_cron(self, config: dict, idempotency_key: str) -> dict:
        self.cron_calls.append({"config": config, "idempotency_key": idempotency_key})
        raise AssertionError("start_monitoring_cron must not be called")


class _FailingWritePersistence(_NoWritePersistence):
    def write_monitor_config(self, config: dict, idempotency_key: str) -> dict:
        self.write_calls.append({"config": config, "idempotency_key": idempotency_key})
        return {"status": "failed", "error": "simulated write failure"}


class _SuccessfulPersistence(_NoWritePersistence):
    def write_monitor_config(self, config: dict, idempotency_key: str) -> dict:
        self.write_calls.append({"config": config, "idempotency_key": idempotency_key})
        return {"status": "written", "idempotency_key": idempotency_key}

    def start_monitoring_cron(self, config: dict, idempotency_key: str) -> dict:
        self.cron_calls.append({"config": config, "idempotency_key": idempotency_key})
        return {
            "status": "started",
            "started": True,
            "job_id": "cron-graph",
            "idempotency_key": idempotency_key,
        }


if __name__ == "__main__":
    unittest.main()
