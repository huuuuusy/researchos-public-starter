"""Rule files written without admission.

A rule reshapes every later completion judgment, so a revision is admitted by the researcher. A file edited, added or
removed by hand still takes effect, like any other write, and leaves one confirmation, as a judgment-class field does
(HJ-12). One part of an edit waits for that confirmation: switching off a rule whose accepted version was on. What counts as accepted is a digest per file in the ledger's cursor. It moves only on an admission, a rollback
or a confirmation; the files found before anything was recorded are the starting point.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .access import ACCESS_CONFIRMATION, accept, subjects
from .ledger import OPEN_STATUSES, Ledger, binding, digest, requirement_binding
from .messages import t
from .rules import PURPOSE_VERSION, RULES_RELATIVE, _locate

RULE_CONFIRMATION = "rule_confirmation"


def rule_files(root: Path, fallback_root: Path | None = None) -> dict:
    """File name -> content digest of every rule descriptor as it is on disk, whether or not it can be read."""
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(_locate(root, fallback_root, RULES_RELATIVE).glob("*.json"))}


def standing(root: Path, fallback_root: Path | None, cursor: dict) -> tuple:
    """(files found, files accepted, accepted files that are switched on, rules kept on). The third holds file name ->
    digest of everything but ``enabled``; the fourth rule id -> (file name, whether ``enabled`` is all that changed).
    A ledger that never recorded the third keeps nothing on for a file that already differs: what it was is unknown."""
    found, before, kept = rule_files(root, fallback_root), cursor.get("rules_on") or {}, {}
    accepted = cursor.get("rule_files", found)
    on = {name: rest for name, rest in before.items() if name in accepted and found.get(name) != accepted[name]}
    for name, sha in found.items():
        data, rest = _described(root, fallback_root, name)
        if data is None:
            continue
        off = data.get("enabled", True) is False
        if sha == accepted.get(name) and not off:
            on[name] = rest
        elif name in on and off:
            kept[data.get("id", "")] = (name, on[name] == rest)
    return found, accepted, on, kept


def _described(root: Path, fallback_root: Path | None, name: str) -> tuple:
    """(descriptor, digest of everything in it but ``enabled``) of one rule file; (None, "") when it does not read."""
    try:
        data = json.loads((_locate(root, fallback_root, RULES_RELATIVE) / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, ""
    return (data, digest({key: value for key, value in data.items() if key != "enabled"})) if isinstance(data, dict) else (None, "")


def not_running(root: Path, fallback_root: Path | None, found: dict, accepted: dict, on: dict, rules: dict) -> dict:
    """File name -> the wording for each changed or deleted file whose accepted version was on (``on``) and that gives
    this scope no rule now (``rules``: what ``load_rules`` scheduled, unconfirmed switch-offs included). The check is
    said to be interrupted, unless the same rule runs from another file (renamed) or only ``enabled`` differs: then the
    file never applied to this scope."""
    if not any(found.get(n) != accepted.get(n) for n in on):
        return {}
    described = {name: _described(root, fallback_root, name) for name in found}
    running = {name: rest for name, (data, rest) in described.items() if data and isinstance(data.get("id"), str) and data["id"] in rules}
    said = {}
    for name, was in on.items():
        if name in running or found.get(name, "") == accepted.get(name, ""):
            continue
        same = was in running.values() or name in found and was == described[name][1]
        said[name] = ("rule.changed" if name in found else "rule.removed") if same else \
            "rule.stopped" if name in found else "rule.removed_stopped"
    return said


def reads(name: str, sha: str, kind: str = "rule_file") -> dict:
    """The read set a confirmation is bound to: the version of the file that was found ("" when it is gone)."""
    return {kind: name, "sha": sha}


def register(ledger: Ledger, found: dict, accepted: dict, states: dict, registry: dict,
             config: dict, point_id: str, say=None, kept=None, stopped=None) -> list:
    """Open one confirmation per file that is not the accepted version, and close it when the file is put back.
    ``stopped`` (``not_running``) words a file whose rule does not run, before ``kept`` says that it does.
    With ``say`` the names are opened access instead (``access.settle``), and it words each one.
    Returns the transitions; caller holds the lock."""
    transitions, lang = [], config.get("language", "zh-CN")
    off = {name: "rule.off" if alone else "rule.off_and_more" for name, alone in (kept or {}).values()} | (stopped or {})
    kind, rule_id = ("access", ACCESS_CONFIRMATION) if say else ("rule", RULE_CONFIRMATION)
    for name in sorted(set(found) | set(accepted)):
        sha, subject = found.get(name, ""), f"{kind}:{name}"
        issue_id = digest([subject, PURPOSE_VERSION])
        state, read_set = states.get(issue_id), reads(name, sha, "access" if say else "rule_file")
        if sha == accepted.get(name, ""):
            if state and state["status"] in OPEN_STATUSES:
                bound = requirement_binding(issue_id, state, registry[issue_id])
                check = ledger.check("met", requirement_id=rule_id, bound=bound, checked_state_ids=[subject],
                                     basis=f"the {kind} is again the accepted version", point_id=point_id)
                ledger.transition(bound, "resolved", "check_met", point_id=point_id, summary=state.get("summary", ""),
                                  check_ids=[check["id"]])
                transitions.append(("resolved", registry[issue_id]))
            continue
        if state and state["status"] != "resolved" and state["read_digest"] == digest(read_set):
            # Upgrade old open warnings once, without reopening a declined or deferred question.
            if not (state["status"] == "open" and (stopped or {}).get(name) in {"rule.stopped", "rule.removed_stopped"}
                    and all(t(language, stopped[name], file=name) != state.get("summary") for language in ("en", "zh-CN"))):
                continue
        action = "opened" if state is None else "refreshed" if state["status"] in OPEN_STATUSES else "reopened"
        requirement = {"rule_id": rule_id, "rule_version": "", "purpose_version": PURPOSE_VERSION,
                       "binding": subject, "commitment_id": "", "kind": "maintenance", "executor": "human", "resolver": "human"}
        bound = binding(issue_id, (state or {}).get("generation", 0) + 1, purpose_version=PURPOSE_VERSION,
                        source_version_vector=digest(read_set))
        summary = say(name) if say else t(lang, off.get(name) or ("rule.removed" if not sha else "rule.changed" if name in accepted else "rule.added"), file=name)
        ledger.transition(bound, "open", action, point_id=point_id, summary=summary, read_set=read_set,
                          requirement=None if issue_id in registry else requirement, cause="src", miss_status="not_applicable")
        transitions.append((action, requirement))
    return transitions


def register_access(ledger: Ledger, snapshot, states: dict, registry: dict, config: dict, point_id: str) -> list:
    """One confirmation per thing that was opened, closed again when it is tightened back. Caller holds the lock."""
    lang, held = config.get("language", "zh-CN"), snapshot.held
    found = {binding_key.partition(":")[2]: sha for binding_key, sha in subjects(held).items()}
    back = {row["binding"].partition(":")[2]: "" for row in registry.values() if str(row.get("binding", "")).startswith("access:")}

    def say(name: str) -> str:
        row, sep = held[name], ", " if lang == "en" else "、"
        if name not in snapshot.access["cards"]:
            words = [each if isinstance(each, str) else sep.join(each) or t(lang, "none") for each in (row["was"], row["now"])]
        else:
            words = [label + (f" → {sep.join(to) or t(lang, 'none')}" if to is not None else "") for label, to in (row["was"], row["now"])]
        return t(lang, "access.opened", name=t(lang, f"access.{name}") if name not in snapshot.access["cards"] else name, before=words[0], after=words[1])
    return register(ledger, found, {name: "" for name in back if name not in found}, states, registry, config, point_id, say)


def current_read(kind: str, subject: str, ledger: Ledger, root: Path, fallback: Path, snapshot) -> tuple:
    """(what a confirmation of this rule file or opened access would be bound to now, how to accept it). Read under the
    lock, so that what is accepted is what the researcher was shown."""
    if kind == "rule":
        sha = rule_files(root, fallback).get(subject, "")
        return reads(subject, sha), lambda: ledger.accept_rule_file(subject, sha)
    found = snapshot()
    held = found.held.get(subject)
    sha = subjects({subject: held})[f"access:{subject}"] if held else ""
    return reads(subject, sha, "access"), lambda: ledger.accept_access(accept(found.remembered, found.access, subject, held))
