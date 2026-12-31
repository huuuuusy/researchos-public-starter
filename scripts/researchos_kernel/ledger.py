"""Requirement ledger U and trajectory H, stored in the context-impact review ledger.

The kernel alone writes the ledger family configured by ``requirement_ledger``.
The JSON observation cursor checkpoints the completed prefix of the append-only
coordination JSONL. Extra rows can be legitimate after an interrupted write.
Older cursors prove only a lower bound, never the identity of the old stream.
The snapshot cache is disposable. Readers and writers share the ledger lock.

Issue transitions and checks carry the occurrence binding
``issue_id + occurrence_id + generation + attempt_id + rule_version +
purpose_version + source_version_vector``. Requirement state is never stored;
``derive_states`` replays the stream. The cursor is written last, so a crash
replays from the previous complete boundary.
"""

from __future__ import annotations

from itertools import islice
import hashlib
import json
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

from .atomic_files import append_lines, atomic_write_text, lock_path_for, runtime_state_transaction

SERIES_SCHEMA = "researchos_coordination_series_v1"
LEDGER_SCHEMA_ID = "researchos-context-impact-review-ledger-v1"
CURSOR_KEY = "researchos_kernel_boundary"
COLLECTIONS = {"trajectory", "observations", "decision_points", "episodes"}
TRAJECTORY_KINDS = {"issue_transition", "decision", "attempt", "effect", "check", "feedback", "ask"}
ISSUE_STATES = {"open", "deferred", "waiting", "resolved", "cancelled"}
# Report D5, judged in this order; the order is the priority. Same enum as the obligations contract.
CAUSES = ("initial", "miss", "scope", "src", "ver", "evid", "time")
CHECK_RESULTS = {"met", "unmet", "unknown", "not_evaluated"}
OPERATIONS = {"inspect", "clarify", "defer", "revise_with_sources", "retain_if_consistent", "compose", "retire", "admit", "rollback", "ask"}
OPEN_STATUSES = {"open", "deferred", "waiting"}
NOT_ASKED = "not_asked"  # the reason of a cancelled field confirmation that was recorded and never put to the researcher
ORIGIN = "researchos_kernel"
SCOPE_INTENT = "scope"  # a session whose intent is the whole frozen scope, not one commitment


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def digest(value) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def is_sha256(value: object) -> bool:
    """Whether ``value`` is a lowercase hex SHA-256 string, the form ``digest`` returns."""
    return isinstance(value, str) and len(value) == 64 and all(character in "0123456789abcdef" for character in value)


def landed_or_undone(payload: dict) -> str:
    """Whether a candidate already went through admission, read off the admission axes (HJ-2:
    no merged `confirmed` state). A legacy record from before the axes carries `admitted`."""
    mutation = (payload.get("admission_state") or {}).get("mutation_state", "")
    if mutation in {"applied", "rolled_back"}:
        return mutation
    return "applied" if payload.get("admitted") else ""


def binding(issue_id: str = "", generation: int = 0, attempt_id: str = "", rule_version: str = "",
            purpose_version: str = "", source_version_vector: str = "") -> dict:
    return {"issue_id": issue_id, "occurrence_id": digest([issue_id, generation]) if issue_id else "",
            "generation": generation, "attempt_id": attempt_id, "rule_version": rule_version,
            "purpose_version": purpose_version, "source_version_vector": source_version_vector}


# Requirements the kernel registers itself, closed by a decision and not by a rule's check: the previous spec that
# cannot be recomputed (D5), a judgment-class field (HJ-12) and a rule file written without admission.
CONFIRMABLE = ("field:", "rule:", "access:")  # a direct write the researcher confirms by saying so (`ros decide … confirm`)
SELF_REGISTERED = ("spec:", *CONFIRMABLE)


def held_by_date(state: dict, today: date) -> bool:
    """Put off by the researcher's decision to a date or trigger that has not come: a source that changes
    meanwhile does not end it. Its read digest stays the earlier one, so once due it is raised on the newer source."""
    trigger = state.get("reopen_trigger", "") if state["status"] == "waiting" else \
        f"date:{state.get('deferred_until', '')}" if state["status"] == "deferred" else ""
    if trigger.startswith("date:"):
        return trigger[5:] > today.isoformat()
    return trigger.startswith("event:") or trigger == "next_specification"


def requirement_key(binding_key: str) -> str:
    """The scope key a requirement is about: judgment:, commitment: as is; an edge by its source node;
    a field confirmation by the commitment whose field it is (HJ-12)."""
    kind, _, rest = binding_key.partition(":")
    if kind == "edge":
        return rest.split("|", 1)[0]
    if kind == "field":
        return "commitment:" + rest.split("#", 1)[0]
    return binding_key


def requirement_binding(issue_id: str, state: dict, registration: dict) -> dict:
    """The binding of a requirement's current generation, as its state and registration record it."""
    return binding(issue_id, state["generation"], rule_version=registration.get("rule_version", ""),
                   purpose_version=registration.get("purpose_version", ""), source_version_vector=state["read_digest"])


class IncompleteLedger(ValueError):
    """A known missing ledger component must be restored before another boundary."""


class Ledger:
    def __init__(self, ledger_path: Path, *, require_history: str = ""):
        self.path = Path(ledger_path)
        stem = self.path.name[:-5] if self.path.name.endswith(".json") else self.path.name
        self.records_path = self.path.with_name(f"{stem}.coordination.jsonl")
        self.cache_path = self.path.with_name(f"{stem}.snapshot-cache.json")
        self.candidates_path = self.path.with_name(f"{stem}.candidates.jsonl")
        # The text each basis version was pinned against, so a later change can be shown, not just
        # announced; a pin that matches no commit could otherwise only be re-confirmed blind.
        self.basis_texts_path = self.path.with_name(f"{stem}.basis-texts.jsonl")
        self.lock_path = lock_path_for(self.path)
        self._parsed = (None, None)  # (size and mtime of the record stream, its rows): see `records`

        self.require_history = require_history
        if require_history:
            self.refuse_incomplete()

    def _history_counts(self, cursor: dict) -> dict:
        if not cursor.get("access"):
            raise IncompleteLedger("Missing accepted access. Restore the matching private recovery package first.")
        counts = {}
        for path in (self.candidates_path, self.basis_texts_path):
            rows = path.read_bytes().count(b"\n") if path.is_file() else 0
            if rows < max(1, cursor.get("history_counts", {}).get(path.name, 0)):
                raise IncompleteLedger(f"{path.name} missing or truncated. Restore the matching recovery package.")
            counts[path.name] = rows
        return counts

    def family(self) -> set:
        """Every file the kernel may create; used by the no-second-store check."""
        return {self.path, self.records_path, self.cache_path, self.candidates_path, self.basis_texts_path,
                self.lock_path}

    def basis_texts(self) -> dict:
        """version (full sha256) -> {"ref", "text"} for every basis text kept so far."""
        found = {}
        for line in self._lines(self.basis_texts_path):
            try:
                row = json.loads(line)
            except ValueError:
                continue  # a damaged line loses one text, never the store
            found[row.get("version", "")] = row
        return found

    @staticmethod
    def _lines(path: Path) -> list:
        """Split on LF only, preserving Unicode separators. Ignore a torn tail until the next append."""
        try:
            return path.read_bytes().split(b"\n")[:-1]
        except FileNotFoundError:
            return []

    def keep_basis_texts(self, texts: dict) -> int:
        """Append ``{version: (ref, text)}`` rows not kept yet; returns how many were new."""
        known = self.basis_texts()
        rows = [json.dumps({"version": version, "ref": ref, "text": text}, ensure_ascii=False, sort_keys=True)
                for version, (ref, text) in sorted(texts.items()) if version not in known]
        if rows:
            self.basis_texts_path.parent.mkdir(parents=True, exist_ok=True)
            append_lines(self.basis_texts_path, "\n".join(rows) + "\n")
        return len(rows)

    def lock(self):
        """Exclusive lock on the sibling lock file every reader of the ledger also takes (fails closed
        without a cross-process lock)."""
        return runtime_state_transaction(lock_path=self.lock_path)

    # -- ledger JSON (other readers keep their keys) -----------------------------------------
    def read_ledger(self) -> dict:
        if not self.path.exists():
            return {"schema_id": LEDGER_SCHEMA_ID, "updated_at": "", "events": {}, "notifications": {},
                    "observation_cursors": {}}
        try:
            ledger = json.loads(self.path.read_text(encoding="utf-8"))
        except ValueError as error:
            raise IncompleteLedger(f"{self.path.name}: invalid JSON. Restore matching ledger files from the same snapshot.") from error
        if (not isinstance(ledger, dict) or ledger.get("schema_id") != LEDGER_SCHEMA_ID
                or not isinstance(ledger.get("events"), dict) or not isinstance(ledger.get("notifications"), dict)):
            raise ValueError(f"{self.path.name}: not a context-impact review ledger")
        if not isinstance(ledger.setdefault("observation_cursors", {}), dict):
            raise ValueError(f"{self.path.name}: invalid observation_cursors")
        return ledger

    def _write_ledger(self, ledger: dict) -> None:
        ledger.setdefault("coordination_series", {
            "schema": SERIES_SCHEMA, "series_id": uuid.uuid4().hex, "origin": ORIGIN,
            "use": "requirement_ledger", "clock": "utc_recorded_seconds",
            "records_file": self.records_path.name,
            "coverage": "scheduler rule requirements; legacy review kinds keep their notification records",
        })
        ledger["updated_at"] = now_iso()
        atomic_write_text(self.path, json.dumps(ledger, ensure_ascii=False, indent=2) + "\n")

    # -- record stream -------------------------------------------------------------------------
    def records(self, collection: str | None = None) -> list:
        """Parsed once per version of the file in this process: one command replays the stream some twenty times.
        The stat is taken before the read, so a row appended in between only costs the next call a re-read. The
        list is the caller's; the rows are shared and read-only."""
        try:
            stat = self.records_path.stat()
            version = (stat.st_size, stat.st_mtime_ns)
        except FileNotFoundError:
            version = None
        if self._parsed[0] != version or self._parsed[1] is None:
            rows = []
            for number, line in enumerate(self._lines(self.records_path), 1):
                if not line.strip():
                    continue
                try:
                    rows.append(json.loads(line))
                except ValueError as error:
                    raise IncompleteLedger(f"{self.records_path.name}:{number}: corrupt record. Restore matching ledger files.") from error
            self._parsed = (version, rows)
        return [row for row in self._parsed[1] if collection is None or row.get("collection") == collection]

    def trajectory(self) -> list:
        return self.records("trajectory")

    def _append(self, rows: list) -> list:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        append_lines(self.records_path, "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows))
        self._parsed = (None, None)  # read back what was written, whatever the file system's clock resolution
        return rows

    def append(self, collection: str, fields: dict, *, record_id: str = "", at: str = "") -> dict:
        if collection not in COLLECTIONS:
            raise ValueError(f"unknown collection: {collection}")
        row = {"collection": collection, "id": record_id or uuid.uuid4().hex, **fields}
        if collection == "trajectory":
            if row.get("kind") not in TRAJECTORY_KINDS:
                raise ValueError(f"unknown trajectory kind: {row.get('kind')}")
            stamp = at or now_iso()
            row = {"episode_id": "", "point_id": "", "at": stamp, "available_at": stamp,
                   "availability_reason": "recorded_by_runtime", "origin": ORIGIN, "evidence_ids": [],
                   "measurements": {}, **row}
        return self._append([row])[0]

    def _trajectory(self, kind: str, payload: dict, *, point_id: str = "", episode_id: str = "",
                    evidence_ids: list | None = None) -> dict:
        return self.append("trajectory", {"kind": kind, "point_id": point_id, "episode_id": episode_id,
                                          "evidence_ids": evidence_ids or [], "payload": payload})

    def transition(self, bound: dict, to: str, reason: str, *, point_id: str = "", requirement: dict | None = None,
                   summary: str = "", read_set: list | None = None, until: str = "", check_ids: list | None = None,
                   previous_transition_id: str = "", reopen_trigger: str = "", cause: str = "",
                   miss_status: str = "", seen: list | None = None) -> dict:
        """``cause`` is the one attribution (report D5) of a transition that creates work: a first registration, a new
        generation or a reopening; a decision's moves carry none. ``seen``: what a put-off item, its subject gone, was last read on."""
        if to not in ISSUE_STATES:
            raise ValueError(f"unknown issue state: {to}")
        if cause and cause not in CAUSES:
            raise ValueError(f"unknown cause: {cause}")
        payload = {"issue_id": bound["issue_id"], "requirement_id": (requirement or {}).get("rule_id", ""),
                   "scope_object_ids": list(read_set or []), "to": to, "reason": reason,
                   "check_ids": list(check_ids or []), "previous_transition_id": previous_transition_id,
                   "binding": bound, "summary": summary, "reopen_trigger": reopen_trigger,
                   "cause": cause, "miss_status": miss_status if cause else ""}
        payload.update({key: value for key, value in (("requirement", requirement), ("until", until), ("seen", seen)) if value})
        return self._trajectory("issue_transition", payload, point_id=point_id)

    def relayed_words(self, judgment_id: str) -> str:
        """What the agent that relayed the latest admission quoted the researcher as saying (``ros admit --said``)."""
        details = [row["payload"]["detail"] for row in self.trajectory() if row.get("kind") == "decision"]
        return next((d.get("said", "") for d in reversed(details)
                     if d.get("how") == "admit_candidate" and d.get("object_id") == judgment_id), "")

    def decision(self, operation: str, *, bound: dict | None = None, read_set: list | None = None,
                 candidate_ids: list | None = None, permission_state: str = "not_required", detail: dict | None = None,
                 episode_id: str = "") -> dict:
        if operation not in OPERATIONS:
            raise ValueError(f"unknown operation: {operation}")
        bound = bound or binding()
        return self._trajectory("decision", {"issue_id": bound["issue_id"], "operation": operation, "bindings": bound,
                                             "read_set": list(read_set or []), "candidate_ids": list(candidate_ids or []),
                                             "permission_state": permission_state, "detail": detail or {}},
                                episode_id=episode_id)

    def ask(self, ask_id: str, *, class_key: str, issue_ids: list, check_id: str, basis_version: str, options: list,
            state: str, answer: str = "", reopen_trigger: str = "", detail: dict | None = None,
            point_id: str = "") -> dict:
        """One bounded question (report D3). Append-only: the latest row per ask_id is its state."""
        return self._trajectory("ask", {"ask_id": ask_id, "class_key": class_key, "issue_ids": list(issue_ids),
                                        "check_id": check_id, "basis_version": basis_version, "options": list(options),
                                        "state": state, "answer": answer, "reopen_trigger": reopen_trigger,
                                        "detail": detail or {}}, point_id=point_id)

    def restate_ask(self, ask_id: str, question: dict, issue_id: str, state: str, **changes) -> dict:
        """Record a question's next state (answered, withdrawn), keeping what identifies it."""
        return self.ask(ask_id, class_key=question.get("class_key", ""), issue_ids=[issue_id],
                        check_id=question.get("check_id", ""), basis_version=question.get("basis_version", ""),
                        options=question.get("options", []), state=state, **changes)

    def asks(self, trajectory: list | None = None) -> dict:
        found = {}
        for row in trajectory if trajectory is not None else self.trajectory():
            if row.get("kind") == "ask":
                found[row["payload"]["ask_id"]] = dict(row["payload"], at=row.get("at", ""))
        return found

    def attempt(self, decision_id: str, status: str, output_ids: list, detail: dict | None = None) -> dict:
        return self._trajectory("attempt", {"decision_id": decision_id, "status": status,
                                            "output_ids": list(output_ids), "detail": detail or {}})

    def effect(self, attempt_id: str, changes: list, *, knowledge: str = "observed", unchanged: list | None = None,
               detail: dict | None = None, record_id: str = "") -> dict:
        return self.append("trajectory", {"kind": "effect", "point_id": "", "episode_id": "", "evidence_ids": [],
                                          "payload": {"attempt_id": attempt_id, "knowledge": knowledge,
                                                      "changes": changes, "unchanged_object_ids": list(unchanged or []),
                                                      "detail": detail or {}}},
                           record_id=record_id)

    def check(self, result: str, *, requirement_id: str, attempt_id: str = "", bound: dict | None = None,
              checked_state_ids: list | None = None, supports_effect_ids: list | None = None, basis: str = "",
              point_id: str = "", evidence_ids: list | None = None, reason_code: str = "") -> dict:
        """``reason_code`` says which kind of unknown this is (report CC-11), so the kind is on the
        record rather than parsed back out of the basis prose."""
        if result not in CHECK_RESULTS:
            raise ValueError(f"unknown check result: {result}")
        return self._trajectory("check", {"attempt_id": attempt_id, "requirement_id": requirement_id, "result": result,
                                          "checked_state_ids": list(checked_state_ids or []),
                                          "supports_effect_ids": list(supports_effect_ids or []), "basis": basis,
                                          "reason_code": reason_code,
                                          "binding": bound or binding()}, point_id=point_id,
                                evidence_ids=evidence_ids)

    def observation(self, *, changed_state_ids: list, state_count: int, source_version_vector: str,
                    detail: dict | None = None) -> dict:
        return self.append("observations", {"time": now_iso(), "unknown_times": [], "state_ids": [],
                                            "state_count": state_count, "changed_state_ids": changed_state_ids,
                                            "causal_parents": [], "evidence_ids": [],
                                            "source_version_vector": source_version_vector, "detail": detail or {}})

    def decision_point(self, *, cutoff: str, point_id: str = "", episode_id: str = "", context_id: str = "") -> dict:
        return self.append("decision_points", {"episode_id": episode_id, "context_id": context_id,
                                               "cutoff": cutoff, "origin": ORIGIN}, record_id=point_id)

    def episode(self, episode_id: str, *, start: str = "", end: str = "", object_ids: list | None = None,
                detail: dict | None = None, outcome: str = "", held: list | None = None, asked: int = 0) -> dict:
        """``outcome`` is Out_ε (complete / complete_with_held / budget_stopped / human_stopped), set at the end."""
        return self.append("episodes", {"episode_id": episode_id, "boundary_basis": "ros_session",
                                        "object_ids": list(object_ids or []), "start": start, "end": end,
                                        "outcome": outcome, "held": list(held or []), "asked": asked,
                                        "detail": detail or {}})

    # -- candidates (CandidateEnvelope records live in this family, not in a second store) ----
    def record_candidate(self, envelope: dict, payload: dict | None = None) -> dict:
        row = {"candidate_id": envelope["candidate_id"], "envelope": envelope, "payload": payload or {},
               "recorded_at": now_iso()}
        self.candidates_path.parent.mkdir(parents=True, exist_ok=True)
        append_lines(self.candidates_path, json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        return row

    def candidates(self) -> dict:
        """Latest record per candidate id; the file is append-only, so a later row supersedes."""
        found = {}
        for number, line in enumerate(self._lines(self.candidates_path), 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError as error:
                raise ValueError(f"{self.candidates_path.name}:{number}: corrupt record") from error
            found[row.get("candidate_id", "")] = row
        return found

    # -- cursor ------------------------------------------------------------------------------------
    def read_cursor(self) -> dict:
        # A damaged ledger stops here, before the boundary appends anything it could not then save a cursor for.
        cursor = dict(self.read_ledger()["observation_cursors"].get(CURSOR_KEY) or {})
        self._refuse_half_a_ledger(cursor)
        try:
            cache = json.loads(self.cache_path.read_text(encoding="utf-8"))
            if self._cache_fits(cache, cursor.get("digest")):
                cursor.update(versions=cache["versions"], cache=cache.get("cache"), spec=cache.get("spec"))
        except (OSError, ValueError, TypeError, KeyError):
            pass
        return cursor  # a missing, damaged or mismatched cache only costs a full rescan

    @staticmethod
    def _cache_fits(cache, expected) -> bool:
        """Whether the cache belongs to the cursor and has the shape its readers rely on. May raise on a damaged one."""
        if not isinstance(cache, dict) or not expected or cache.get("digest") != expected:
            return False
        snapshot, spec = ({} if cache.get(key) is None else cache[key] for key in ("cache", "spec"))
        if not all(isinstance(part, dict) for part in (cache.get("versions"), snapshot, spec)):
            return False
        if spec:
            date.fromisoformat(spec["at"])
        files, lists = snapshot.get("files", {}), [spec.get(key, []) for key in ("evaluated", "members", "covered", "unattributed")]
        return (digest(cache["versions"]) == expected
                and isinstance(files, dict) and all(isinstance(row, dict) for row in files.values())
                and all(isinstance(spec.get(key, {}), dict) for key in ("rules", "sources", "owners"))
                and all(isinstance(rows, list) and all(isinstance(item, str) for item in rows) for rows in lists))

    def _refuse_half_a_ledger(self, cursor: dict) -> None:
        """Reject proven loss. A first scan interrupted before saving its cursor must still replay."""
        if cursor and not self.records():
            lost, kept = self.records_path, self.path
        elif not self.path.exists() and self._cursor_was_saved():
            lost, kept = self.path, self.records_path
        else:
            return self._refuse_lost_rows(cursor)
        raise IncompleteLedger(f"{lost.name} is missing or empty, but {kept.name} shows that it held records. Boundary stopped. "
                         f"Restore the matching {lost.name} beside {kept.name} before retrying. Do not create an empty file.")

    def _refuse_lost_rows(self, cursor: dict) -> None:
        """Only completed rows count. Old cursors without a count establish no lower bound."""
        least, held = cursor.get("records", 0), len(self.records())
        if type(least) is not int or least < 0:
            raise ValueError(f"{self.path.name}: invalid record count in {CURSOR_KEY}")
        if held < least:
            raise IncompleteLedger(f"{self.records_path.name} holds {held} records, but {self.path.name} was saved when it held {least}. "
                             f"Boundary stopped. Restore the matching {self.records_path.name} beside {self.path.name} before retrying.")

        if "records_sha256" in cursor and cursor["records_sha256"] != self._prefix_digest(least):
            raise IncompleteLedger(f"{self.records_path.name} does not match {self.path.name}. Boundary stopped. "
                                   "Restore both files from the same snapshot before retrying.")

    def _prefix_digest(self, count: int) -> str:
        lines = (line for line in self._lines(self.records_path) if line.strip())
        return hashlib.sha256(b"\n".join(line.rstrip(b"\r") for line in islice(lines, count))).hexdigest()

    def refuse_incomplete(self) -> None:
        """Stop a command before its first record when the ledger has certainly lost some: what it appended would hide it."""
        data = self.read_ledger()
        cursor = data["observation_cursors"].get(CURSOR_KEY) or {}
        if self.require_history and (data.get("coordination_series") or {}).get("series_id") != self.require_history:
            raise IncompleteLedger("Missing or mismatched ledger series. Restore the matching recovery package.")
        if self.require_history:
            self._history_counts(cursor)
        self._refuse_half_a_ledger(cursor)

    def _cursor_was_saved(self) -> bool:
        """Look for a session, delivered context or observation that required an earlier saved cursor."""
        for row in self.records():
            detail = row.get("detail") or (row.get("payload") or {}).get("detail") or {}
            if row.get("collection") == "decision_points" and row.get("context_id"):
                return True
            if row.get("kind") == "decision" and detail.get("action") == "context_delivered":
                return True
            if row.get("collection") == "observations" and (
                    detail.get("removed") or detail.get("added", row.get("state_count", 0)) < row.get("state_count", 0)):
                return True
        return False

    def write_cursor(self, cursor: dict) -> None:
        # The frozen spec of this boundary rides with the versions: the next boundary recomputes
        # `miss` against it. Losing this file costs a rescan and makes `miss` undefined once (D5).
        ledger = self.read_ledger()
        previous = ledger["observation_cursors"].get(CURSOR_KEY) or {}
        self._refuse_lost_rows(previous)  # before anything is written: a lower count must not become the new bound
        atomic_write_text(self.cache_path, json.dumps({"digest": cursor["digest"], "versions": cursor.get("versions", {}),
                                                  "cache": cursor.get("cache"), "spec": cursor.get("spec")},
                                                 ensure_ascii=False))
        saved = {"digest": cursor["digest"], "at": cursor.get("at", ""), "point_id": cursor.get("point_id", ""),
                 "records": len(self.records()), "rule_files": cursor.get("rule_files", {}),
                 "rules_on": cursor.get("rules_on", {}), "access": cursor.get("access"),
                 "seen": cursor.get("seen")}  # what each item is about, kept off the cache so that a deferral outlives it
        if self.require_history:
            saved["history_counts"] = self._history_counts(previous)
        if saved.get("history_counts") != previous.get("history_counts") or "records_sha256" not in previous or any(previous.get(k) != saved[k] for k in ("records", "digest", "at", "rule_files", "rules_on", "access", "seen")) \
                or "coordination_series" not in ledger:
            saved["records_sha256"] = self._prefix_digest(saved["records"])
            ledger["observation_cursors"][CURSOR_KEY] = saved
            self._write_ledger(ledger)

    def accept_rule_file(self, name: str, sha: str) -> None:
        """The version of a rule file (its digest, "" when it is gone) that was admitted or confirmed: a boundary
        opens a confirmation for any other. It is kept in the ledger, not in the cache, so losing the cache does not
        accept a change. Before the first boundary nothing is recorded. Caller holds the lock."""
        ledger = self.read_ledger()
        accepted = (ledger["observation_cursors"].get(CURSOR_KEY) or {}).get("rule_files")
        if accepted is not None and accepted.get(name, "") != sha:
            accepted.pop(name, None)
            accepted.update({name: sha} if sha else {})
            self._write_ledger(ledger)

    def accepted_access(self) -> dict | None:
        """What the last boundary left as accepted access (``access.settle``); None before the first one."""
        return (self.read_ledger()["observation_cursors"].get(CURSOR_KEY) or {}).get("access")

    def accept_access(self, value: dict) -> None:
        """Kept in the ledger for the reason above. Caller holds the lock."""
        ledger = self.read_ledger()
        ledger["observation_cursors"][CURSOR_KEY]["access"] = value
        self._write_ledger(ledger)

    # -- derived state -------------------------------------------------------------------------------
    def sessions(self) -> dict:
        """The Session axis, a projection of the episodes: id -> intent, day, start, ended."""
        found: dict = {}
        for row in self.records("episodes"):
            sid = row.get("episode_id", "")
            if row.get("start") and sid not in found:
                found[sid] = {"intent": (row.get("object_ids") or [SCOPE_INTENT])[0],
                              "day": row.get("detail", {}).get("day", ""), "start": row["start"], "ended": False}
            if row.get("end") and sid in found:
                found[sid]["ended"] = True
        return found

    def session_start(self, session_id: str) -> dict:
        """The row that opened a session ({} if none); its detail holds the frozen spec and scope."""
        return next((row for row in self.records("episodes")
                     if row.get("episode_id") == session_id and row.get("start")), {})

    def dispatches(self) -> tuple:
        """(dispatch decisions by run id, attempts by decision id)."""
        runs, attempts = {}, {}
        for row in self.trajectory():
            payload = row.get("payload", {})
            if row.get("kind") == "decision" and payload.get("detail", {}).get("action") == "run_dispatched":
                runs[payload["detail"]["run_id"]] = row
            elif row.get("kind") == "attempt" and payload.get("decision_id"):
                attempts.setdefault(payload["decision_id"], []).append(payload)
        return runs, attempts

    def open_runs(self, session_id: str = "") -> list:
        """Runs dispatched (in ``session_id``, or anywhere) that have not returned a usable result."""
        runs, attempts = self.dispatches()
        return [run_id for run_id, row in sorted(runs.items())
                if (not session_id or row.get("episode_id") == session_id)
                and not any(a.get("status") in {"returned", "failed", "invalid", "abandoned"}
                            and not a.get("detail", {}).get("retryable")
                            for a in attempts.get(row["id"], []))]

    def unresolved_runs(self, session_id: str) -> list:
        """CC-11: runs whose observation is unknown — we do not know whether the work happened. A run is
        resolved when it returned a usable result, when it failed before launch (nothing happened, side
        effects `none`), or when the researcher abandoned it and the unknown was recorded as such. A
        post-launch failure leaves side effects unknown and stays here: that is the run-observation
        unknown, and reading it as "nothing happened" is exactly the substitution CC-11 forbids."""
        runs, attempts = self.dispatches()
        unresolved = []
        for run_id, row in sorted(runs.items()):
            if session_id and row.get("episode_id") != session_id:
                continue
            resolved = False
            for attempt in attempts.get(row["id"], []):
                detail = attempt.get("detail", {})
                if detail.get("retryable"):
                    continue  # a corrected answer is still expected
                status = attempt.get("status")
                if status in {"returned", "abandoned"} or (status in {"failed", "invalid"}
                                                           and detail.get("side_effects") == "none"):
                    resolved = True
            if not resolved:
                unresolved.append(run_id)
        return unresolved

    def unadmitted_field_changes(self, field_changes: list, session_id: str) -> list:
        """Subtract only the exact field delta covered by successful admissions since this session's start.

        Replay field hashes, not just admitted judgment ids: an intervening hand edit breaks the chain.
        Missing receipts fail closed; rolled-back or incompletely recorded admissions grant no coverage.
        """
        if not field_changes:
            return []
        records = self.records()
        start = next((i for i, row in enumerate(records) if row.get("collection") == "episodes"
                      and row.get("episode_id") == session_id and row.get("start")), None)
        if start is None:
            return field_changes
        trajectory = [row for row in records[start + 1:] if row.get("collection") == "trajectory"]
        decisions = {row["id"]: row["payload"] for row in trajectory if row.get("kind") == "decision"
                     and row["payload"].get("operation") == "admit"
                     and row["payload"].get("detail", {}).get("how") == "admit_candidate"}
        attempts = {row["id"]: row["payload"] for row in trajectory if row.get("kind") == "attempt"
                    and row["payload"].get("status") == "applied"}
        candidates = self.candidates()
        expected = {(row["commitment_id"], row["field"]): digest(row["before"]) for row in field_changes}
        covered = set()
        for row in trajectory:
            if row.get("kind") != "effect":
                continue
            effect = row["payload"]
            detail = effect.get("detail", {})
            attempt = attempts.get(effect.get("attempt_id"), {})
            decision = decisions.get(attempt.get("decision_id"), {})
            candidate_id = detail.get("candidate_id")
            stored = candidates.get(candidate_id, {}).get("payload", {})
            if (not decision or candidate_id not in decision.get("candidate_ids", [])
                    or landed_or_undone(stored) != "applied"
                    or not detail.get("receipt_id") or detail["receipt_id"] != stored.get("receipt_id")
                    or detail.get("how") != "admit_candidate"):
                continue
            change = detail.get("commitment_field_change", {})
            key = (change.get("commitment_id"), change.get("field"))
            if key not in expected or change.get("before_digest") != expected[key]:
                continue
            expected[key] = change.get("after_digest")
            covered.add(key)
        return [row for row in field_changes if (row["commitment_id"], row["field"]) not in covered
                or digest(row["after"]) != expected[(row["commitment_id"], row["field"])]]

    def open_field_confirmations(self, field_changes: list, states: dict, registry: dict, *, rule: dict, summary, held=frozenset()) -> list:
        """HJ-12: a judgment-class commitment field written directly leaves a requirement that stays open
        until the researcher confirms it. Listing the change once is not confirmation — the same rule as a
        judgment block written without admission (HJ-8); only the object differs. The read set names the
        object and the value that was written, so a later edit is a new generation and opens it again; the
        value she already confirmed or declined, seen again by a later session's close, is not asked again (R9 B3).
        A (commitment, field) in ``held`` is not put to her: its value is recorded as not confirmed and not asked.
        ``rule`` holds rule_id, rule_version and purpose_version; ``summary(row)`` is the item's text."""
        registered = []
        with self.lock():
            for row in field_changes:
                subject = f"field:{row['commitment_id']}#{row['field']}"
                issue_id = digest([subject, rule["purpose_version"]])
                read_set = {f"commitment:{row['commitment_id']}": digest(row["after"]), "field": row["field"]}
                state = states.get(issue_id)
                same = bool(state) and state["read_digest"] == digest(read_set)
                aside = (row["commitment_id"], row["field"]) in held
                if same and not (aside and state["status"] == "open"):
                    if state["status"] not in OPEN_STATUSES:
                        row["answered"] = NOT_ASKED if state["reason"] == NOT_ASKED else state["status"]  # close says so instead of asking again
                    continue  # the same value, unconfirmed, confirmed or declined: one requirement, not one per session
                bound = binding(issue_id, (state or {}).get("generation", 0) + (not same),
                                purpose_version=rule["purpose_version"], source_version_vector=digest(read_set))
                if aside:
                    row["answered"] = NOT_ASKED
                self.transition(bound, "cancelled" if aside else "open", NOT_ASKED if aside else "opened" if state is None else "refreshed", requirement=None if issue_id in registry else {
                    **rule, "binding": subject, "commitment_id": row["commitment_id"], "kind": "maintenance",
                    "executor": "human", "resolver": "human"}, summary=state["summary"] if same else summary(row),
                    read_set=read_set, cause="" if aside else "src", miss_status="not_applicable")
                registered.append(issue_id)
        return registered

    def closure_receipts(self, trajectory: list | None = None) -> dict:
        """Episode closure receipts by id -> {"identity", "revoked", "record"}. A rollback of the
        transaction that wrote a closure revokes its receipt; the record stays as history."""
        rows = trajectory if trajectory is not None else self.trajectory()
        rolled_back = {row.get("payload", {}).get("detail", {}).get("transaction_id")
                       for row in rows if row.get("kind") == "effect"
                       and any(c.get("change") == "writeback_rolled_back" for c in row.get("payload", {}).get("changes", []))}
        found = {}
        for row in rows:
            payload = row.get("payload", {})
            changes = [c for c in payload.get("changes", []) if c.get("change") == "episode_closed"]
            if row.get("kind") == "effect" and changes:
                found[row["id"]] = {"identity": changes[0].get("episode_identity", ""), "record": row,
                                    "revoked": payload.get("detail", {}).get("transaction_id") in rolled_back}
        return found

    def requirements(self, trajectory: list | None = None) -> dict:
        found = {}
        for row in trajectory if trajectory is not None else self.trajectory():
            payload = row.get("payload", {})
            if row.get("kind") == "issue_transition" and payload.get("requirement"):
                found.setdefault(payload["issue_id"], payload["requirement"])
        return found

    def derive_states(self, trajectory: list | None = None) -> dict:
        """Replay the trajectory into per-requirement state. Pure and deterministic."""
        states, admitted, confirmed, relayed, own, history = {}, {}, {}, {}, {}, {}
        last_history = {}  # judgment id -> the text last kept as history
        asked = {}  # judgment id -> its confirmation requirement, which says what stood when an old history was recorded
        decisions, channels = {}, {}
        rows = trajectory if trajectory is not None else self.trajectory()
        # A rolled-back admission is not an admission: the same block pasted back needs confirming.
        rolled_back = {row.get("payload", {}).get("detail", {}).get("transaction_id") for row in rows
                       if row.get("kind") == "effect"
                       and any(c.get("change") == "writeback_rolled_back" for c in row.get("payload", {}).get("changes", []))}
        rolled_back.discard(None)
        rolled_back.discard("")
        for row in rows:
            kind, payload = row.get("kind"), row.get("payload", {})
            if kind == "decision":
                decisions[payload.get("issue_id", "")] = payload
                channels[row.get("id", "")] = payload.get("permission_state", "")
            elif kind == "issue_transition":
                bound = payload.get("binding", {})
                if str(payload.get("requirement", {}).get("binding", "")).startswith("judgment:") \
                        and payload["requirement"].get("rule_id") == "confirm_judgment_change":
                    asked[payload["requirement"]["binding"][9:]] = payload["issue_id"]
                state = states.setdefault(payload["issue_id"], {"status": "open", "generation": 0, "read_digest": "",
                                                                "deferred_until": "", "history": 0})
                # Only the decision bound to this transition can justify its waiting state.
                # Consume it once: a later executor transition must not inherit human permission.
                decision = decisions.pop(payload["issue_id"], {})
                held = state.get("put_off") or {key: state.get(key) for key in ("status", "deferred_until", "reopen_trigger", "decision")}
                state["put_off"] = dict(held, seen=payload["seen"]) if payload.get("seen") else {}  # kept while its subject is gone
                state["decision"] = held["decision"] if payload.get("reason") == "returned" else decision if decision.get("bindings") == bound else {}
                state["history"] += 1
                state["status"], state["reason"] = payload["to"], payload.get("reason", "")
                state["generation"] = bound.get("generation", state["generation"])
                state["read_digest"] = bound.get("source_version_vector", state["read_digest"])
                state["deferred_until"] = payload.get("until", "") if payload["to"] == "deferred" else ""
                state["reopen_trigger"] = payload.get("reopen_trigger", "") if payload["to"] == "waiting" else ""
                state["last_at"] = row.get("at", "")
                if payload.get("cause") and payload.get("reason") in {"opened", "reopened", "refreshed"}:
                    # a new generation derived by a rule: the version that derived it
                    state["rule_version"] = str(bound.get("rule_version", ""))
                    state["opened_at"] = row.get("at", "")
                    state["scope"] = payload.get("scope_object_ids", [])  # what it was raised on, kept once its subject is gone
                state["summary"] = payload.get("summary") or state.get("summary", "")
            elif kind == "effect" and payload.get("detail", {}).get("transaction_id") not in rolled_back:
                for change in payload.get("changes", []):
                    # Soul §3: a change confirmed after the fact (break-glass) closes its confirmation
                    # requirement and nothing more; it is never an admission. Older records say so
                    # through the `how` they were written with.
                    post_hoc = change.get("change") == "direct_change_confirmed" or (
                        change.get("change") == "judgment_admitted"
                        and payload.get("detail", {}).get("how") in {"confirm_existing_block", "reconfirm_confirmed"})
                    how, subject, content = payload.get("detail", {}).get("how", ""), change.get("object_id", ""), change.get("content_id", "")
                    if how in {"mark_history", "mark_history_confirmed"}:
                        # Keeping a judgment as history accepts nothing: the block has the acceptance its text had before,
                        # or none. Older records do not name that text, so they count only as far as it is certain:
                        # an admitted text as hers when no relay is among the versions, a confirmed one when its
                        # confirmation requirement stood resolved. Keeping it as history closed that requirement too, so
                        # after an earlier history a record keeps no more than that history had.
                        previous, last_history[subject] = last_history.get(subject), content
                        history.setdefault(subject, set()).add(content)
                        if change.get("change") == "judgment_kept_as_history":
                            before = change.get("from_content_id", "")
                            keep = [group for group in (admitted, confirmed, relayed, own) if before in group.get(subject, set())]
                        elif how == "mark_history":
                            keep = [admitted, relayed if relayed.get(subject) else own] if admitted.get(subject) else []
                        else:
                            resolved = states.get(asked.get(subject, ""), {}).get("status") == "resolved"
                            keep = [confirmed] if resolved and confirmed.get(subject) else []
                        if change.get("change") != "judgment_kept_as_history" and previous is not None:
                            keep = [group for group in keep if previous in group.get(subject, set())]
                        for group in keep:
                            group.setdefault(subject, set()).add(content)
                    elif post_hoc:
                        confirmed.setdefault(change.get("object_id", ""), set()).add(change.get("content_id", ""))
                    elif change.get("change") == "judgment_repinned":
                        # a mechanical re-pin to the same content (scripts/migrate_commitment_pins.py): the new
                        # block keeps whatever acceptance its old block had, and gains none of its own
                        for accepted in (admitted, confirmed, relayed, own):
                            if change.get("from_content_id") in accepted.get(change.get("object_id", ""), set()):
                                accepted[change["object_id"]].add(change.get("content_id", ""))
                    elif change.get("change") == "judgment_admitted":
                        admitted.setdefault(change.get("object_id", ""), set()).add(change.get("content_id", ""))
                        # Soul §3: an admission an agent relayed counts, and is shown as relayed, not as hers
                        if channels.get(payload.get("detail", {}).get("decision_id", "")) == "invoker_asserted":
                            relayed.setdefault(change.get("object_id", ""), set()).add(change.get("content_id", ""))
                        else:
                            own.setdefault(change.get("object_id", ""), set()).add(change.get("content_id", ""))
        return {"issues": states, "admitted_judgments": admitted, "confirmed_judgments": confirmed,
                "relayed_judgments": relayed, "own_admitted_judgments": own, "history_judgments": history}
