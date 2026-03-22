from __future__ import annotations

import json
import hashlib
import os
import tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any, Callable, Protocol, Sequence


class OnboardingAdapter(Protocol):
    def analyze(self, input_pack: dict[str, Any]) -> dict[str, Any]:
        """Return monitor onboarding candidates for the complete snapshot."""

    def repair(
        self,
        input_pack: dict[str, Any],
        candidate: dict[str, Any],
        errors: list[str],
    ) -> dict[str, Any]:
        """Return one repaired candidate after receiving all validation errors."""


class PersistenceAdapter(Protocol):
    def refresh(self, write_intent: dict[str, Any]) -> dict[str, Any]:
        """Refresh snapshot, destination, and authorization facts before writing."""

    def write_monitor_config(
        self, config: dict[str, Any], idempotency_key: str
    ) -> dict[str, Any]:
        """Atomically persist an approved monitor configuration."""

    def start_monitoring_cron(
        self, config: dict[str, Any], idempotency_key: str
    ) -> dict[str, Any]:
        """Start monitoring when a real starter exists, or report readiness."""


class ScriptedOnboardingAdapter:
    """Deterministic candidate source for tests and local harness demonstrations."""

    def __init__(self, outputs: Sequence[dict[str, Any]]) -> None:
        if not outputs:
            raise ValueError("outputs must contain at least one candidate")
        self._outputs = [deepcopy(output) for output in outputs]
        self._next = 0
        self.analyze_calls: list[dict[str, Any]] = []
        self.repair_calls: list[dict[str, Any]] = []

    def _take(self) -> dict[str, Any]:
        index = min(self._next, len(self._outputs) - 1)
        self._next += 1
        return deepcopy(self._outputs[index])

    def analyze(self, input_pack: dict[str, Any]) -> dict[str, Any]:
        self.analyze_calls.append(deepcopy(input_pack))
        return self._take()

    def repair(
        self,
        input_pack: dict[str, Any],
        candidate: dict[str, Any],
        errors: list[str],
    ) -> dict[str, Any]:
        self.repair_calls.append(
            {
                "input_pack": deepcopy(input_pack),
                "candidate": deepcopy(candidate),
                "errors": list(errors),
            }
        )
        return self._take()


class AtomicMonitorConfigAdapter:
    def __init__(
        self,
        config_path: str | os.PathLike[str],
        *,
        current_snapshot_hash: str | None = None,
        snapshot_refresher: Callable[[dict[str, Any]], Any] | None = None,
        authorization_valid: bool | Callable[[dict[str, Any]], bool] = False,
        cron_starter: Callable[[dict[str, Any], str], Any] | None = None,
    ) -> None:
        self.config_path = Path(config_path)
        self.ledger_path = self.config_path.with_name(
            f"{self.config_path.name}.idempotency.json"
        )
        self.current_snapshot_hash = current_snapshot_hash
        self.snapshot_refresher = snapshot_refresher
        self.authorization_valid = authorization_valid
        self.cron_starter = cron_starter

    def refresh(self, write_intent: dict[str, Any]) -> dict[str, Any]:
        expected_snapshot_hash = write_intent.get("snapshot_hash")
        snapshot_current = self._snapshot_is_current(write_intent, expected_snapshot_hash)
        authorization_valid = (
            bool(self.authorization_valid(write_intent))
            if callable(self.authorization_valid)
            else self.authorization_valid is True
        )
        valid = (
            isinstance(write_intent.get("approved_candidate_hash"), str)
            and isinstance(expected_snapshot_hash, str)
            and isinstance(write_intent.get("final_config"), dict)
        )
        return {
            "valid": valid,
            "snapshot_current": snapshot_current,
            "destination_writable": self._destination_is_writable(),
            "authorization_valid": authorization_valid,
        }

    def _snapshot_is_current(
        self, write_intent: dict[str, Any], expected_snapshot_hash: Any
    ) -> bool:
        if self.snapshot_refresher is not None:
            refreshed = self.snapshot_refresher(deepcopy(write_intent))
            if isinstance(refreshed, dict):
                if "snapshot_current" in refreshed:
                    return refreshed["snapshot_current"] is True
                refreshed = refreshed.get("snapshot_hash")
            if isinstance(refreshed, bool):
                return refreshed
            return isinstance(refreshed, str) and refreshed == expected_snapshot_hash
        return (
            isinstance(self.current_snapshot_hash, str)
            and self.current_snapshot_hash == expected_snapshot_hash
        )

    def _destination_is_writable(self) -> bool:
        if self.config_path.exists() and self.config_path.is_dir():
            return False
        parent = self.config_path.parent
        try:
            parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            return False
        if not parent.is_dir() or not os.access(parent, os.W_OK):
            return False
        return not self.config_path.exists() or os.access(self.config_path, os.W_OK)

    def write_monitor_config(
        self, config: dict[str, Any], idempotency_key: str
    ) -> dict[str, Any]:
        payload = _canonical_json_bytes(config)
        config_hash = hashlib.sha256(payload).hexdigest()
        ledger = self._load_ledger()
        recorded = ledger["config"].get(idempotency_key)
        if recorded is not None:
            if recorded.get("config_hash") != config_hash:
                return {
                    "status": "failed",
                    "error": "idempotency_key_conflict",
                    "idempotency_key": idempotency_key,
                }
            return {
                "status": "already_applied",
                "config_path": str(self.config_path),
                "idempotency_key": idempotency_key,
            }

        if self.config_path.exists():
            if self.config_path.is_dir():
                raise IsADirectoryError(str(self.config_path))
            try:
                existing = json.loads(self.config_path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError):
                existing = None
            if existing is not None and _canonical_json_bytes(existing) == payload:
                result = {
                    "status": "already_applied",
                    "config_path": str(self.config_path),
                    "idempotency_key": idempotency_key,
                }
                ledger["config"][idempotency_key] = {
                    "config_hash": config_hash,
                    "result": result,
                }
                self._write_ledger(ledger)
                return result

        parent = self.config_path.parent
        parent.mkdir(parents=True, exist_ok=True)
        self._atomic_write(self.config_path, payload)
        result = {
            "status": "written",
            "config_path": str(self.config_path),
            "idempotency_key": idempotency_key,
        }
        ledger["config"][idempotency_key] = {
            "config_hash": config_hash,
            "result": result,
        }
        self._write_ledger(ledger)
        return result

    def start_monitoring_cron(
        self, config: dict[str, Any], idempotency_key: str
    ) -> dict[str, Any]:
        config_hash = hashlib.sha256(_canonical_json_bytes(config)).hexdigest()
        ledger = self._load_ledger()
        recorded = ledger["cron"].get(idempotency_key)
        if recorded is not None:
            if recorded.get("config_hash") != config_hash:
                return {
                    "status": "failed",
                    "started": False,
                    "error": "idempotency_key_conflict",
                }
            return deepcopy(recorded["result"])

        if self.cron_starter is None:
            result = {"status": "ready", "started": False}
        else:
            try:
                returned = self.cron_starter(deepcopy(config), idempotency_key)
                if not isinstance(returned, dict):
                    result = {
                        "status": "failed",
                        "started": False,
                        "error": "cron starter returned a non-object",
                    }
                else:
                    result = deepcopy(returned)
                    started = result.get("started") is True
                    job_id = result.get("job_id")
                    if started and not (
                        isinstance(job_id, str) and bool(job_id.strip())
                    ):
                        result = {
                            "status": "failed",
                            "started": False,
                            "error": "started cron requires a non-empty job_id",
                        }
                    else:
                        result["started"] = started
                        result.setdefault("status", "started" if started else "ready")
            except Exception as exc:
                result = {
                    "status": "failed",
                    "started": False,
                    "error": f"{type(exc).__name__}: {exc}",
                }
        ledger["cron"][idempotency_key] = {
            "config_hash": config_hash,
            "result": deepcopy(result),
        }
        self._write_ledger(ledger)
        return result

    def _load_ledger(self) -> dict[str, Any]:
        if not self.ledger_path.exists():
            return {"version": 1, "config": {}, "cron": {}}
        value = json.loads(self.ledger_path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError("idempotency ledger must be an object")
        if not isinstance(value.get("config"), dict) or not isinstance(
            value.get("cron"), dict
        ):
            raise ValueError("idempotency ledger sections must be objects")
        value.setdefault("version", 1)
        return value

    def _write_ledger(self, ledger: dict[str, Any]) -> None:
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        self._atomic_write(self.ledger_path, _canonical_json_bytes(ledger))

    @staticmethod
    def _atomic_write(path: Path, payload: bytes) -> None:
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=path.parent, prefix=f".{path.name}.", delete=False
            ) as temporary:
                temporary.write(payload)
                temporary.flush()
                os.fsync(temporary.fileno())
                temporary_path = Path(temporary.name)
            os.replace(temporary_path, path)
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()


def _canonical_json_bytes(value: Any) -> bytes:
    return json.dumps(
        value, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
