"""Rule files written without admission.

A rule reshapes every later completion judgment, so a revision is admitted by the researcher. A file edited, added or
removed by hand still takes effect, like any other write, and leaves one confirmation, as a judgment-class field does
(HJ-12). What counts as accepted is a digest per file in the ledger's cursor. It moves only on an admission, a rollback
or a confirmation; the files found before anything was recorded are the starting point.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from .ledger import OPEN_STATUSES, Ledger, binding, digest, requirement_binding
from .messages import t
from .rules import PURPOSE_VERSION, RULES_RELATIVE, _locate

RULE_CONFIRMATION = "rule_confirmation"


def rule_files(root: Path, fallback_root: Path | None = None) -> dict:
    """File name -> content digest of every rule descriptor as it is on disk, whether or not it can be read."""
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(_locate(root, fallback_root, RULES_RELATIVE).glob("*.json"))}


def reads(name: str, sha: str) -> dict:
    """The read set a confirmation is bound to: the version of the file that was found ("" when it is gone)."""
    return {"rule_file": name, "sha": sha}


def register(ledger: Ledger, found: dict, accepted: dict, states: dict, registry: dict,
             config: dict, point_id: str) -> list:
    """Open one confirmation per file that is not the accepted version, and close it when the file is put back.
    Returns the transitions; caller holds the lock."""
    transitions, lang = [], config.get("language", "zh-CN")
    for name in sorted(set(found) | set(accepted)):
        sha, subject = found.get(name, ""), f"rule:{name}"
        issue_id = digest([subject, PURPOSE_VERSION])
        state, read_set = states.get(issue_id), reads(name, sha)
        if sha == accepted.get(name, ""):
            if state and state["status"] in OPEN_STATUSES:
                bound = requirement_binding(issue_id, state, registry[issue_id])
                check = ledger.check("met", requirement_id=RULE_CONFIRMATION, bound=bound, checked_state_ids=[subject],
                                     basis="the rule file is again the accepted version", point_id=point_id)
                ledger.transition(bound, "resolved", "check_met", point_id=point_id, summary=state.get("summary", ""),
                                  check_ids=[check["id"]])
                transitions.append(("resolved", registry[issue_id]))
            continue
        if state and state["status"] != "resolved" and state["read_digest"] == digest(read_set):
            continue  # this version is already waiting for the researcher, or was declined
        action = "opened" if state is None else "refreshed" if state["status"] in OPEN_STATUSES else "reopened"
        requirement = {"rule_id": RULE_CONFIRMATION, "rule_version": "", "purpose_version": PURPOSE_VERSION,
                       "binding": subject, "commitment_id": "", "kind": "maintenance", "executor": "human", "resolver": "human"}
        bound = binding(issue_id, (state or {}).get("generation", 0) + 1, purpose_version=PURPOSE_VERSION,
                        source_version_vector=digest(read_set))
        change = "rule.removed" if not sha else "rule.changed" if name in accepted else "rule.added"
        ledger.transition(bound, "open", action, point_id=point_id, summary=t(lang, change, file=name), read_set=read_set,
                          requirement=None if issue_id in registry else requirement, cause="src", miss_status="not_applicable")
        transitions.append((action, requirement))
    return transitions
