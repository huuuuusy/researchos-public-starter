"""Rule table R: v2 task-extension descriptors and their script evaluators.

Every rule belongs to one family (plan v4 §5.1). This minimal kernel executes the
script rules; model-executed rules (edge recheck by a model, summary refresh,
evidence fill, new-use discovery, new material intake) arrive with dispatch.
A rule only emits *findings*; the boundary turns findings into requirements.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .descriptor_schema import violations
from .judgments import _basis_rows, iso_date, relayed_only
from .ledger import digest
from .messages import t

SCHEMA_ID = "researchos-task-extension-v2"
CONTRACT_ID = "researchos-task-extension-v2.schema.json"
CONTRACT_RELATIVE = "09_templates/data_contracts/researchos-task-extension-v2.schema.json"
RULES_RELATIVE = "config/extensions/rules"
PURPOSE_VERSION = "keep-judgments-grounded-v1"
# Report D5 cause `time`: a rule declares a time trigger through its schema-enumerated `family`.
TIME_FAMILY = "time_elapsed"


def time_triggered(rule: dict) -> bool:
    return rule.get("family") == TIME_FAMILY

# Consequence by dependency distance to an active commitment (plan v4 §5, filter layer).
TOUCHES_JUDGMENT, TOUCHES_NEXT_STEP, TOUCHES_BASIS, UNRELATED = 1.0, 0.7, 0.3, 0.0
# A card in one of these states is over: a review date it still carries reminds nobody.
FINISHED = frozenset({"archived", "closed", "completed", "reference", "superseded", "withdrawn"})


@dataclass
class Finding:
    rule_id: str
    rule_version: str
    binding_key: str
    summary: str
    read_set: dict
    commitment_id: str = ""
    consequence: float = UNRELATED
    only_you: bool = True
    due_days: int | None = None
    judgment_id: str = ""
    details: list = field(default_factory=list)
    options: list = field(default_factory=list)
    earlier_read_set: dict = field(default_factory=dict)  # the same reads under the card rule before 2026-12-23

    @property
    def issue_id(self) -> str:
        return digest([self.rule_id, self.binding_key, PURPOSE_VERSION])

    @property
    def read_digest(self) -> str:
        return digest(self.read_set)

    def same_reads(self, read_digest: str) -> bool:
        """Whether a recorded read digest is of what is read now. One recorded under the earlier card rule counts,
        so the change of rule alone reopens nothing the researcher deferred or cancelled."""
        return read_digest in {self.read_digest, digest(self.earlier_read_set)}


def _locate(root: Path, fallback_root: Path | None, relative: str) -> Path:
    """A graph root without its own copy borrows the installation's (e.g. a demo graph)."""
    path = root / relative
    if not path.exists() and fallback_root is not None:
        return fallback_root / relative
    return path


def load_contract(root: Path, fallback_root: Path | None = None) -> tuple:
    """Return (contract, problems). Fail closed: without the contract no descriptor is admitted."""
    path = _locate(root, fallback_root, CONTRACT_RELATIVE)
    try:
        contract = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        return {}, [f"{CONTRACT_RELATIVE}: unreadable ({error})"]
    if contract.get("$id") != CONTRACT_ID:
        return {}, [f"{CONTRACT_RELATIVE}: $id must be {CONTRACT_ID}"]
    return contract, []


def load_registry(root: Path, fallback_root: Path | None = None) -> tuple:
    """Return (descriptors_by_id, problems) for every declared descriptor, scope-independent.

    This is the one admission port for v2 task extensions: the kernel reads it to schedule,
    ``scripts/validate_task_extensions.py`` reads it to gate. Neither validates on its own."""
    contract, problems = load_contract(root, fallback_root)
    if not contract:
        return {}, problems
    descriptors, sources = {}, {}
    directory = _locate(root, fallback_root, RULES_RELATIVE)
    for path in sorted(directory.glob("*.json")) if directory.exists() else []:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            problems.append(f"{path.name}: unreadable ({error})")
            continue
        found = violations(data, contract) or check_problems(data)
        if found:
            problems.extend(f"{path.name}: {row}" for row in found)
            continue
        if data["id"] in descriptors:
            problems.append(f"{path.name}: duplicate rule id {data['id']} (already in {sources[data['id']]})")
            continue
        descriptors[data["id"]], sources[data["id"]] = data, path.name
    return descriptors, problems


WRITE_CLASS_RELATIVE = "09_templates/data_contracts/researchos-write-class-v1.json"


DELEGABLE_AUTO_START = ("public", "internal")


def write_class(root: Path, fallback_root: Path | None = None) -> dict | None:
    try:
        return json.loads(_locate(root, fallback_root, WRITE_CLASS_RELATIVE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def delegation_problems(rule: dict, classes: dict | None) -> list:
    """Why a rule may not be resolved by a script (HJ-7). Deleg(a) := Registered(a) ∧ scope(a) ⊆ Sc_ε
    ∧ Reversible(a) ∧ Auth(α_ε, a). Stated as an allowlist, so an unrecognised target is refused:
      - Registered: it is a descriptor in the registry (the caller only passes those) run by a script,
        not a model whose output a script would wave through;
      - scope(a) ⊆ Sc_ε: its scope is its own;
      - Reversible: it returns a writeback, bounded to a non-empty list of `commitment:<field>` targets
        that the write-class contract names as fact class;
      - Auth: it declares how far it may start on its own (`pre.auto_start_max`) within public/internal.
    Everything else — any judgment-class field, path, relation, rule or an unbounded write — is open
    judgment and goes to Review. The descriptor schema has no field saying a check's basis is the
    researcher's judgment, so that case cannot be declared yet; no current check has that basis."""
    if rule.get("resolver") != "script":
        return []
    if not classes or "fact" not in classes:
        return ["the write-class contract is unreadable"]
    found = []
    if rule.get("executor") != "script":
        found.append(f"its executor is {rule.get('executor')}, not a script")
    if rule.get("scope_selector", "own_scope") != "own_scope":
        found.append("its scope is not its own")
    expect = rule.get("expect") or {}
    if expect.get("result") != "writeback":
        found.append("its result is not a reversible writeback")
    targets = expect.get("write_scope") or []
    if not targets:
        found.append("it declares no bounded write scope")
    facts = set(classes["fact"].get("commitment_fields", []))
    for target in targets:
        kind, _, name = str(target).partition(":")
        if kind != "commitment" or name not in facts:
            found.append(f"it writes {target}, which is not a fact-class commitment field")
    if (rule.get("pre") or {}).get("auto_start_max") not in DELEGABLE_AUTO_START:
        found.append("it declares no authorised auto-start bound (pre.auto_start_max)")
    return found


def load_rules(root: Path, runtime_scope: str, fallback_root: Path | None = None, kept=()) -> tuple:
    """Return (rules_by_id, problems): the descriptors this scope may schedule. A rule that asks to
    be resolved by a script but is not delegable is still scheduled, resolved by a human (HJ-7).
    ``kept``: rule ids switched off in their file without a confirmation, still scheduled (``rule_files.standing``)."""
    descriptors, problems = load_registry(root, fallback_root)
    # A personal vault runs the public edition's rules; a descriptor may also name personal_vault alone.
    scopes = {runtime_scope, "public_starter"} if runtime_scope == "personal_vault" else {runtime_scope}
    rules = {rule_id: dict(data, enabled=True) if rule_id in kept else data for rule_id, data in descriptors.items()
             if scopes.intersection(data["available_in"]) and (rule_id in kept or data.get("enabled", True))}
    classes = write_class(root, fallback_root)
    for rule_id, data in sorted(rules.items()):
        reasons = delegation_problems(data, classes)
        if reasons:
            rules[rule_id] = dict(data, resolver="human")
            problems.append(f"{rule_id}: not delegable ({'; '.join(reasons)}); resolved by a human")
    return rules, problems


def _active(config: dict, commitment) -> bool:
    return commitment is not None and commitment.state in set(config.get("active_states", []))


def _options(*rows) -> list:
    return [{"label": label, "action": action} for label, action in rows]


def _defer(lang: str) -> str:
    return f"ros decide {t(lang, 'ph.requirement')} defer --until {t(lang, 'ph.date')}"


def _lang(config: dict) -> str:
    return config.get("language", "zh-CN")


# Each script rule is a pair: its declared check, evaluated positively on one subject (Soul §3), and
# an evaluator that walks the rule's domain and turns every subject the check does not pass into a
# finding. The predicate lives in the check alone, so "why it is raised" and "when it closes" cannot
# drift apart; the evaluator only adds what a finding shows (summary, details, options, read set).
# A requirement whose finding disappears for any other reason — its subject became inactive, a field
# stopped parsing, a filter now skips it — does not thereby pass its check.
MET, UNMET, UNKNOWN = "met", "unmet", "unknown"


def _commitment(snapshot, key: str):
    kind, _, rest = key.partition(":")
    return snapshot.commitments.get(rest) if kind == "commitment" else None


def _edge_parts(snapshot, rest: str) -> tuple:
    """Split an ``edge:`` key on the node ref it starts with, so a `|` inside a path survives."""
    for ref in sorted(snapshot.nodes, key=len, reverse=True):
        if rest.startswith(ref + "|"):
            relation_type, _, target = rest[len(ref) + 1:].partition("|")
            return ref, relation_type, target
    ref, relation_type, target = (rest.split("|", 2) + ["", ""])[:3]
    return ref, relation_type, target


def judgment_status(snapshot, judgment, ledger_state=None) -> str:
    """"historical" (kept as history, not re-checked), "stale" (a basis changed or was never pinned, so it
    awaits a recheck — the same test ``basis_groups`` uses to open one), "unresolved" (a basis no longer
    resolves, e.g. its card was deleted: a question for the researcher, R11 Q1-04), "no_basis" (it names none, so
    nothing can say when it stops holding; it may still be saved) or "". Given the ledger's
    states, "premise" when a judgment it rests on is not established now, so it does not hold yet either."""
    if judgment.historical:
        return "historical"
    if not judgment.basis:
        return "no_basis"
    states = {state for *_, state in _basis_rows(snapshot, judgment)}
    if states & {"changed", "unpinned"}:
        return "stale"
    if "unresolved" in states:
        return "unresolved"
    return "premise" if ledger_state and any(open_premises(snapshot, {}, {}, judgment, ledger_state, None)) else ""


def _earlier(snapshot, read_set: dict) -> dict:
    return {ref: snapshot.earlier_version(ref) or version for ref, version in read_set.items()}


def basis_groups(snapshot) -> dict:
    """source ref -> [(judgment, every changed source of that judgment)] for each judgment whose basis
    changed or was never pinned, largest group first; a judgment with two changed sources is in both.
    One question per source instead of one per judgment, since these items tend to dominate the open list."""
    groups: dict = {}
    for judgment in sorted((j for j in snapshot.judgments.values() if not j.historical), key=lambda j: j.id):
        stale = tuple(dict.fromkeys(ref for _, ref, _, state in _basis_rows(snapshot, judgment)
                                    if state in {"changed", "unpinned"}))
        for ref in stale:
            groups.setdefault(ref, []).append((judgment, stale))
    return dict(sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])))


def _edge_sides(snapshot, node, relation: dict, target: tuple) -> dict:
    """side -> whether it still matches the version it was confirmed at, for each side the edge declares."""
    confirmed = relation.get("confirmed_versions") or {}
    now = {"source": (node.ref, node.basis_version), "target": target}
    return {side: snapshot.current(*now[side], str(confirmed[side])) for side in ("source", "target") if confirmed.get(side)}


def open_premises(snapshot, config, rule, judgment, ledger_state, today):
    """(why, code) for each premise of a judgment, written or still a candidate, that is not established now."""
    for premise_id in [ref[9:] for _, ref, _, _ in _basis_rows(snapshot, judgment) if ref.startswith("judgment:")]:
        premise = snapshot.judgments[premise_id]
        accepted = ledger_state.get("admitted_judgments", {}).get(premise_id, set()) \
            | ledger_state.get("confirmed_judgments", {}).get(premise_id, set())
        if premise.historical or premise.block_hash not in accepted:
            yield f"premise {premise_id} was not accepted by the researcher", f"premise_open:{premise_id}"
        elif not premise.basis:  # accepting it does not say what it rests on, so nothing can be checked
            yield f"premise {premise_id} states no basis", f"premise_unfounded:{premise_id}"
        elif _check_basis(snapshot, config, rule, f"judgment:{premise_id}", ledger_state, today)[0] != MET:
            yield f"premise {premise_id} is waiting to be re-checked", f"premise_pending:{premise_id}"


def _check_basis(snapshot, config, rule, key, ledger_state, today):
    kind, _, rest = key.partition(":")
    if kind == "judgment":
        judgment = snapshot.judgments.get(rest)
        if not judgment:
            # Gone, so nothing is left to re-check (R9 B2) — unless a live judgment still rests on every basis this
            # one was raised on: a renamed judgment keeps its basis, so that stays a question for the researcher.
            raised = set(ledger_state.get("issues", {}).get(digest([rule["id"], key, PURPOSE_VERSION]), {}).get("scope", [])) - {key}
            if raised and not any(raised <= {ref for _, ref, _, state in _basis_rows(snapshot, other) if state != "unresolved"}
                                  for other in snapshot.judgments.values() if not other.historical):
                return MET, "the judgment is gone and no live judgment rests on the basis it was raised on", ""
            return UNKNOWN, "subject_absent", "subject_absent"
        if judgment.historical:
            return MET, "judgment kept as history: its basis is not re-checked", ""
        if not judgment.basis:
            return UNKNOWN, "judgment has no basis to be current", "no_basis"
        for basis, ref, _, state in _basis_rows(snapshot, judgment):
            if state == "unresolved":
                return UNKNOWN, f"basis {basis.ref} does not resolve", "basis_unresolved"
            if state != "current":
                return UNMET, f"basis {ref} is not pinned to its current version", ""
        # A judgment named as a basis is a premise: the later step holds only while the earlier one is
        # established (accepted by the researcher, its own basis current); unknown is not met. A pin
        # covers the whole block, basis line included, so judgments naming each other are never all current.
        for why, code in open_premises(snapshot, config, rule, judgment, ledger_state, today):
            return UNKNOWN, why, code
        return MET, "every basis is pinned to its current version", ""
    if kind == "edge":
        ref, relation_type, target = _edge_parts(snapshot, rest)
        node = snapshot.nodes.get(ref)
        for relation in node.relations if node else []:
            if (str(relation.get("status", "")).lower() == "confirmed" and relation.get("type", "") == relation_type
                    and snapshot.resolve(str(relation.get("target", "")))[0] == target):
                sides = _edge_sides(snapshot, node, relation, snapshot.resolve(target))
                if len(sides) < 2:
                    return UNKNOWN, "confirmed edge carries no confirmed versions", "no_confirmed_versions"
                if all(sides.values()):
                    return MET, "both sides match their confirmed versions", ""
                return UNMET, "a side changed after the edge was confirmed", ""
        return UNKNOWN, "subject_absent", "subject_absent"
    return UNKNOWN, "subject_absent", "subject_absent"


def basis_recheck(snapshot, config, rule, ledger_state, today: date) -> list:
    findings, lang = [], _lang(config)
    checks = {j.id: _check_basis(snapshot, config, rule, f"judgment:{j.id}", ledger_state, today)
              for j in snapshot.judgments.values() if not j.historical and j.basis}
    # A later step whose premise is itself waiting is listed on the premise's item, not as a second one.
    waiting: dict = {}
    for jid, (_, _, code) in checks.items():
        root, seen = jid, set()
        while checks.get(root, ("", "", ""))[2].startswith("premise_pending:") and root not in seen:
            seen.add(root)
            root = checks[root][2].partition(":")[2]  # a chain waits on the first step that is itself raised
        if root != jid:
            waiting.setdefault(root, []).append(jid)
    for judgment in snapshot.judgments.values():
        # A judgment without a basis has nothing to re-check: its check stays unknown, but it is not raised here.
        if judgment.id not in checks or checks[judgment.id][0] == MET or checks[judgment.id][2].startswith("premise_pending:"):
            continue
        commitment_id = snapshot.commitment_for_judgment(judgment)
        commitment = snapshot.commitments.get(commitment_id)
        rows = _basis_rows(snapshot, judgment)
        read_set = {f"judgment:{judgment.id}": judgment.block_hash}
        read_set.update({ref: version for _, ref, version, state in rows if state != "unresolved"})
        details = [t(lang, "basis.changed" if state == "changed" else "basis.unpinned",
                     title=snapshot.title_of(ref.partition("#")[0]), ref=ref) for _, ref, _, state in rows if state in {"changed", "unpinned"}]
        details += [t(lang, "basis.unresolved", ref=basis.ref) for basis, _, _, state in rows if state == "unresolved"]
        kind, _, premise_id = checks[judgment.id][2].partition(":")
        details += [t(lang, f"basis.{kind}", id=premise_id)] if kind.startswith("premise_") else []
        details += [t(lang, "basis.relayed", id=judgment.id)] * relayed_only(judgment, ledger_state)
        details += [t(lang, "basis.premise_waiting", id=jid) for jid in sorted(waiting.get(judgment.id, []))]
        findings.append(Finding(
            rule_id=rule["id"], rule_version=rule["version"], binding_key=f"judgment:{judgment.id}",
            summary=t(lang, "basis.summary", title=judgment.conclusion or judgment.id),
            read_set=read_set, earlier_read_set=_earlier(snapshot, read_set), commitment_id=commitment_id,
            consequence=TOUCHES_JUDGMENT if _active(config, commitment) else TOUCHES_BASIS,
            judgment_id=judgment.id, details=details,
            options=_options(
                (t(lang, "basis.opt.reconfirm"), f"ros admit --reconfirm {judgment.id}"),
                (t(lang, "basis.opt.revise"),
                 f"ros propose judgment --file {t(lang, 'ph.draft')} --target {t(lang, 'ph.target')}"),
                (t(lang, "opt.defer"), _defer(lang)),
            ),
        ))
    for node in snapshot.nodes.values():
        for relation in node.relations:
            if str(relation.get("status", "")).lower() != "confirmed":
                continue
            target_ref, target_version = snapshot.resolve(str(relation.get("target", "")))
            if not target_ref:
                continue
            # Raised when a side it declares has moved. Closing needs both sides declared and matching,
            # so an edge confirmed without versions is never raised and never closes on its own.
            stale = [t(lang, "edge.side.source", title=node.title) if side == "source"
                     else t(lang, "edge.side.target", title=snapshot.title_of(target_ref))
                     for side, current in _edge_sides(snapshot, node, relation, (target_ref, target_version)).items() if not current]
            if not stale:
                continue
            tracking = [c for c in snapshot.commitments.values()
                        if _active(config, c) and c.get("source_path") in {node.path, target_ref}]
            findings.append(Finding(
                rule_id=rule["id"], rule_version=rule["version"],
                binding_key=f"edge:{node.ref}|{relation.get('type', '')}|{target_ref}",
                summary=t(lang, "edge.summary", source=node.title, type=relation.get("type", ""),
                          target=snapshot.title_of(target_ref)),
                read_set={node.ref: node.basis_version, target_ref: target_version},
                earlier_read_set=_earlier(snapshot, {node.ref: node.basis_version, target_ref: target_version}),
                commitment_id=tracking[0].id if tracking else "",
                consequence=TOUCHES_BASIS if tracking else UNRELATED,
                details=[t(lang, "edge.changed", side=row) for row in stale],
                options=_options((t(lang, "edge.opt.reconfirm"), t(lang, "edge.opt.reconfirm.action")),
                                 (t(lang, "opt.defer"), _defer(lang))),
            ))
    return findings


def verified_age(commitment, today: date) -> tuple | None:
    """(last verified, age in days, limit) of a commitment; None when either field cannot be read."""
    try:
        verified = date.fromisoformat(commitment.get("last_verified"))
        limit = max(1, int(commitment.get("stale_after_days", "14") or 14))
    except ValueError:
        return None
    return verified, (today - verified).days, limit


def awaiting_result(commitment, today: date) -> bool:
    """A waiting item with a full YYYY-MM-DD target_date (a public result day) does not go stale before that
    day; from that day on the usual stale_after_days rule applies (v1.8)."""
    target = iso_date(commitment.get("target_date"))
    return commitment.state == "waiting" and target is not None and today < target


def _check_status(snapshot, config, rule, key, ledger_state, today):
    commitment = _commitment(snapshot, key)
    if not commitment:
        return UNKNOWN, "subject_absent", "subject_absent"
    parsed = verified_age(commitment, today)
    if parsed is None:
        return UNKNOWN, "last_verified or stale_after_days cannot be read", "unreadable_field"
    _, age, limit = parsed
    if age < 0:  # a date after today is a typo or a guess, not a check (R11 Q2-04)
        return UNMET, f"last_verified is {-age} day(s) in the future", ""
    if awaiting_result(commitment, today):
        return MET, f"waiting for its target_date {commitment.get('target_date')}", ""
    return (MET, f"verified {age} day(s) ago, within {limit}", "") if age <= limit else \
        (UNMET, f"verified {age} day(s) ago, beyond {limit}", "")


def status_verify(snapshot, config, rule, ledger_state, today: date) -> list:
    # Raised only for active commitments; the check itself does not look at activity (as declared).
    findings, lang = [], _lang(config)
    for commitment in snapshot.commitments.values():
        if not _active(config, commitment) or _check_status(snapshot, config, rule, f"commitment:{commitment.id}",
                                                            ledger_state, today)[0] != UNMET:
            continue
        verified, age, limit = verified_age(commitment, today)
        changed = snapshot.changed_after(commitment.get("source_path"), verified) if age >= 0 else ""
        detail = (t(lang, "status.future", date=verified.isoformat()) if age < 0 else
                  t(lang, "status.source_changed", source=commitment.get("source_path"), date=changed) if changed
                  else t(lang, "status.no_change"))
        findings.append(Finding(
            rule_id=rule["id"], rule_version=rule["version"], binding_key=f"commitment:{commitment.id}",
            summary=t(lang, "status.summary_future" if age < 0 else "status.summary", title=commitment.title, age=age, limit=limit),
            read_set={"last_verified": commitment.get("last_verified"), "stale_after_days": str(limit), "source_changed": changed},
            commitment_id=commitment.id, consequence=TOUCHES_NEXT_STEP, only_you=False, details=[detail],
            options=_options((t(lang, "status.opt.verified"), t(lang, "status.opt.verified.action")),
                             (t(lang, "opt.defer.short"), _defer(lang))),
        ))
    return findings


def _due_in(config, rule, commitment, today: date) -> tuple:
    """(due date, days until it, warning window); the date is None when none can be read."""
    due = commitment.due_date()
    window = int(rule.get("trigger", {}).get("days", config.get("deadline_warning_days", 7)))
    return due, (due - today).days if due else None, window


def _check_deadline(snapshot, config, rule, key, ledger_state, today):
    commitment = _commitment(snapshot, key)
    if not commitment:
        return UNKNOWN, "subject_absent", "subject_absent"
    if not _active(config, commitment):
        return MET, f"commitment inactive ({commitment.state})", ""  # declared: ..._or_commitment_inactive
    due, days, window = _due_in(config, rule, commitment, today)
    if not due:
        return UNKNOWN, "no readable due date", "no_due_date"
    return (MET, f"due in {days} day(s), outside the {window}-day window", "") if days > window else \
        (UNMET, f"due in {days} day(s), inside the {window}-day window", "")


def deadline_warning(snapshot, config, rule, ledger_state, today: date) -> list:
    findings, lang = [], _lang(config)
    for commitment in snapshot.commitments.values():
        if _check_deadline(snapshot, config, rule, f"commitment:{commitment.id}", ledger_state, today)[0] != UNMET:
            continue
        due, days, _ = _due_in(config, rule, commitment, today)
        summary = (t(lang, "deadline.due_today", title=commitment.title, date=due.isoformat()) if days == 0
                   else t(lang, "deadline.due_in", title=commitment.title, days=days, date=due.isoformat()) if days > 0
                   else t(lang, "deadline.overdue", title=commitment.title, days=-days, date=due.isoformat()))
        findings.append(Finding(
            rule_id=rule["id"], rule_version=rule["version"], binding_key=f"commitment:{commitment.id}",  # the date lives in the read set: a new date advances the generation
            summary=summary,
            read_set={"due": due.isoformat(), "state": commitment.state},
            commitment_id=commitment.id, consequence=TOUCHES_NEXT_STEP, due_days=days,
            details=[t(lang, "deadline.next", next=commitment.get("next_step") or t(lang, "not_written"))],
            options=_options(  # "on track" only while the date is still ahead: a deferral must end after today
                *[(t(lang, "deadline.opt.keep"), f"ros decide {t(lang, 'ph.requirement')} defer --until {t(lang, 'ph.due')}")][:days > 0],
                (t(lang, "deadline.opt.adjust"), t(lang, "deadline.opt.adjust.action")),
                (t(lang, "deadline.opt.status_quo"), f"ros decide {t(lang, 'ph.requirement')} cancel --reason {t(lang, 'ph.reason')}")),
        ))
    return findings


def _check_revisit(snapshot, config, rule, key, ledger_state, today):
    kind, _, rest = key.partition(":")
    judgment = snapshot.judgments.get(rest) if kind == "judgment" else None
    if not judgment:
        return UNKNOWN, "subject_absent", "subject_absent"
    condition, record = judgment.revisit
    if judgment.historical:
        return MET, "judgment kept as history: no revisit condition is watched", ""
    if not judgment.fields.get("revisit"):
        # Soul §3: a trigger that disappears is not a check. The deleted field leaves the item to her (a question).
        return UNKNOWN, "revisit_withdrawn", "revisit_withdrawn"
    ref, version = snapshot.resolve(record.ref) if record else ("", "")
    if not record or not record.version:
        return UNKNOWN, "the revisit field names no record that resolves and is pinned", "no_record"
    if not ref:
        # Unknown is not a change: a pinned record that is gone, renamed or no longer unique is reported as lost.
        return UNKNOWN, f"the watched record {record.ref} does not resolve", "record_lost"
    if snapshot.current(ref, version, record.version):
        return MET, "the watched record is unchanged", ""
    return UNMET, f"the watched record {ref} changed", ""


def revisit_when(snapshot, config, rule, ledger_state, today: date) -> list:
    """Probe C (12-13): propose another look at a set-aside option when the record its 重看 field watches
    changes, or say that the pinned record can no longer be found. A cause of its own, kept apart from basis_recheck;
    one item per judgment however often it changes."""
    findings, lang = [], _lang(config)
    for judgment in snapshot.judgments.values():
        result, _, code = _check_revisit(snapshot, config, rule, f"judgment:{judgment.id}", ledger_state, today)
        lost = "lost." if code == "record_lost" else ""
        if result != UNMET and not lost:
            continue
        condition, record = judgment.revisit
        ref, version = snapshot.resolve(record.ref) if not lost else (record.ref, "")
        reads = {f"judgment:{judgment.id}": judgment.block_hash, ref.partition("#")[0] if lost else ref: version}
        commitment_id = snapshot.commitment_for_judgment(judgment)
        findings.append(Finding(
            rule_id=rule["id"], rule_version=rule["version"], binding_key=f"judgment:{judgment.id}",
            summary=t(lang, f"revisit.{lost}summary", title=judgment.conclusion or judgment.id),
            read_set=reads, commitment_id=commitment_id, earlier_read_set=reads if lost else _earlier(snapshot, reads),
            consequence=TOUCHES_BASIS, judgment_id=judgment.id,
            details=[t(lang, f"revisit.{lost}condition", condition=condition, title=snapshot.title_of(ref.partition("#")[0]), ref=ref),
                     *([t(lang, "revisit.rejected", rejected=judgment.fields["rejected"])] if judgment.fields.get("rejected") else [])],
            options=_options(
                (t(lang, "revisit.opt.revise"), f"ros propose judgment --file {t(lang, 'ph.draft')} --target {t(lang, 'ph.target')}"),
                (t(lang, "revisit.opt.fix"), t(lang, "revisit.opt.fix.action", path=judgment.path, id=judgment.id)) if lost else
                (t(lang, "revisit.opt.keep"), f"ros admit --reconfirm {judgment.id}"),
                (t(lang, "revisit.opt.drop"), t(lang, "revisit.opt.drop.action", path=judgment.path, id=judgment.id)),
            ),
        ))
    return findings


def _check_written_date(snapshot, config, rule, key, ledger_state, today):
    kind, _, rest = key.partition(":")
    if kind == "judgment":
        judgment = snapshot.judgments.get(rest)
        if not judgment:
            return UNKNOWN, "subject_absent", "subject_absent"
        if judgment.historical:
            return MET, "judgment kept as history: no revisit condition is watched", ""
        if not judgment.fields.get("revisit"):
            return UNKNOWN, "revisit_withdrawn", "revisit_withdrawn"
        written = judgment.revisit_date
    else:
        node = snapshot.nodes.get(key)
        if not node or node.status in FINISHED:  # a card moved elsewhere raises its own item at its new path
            return MET, "the card is finished or no longer among the cards that are read", ""
        written = iso_date(node.review_date)
    if not written:
        return UNKNOWN, "no readable written date", "no_date"
    return (MET, f"the written date {written} is ahead", "") if written > today else \
        (UNMET, f"the written date {written} has come", "")


def written_date(snapshot, config, rule, ledger_state, today: date) -> list:
    """Remind once when a date somebody wrote has come: the date a judgment's 重看 field ends with, or a card's
    ``review_date``. How long a card has gone without an edit is no reason to remind."""
    findings, lang = [], _lang(config)
    for key in sorted(domain(snapshot, rule)):
        if _check_written_date(snapshot, config, rule, key, ledger_state, today)[0] != UNMET:
            continue
        node, judgment = snapshot.nodes.get(key), None if key in snapshot.nodes else snapshot.judgments[key[9:]]
        defer = (t(lang, "written.opt.later"), _defer(lang))
        drop = (t(lang, "deadline.opt.status_quo"), f"ros decide {t(lang, 'ph.requirement')} cancel --reason {t(lang, 'ph.reason')}")
        findings.append(Finding(
            rule_id=rule["id"], rule_version=rule["version"], binding_key=key,
            summary=t(lang, "written.card", path=key, date=node.review_date) if node else
            t(lang, "written.judgment", title=judgment.conclusion or judgment.id, date=judgment.revisit_date),
            read_set={"written": node.review_date if node else judgment.fields["revisit"]},  # a decision holds until this changes
            commitment_id=snapshot.commitment_for_card(key) if node else snapshot.commitment_for_judgment(judgment),
            consequence=TOUCHES_BASIS, judgment_id="" if node else judgment.id,
            details=[] if node else [t(lang, "written.condition", condition=judgment.revisit[0]),
                                     *([t(lang, "revisit.rejected", rejected=judgment.fields["rejected"])] if judgment.fields.get("rejected") else [])],
            options=_options((t(lang, "written.opt.card"), t(lang, "written.opt.card.action", path=key)), drop) if node else
            _options((t(lang, "revisit.opt.revise"), f"ros propose judgment --file {t(lang, 'ph.draft')} --target {t(lang, 'ph.target')}"), defer, drop),
        ))
    return findings


def _check_confirmed(snapshot, config, rule, key, ledger_state, today):
    kind, _, rest = key.partition(":")
    judgment = snapshot.judgments.get(rest) if kind == "judgment" else None
    if not judgment:
        return UNKNOWN, "subject_absent", "subject_absent"
    if judgment.block_hash in ledger_state.get("admitted_judgments", {}).get(judgment.id, set()):
        return MET, "this block version was admitted", ""
    if judgment.block_hash in ledger_state.get("confirmed_judgments", {}).get(judgment.id, set()):
        return MET, "this block version was confirmed after the fact (break-glass; not an admission)", ""
    if judgment.block_hash in ledger_state.get("history_judgments", {}).get(judgment.id, set()):
        return MET, "the researcher kept this block as history, which confirms nothing it says", ""
    return UNMET, "this block version was never admitted or confirmed", ""


def confirm_judgment_change(snapshot, config, rule, ledger_state, today: date) -> list:
    admitted = ledger_state.get("admitted_judgments", {})
    findings, lang = [], _lang(config)
    for judgment in snapshot.judgments.values():
        if _check_confirmed(snapshot, config, rule, f"judgment:{judgment.id}", ledger_state, today)[0] != UNMET:
            continue
        commitment_id = snapshot.commitment_for_judgment(judgment)
        commitment = snapshot.commitments.get(commitment_id)
        is_new = judgment.id not in admitted
        findings.append(Finding(
            rule_id=rule["id"], rule_version=rule["version"], binding_key=f"judgment:{judgment.id}",
            summary=t(lang, "confirm.new" if is_new else "confirm.modified", title=judgment.conclusion or judgment.id),
            read_set={f"judgment:{judgment.id}": judgment.block_hash},
            commitment_id=commitment_id,
            consequence=TOUCHES_JUDGMENT if _active(config, commitment) else TOUCHES_BASIS,
            judgment_id=judgment.id, details=[t(lang, "confirm.where", path=judgment.path, line=judgment.line)],
            options=_options((t(lang, "confirm.opt.confirm"), f"ros admit --confirm {judgment.id}"),
                             (t(lang, "confirm.opt.edit"), t(lang, "confirm.opt.edit.action", path=judgment.path, id=judgment.id)),
                             (t(lang, "opt.defer.short"), _defer(lang))),
        ))
    return findings


def _check_question(snapshot, config, rule, key, ledger_state, today):
    commitment = _commitment(snapshot, key)
    if not commitment:
        return UNKNOWN, "subject_absent", "subject_absent"
    return (MET, "question written", "") if commitment.get("question") else (UNMET, "no question", "")


def missing_question(snapshot, config, rule, ledger_state, today: date) -> list:
    # Raised only for active commitments the researcher leads; the check asks only whether Q is written.
    findings, lang = [], _lang(config)
    for commitment in snapshot.commitments.values():
        if not _active(config, commitment) or commitment.get("responsibility") != "lead" or \
                _check_question(snapshot, config, rule, f"commitment:{commitment.id}", ledger_state, today)[0] != UNMET:
            continue
        findings.append(Finding(
            rule_id=rule["id"], rule_version=rule["version"], binding_key=f"commitment:{commitment.id}",
            summary=t(lang, "question.summary", title=commitment.title),
            read_set={"question": ""},
            commitment_id=commitment.id, consequence=TOUCHES_NEXT_STEP,
            details=[t(lang, "question.detail")],
            options=_options((t(lang, "question.opt.write"), t(lang, "question.opt.write.action")),
                             (t(lang, "opt.defer.short"), _defer(lang))),
        ))
    return findings


def domain(snapshot, rule: dict) -> set:
    """The keys this rule matches over, from its declared ``evaluates``. The kernel needs this
    to tell "checked and passed" from "never looked at": a key in the domain that no boundary
    evaluated is coverage unknown (canon 《图的三个轴》), never a pass."""
    keys = set()
    for collection in rule.get("evaluates", []):
        if collection == "judgments":
            keys |= {f"judgment:{jid}" for jid in snapshot.judgments}
        elif collection == "commitments":
            keys |= {f"commitment:{cid}" for cid in snapshot.commitments}
        elif collection == "nodes":
            keys |= set(snapshot.nodes)
    return keys


def subject_version(snapshot, key: str) -> str:
    """The version of a requirement's subject that a met check is evidence about ("" if gone)."""
    if key in snapshot.nodes:
        return snapshot.nodes[key].version
    kind, _, rest = key.partition(":")
    if kind == "judgment":
        judgment = snapshot.judgments.get(rest)
        return judgment.block_hash if judgment else ""
    if kind == "commitment":
        commitment = snapshot.commitments.get(rest)
        return commitment.version if commitment else ""
    if kind == "edge":
        ref, _, target = _edge_parts(snapshot, rest)
        node = snapshot.nodes.get(ref)
        return digest([node.version, snapshot.resolve(target)[1]]) if node else ""
    return rest if kind == "coverage" else ""


# Every script rule the kernel can run, by the condition its descriptor declares (``trigger.when``) ->
# (evaluator, its declared check, that check's name in a descriptor). The family stays what the descriptor
# says it is (it decides whether elapsed time is a cause), and the evaluator reads its parameters (a deadline's
# `days`) from the rule, so a second rule of an existing kind, such as a 14-day deadline warning, is one JSON file.
EVALUATORS = {
    "basis_version_changed": (basis_recheck, _check_basis, "basis_versions_current"),
    "revisit_record_changed": (revisit_when, _check_revisit, "revisit_record_unchanged"),
    "written_date_reached": (written_date, _check_written_date, "written_date_ahead_or_subject_finished"),
    "last_verified_older_than_stale_after_days": (status_verify, _check_status, "last_verified_within_stale_after_days"),
    "due_date_within_days": (deadline_warning, _check_deadline, "due_date_outside_window_or_commitment_inactive"),
    "judgment_block_without_admission_receipt": (confirm_judgment_change, _check_confirmed, "judgment_block_hash_admitted"),
    "active_lead_commitment_without_question": (missing_question, _check_question, "commitment_has_question"),
}


def evaluator_for(rule: dict) -> tuple | None:
    """(evaluator, check, check name) for a descriptor's declared condition, or None when this kernel cannot run it."""
    return EVALUATORS.get((rule.get("trigger") or {}).get("when", ""))


def check_problems(rule: dict) -> list:
    """Equation 5: an item closes when every declared check is met. The kernel runs one check per condition, so a
    descriptor that declares another is refused, or its items would close with that check never run."""
    evaluator = evaluator_for(rule)
    return [f"check must be [\"{evaluator[2]}\"], the one check the kernel runs for {rule['trigger']['when']}; it declares "
            + json.dumps(rule["check"], ensure_ascii=False)] if evaluator and rule["check"] != [evaluator[2]] else []


# Report D2: an unknown is undecidable by evidence only when its basis is researcher judgment, its
# per-check budget is spent, or what blocks it lies outside the scope. A vanished subject and a basis
# that resolves to nothing are the last case; an unreadable field or a missing basis is fixed at the
# source, so it stays open work instead of becoming a question. A revisit field deleted from its judgment is the
# researcher's to settle: whether the set-aside option still deserves a look is hers, not evidence's.
# Each check returns its unknown's code with its reason, so a question's identity does not follow the reason's wording.
UNDECIDABLE_CODES = frozenset({"subject_absent", "basis_unresolved", "revisit_withdrawn"})


def check(snapshot, config, rule: dict, key: str, ledger_state: dict, today: date) -> tuple:
    """(result, why, code) of the rule's declared check on one subject; ``code`` names the kind of an
    unknown and is empty otherwise. A rule without an executable check is unknown."""
    evaluator = evaluator_for(rule)
    if evaluator is None:
        return UNKNOWN, "rule declares no executable check", "no_check"
    kind, _, rest = key.partition(":")
    if kind == "commitment" and rest in getattr(snapshot, "ambiguous_commitments", frozenset()):
        # CC-5: the commitment is declared twice; that is fixed in the portfolio, not asked about.
        return UNKNOWN, "the commitment's identity is ambiguous in the portfolio", "subject_ambiguous"
    return evaluator[1](snapshot, config, rule, key, ledger_state, today)


def evaluate(snapshot, config: dict, rules: dict, ledger_state: dict, today: date) -> dict:
    findings = {}
    for _, rule in sorted(rules.items()):
        evaluator = evaluator_for(rule)
        if evaluator is None or rule.get("executor") != "script":
            continue  # declared but not executable in this kernel version
        for finding in evaluator[0](snapshot, config, rule, ledger_state, today):
            findings[finding.issue_id] = finding
    return findings
