"""Packet records and historical run recovery."""

import hashlib
from datetime import datetime
from pathlib import Path

from .run_state import derive_task_state, run_state_ledger

RUN_LOG = "06_active_context/work_state/runner-logs/codex-runner-log-current.jsonl"  # the one run-state location


def run_ledger(root: Path, config: dict, runtime_scope: str):
    """The run-state ledger of this installation, or None in the public edition (Soul §5)."""
    if runtime_scope == "public_starter":
        return None
    return run_state_ledger(root / config.get("run_log", RUN_LOG), runtime_scope)


def run_lifecycle(session: str, run: str, observation: str, result: str, decision: str, side_effects: str) -> dict:
    """The five-axis snapshot of one run and the task state the run-state owner derives from it."""
    snapshot = {"session": session, "run": run, "observation": observation, "result": result,
                "side_effects": side_effects, "admission": {"decision_state": decision}}
    return {**snapshot, "derived": derive_task_state(snapshot)}


def run_record(run_id: str, status: str, task_id: str, *, side_effects: str = "") -> dict:
    """One run-state record for ``ros run``; its idempotency key is bound to the run id."""
    stamp = datetime.now().isoformat(timespec="seconds")
    record = {"id": run_id, "status": status, "created_at": stamp, "updated_at": stamp,
              "task_envelope": {"task_id": task_id, "run_id": run_id,
                                "idempotency_key": "idem:" + hashlib.sha256(run_id.encode("utf-8")).hexdigest(),
                                "client": {"request_id": run_id}}}
    if side_effects:
        record["error_envelope"] = {"side_effects": side_effects}
    return record
