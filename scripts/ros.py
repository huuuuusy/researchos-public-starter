#!/usr/bin/env python3
"""ros: the ResearchOS session scheduler.

    ros today [--for <commitment>] [--all]   start of a session: what changed, what needs you
    ros close [--for <commitment> | --session <id>] [--all]   end of a session: which judgment-class changes to keep
    ros propose judgment --file F --target T [--session <id>]
    ros propose episode-close --target <episode.md> --reason R
    ros propose rule --file <revision.json> [--reason R]   a rule revision, admitted only at the terminal
    ros admit <candidate> | --confirm <j> | --reconfirm <j> | --history <j> | --reconfirm-source <sources> | --card <file>
    ros recheck [--all | --card <file>]  changed bases by source, active research first; --card writes a card to tick
    ros recheck <card>#<sheet>  the settings the sides of a comparison ran with: what differs and is not on the sheet
        (recheck --card, admit --card and admit --reconfirm-source are refused under runtime_scope public_starter)
    ros admit --rollback <transaction>  undo one admitted write
    ros receipt <closure receipt id>  look up one episode closure receipt
    ros answer <question> satisfied|unsatisfied|narrow|cancel --reason R|defer --until D|--trigger E
    ros decide <requirement> defer --until YYYY-MM-DD | cancel --reason R | reopen | confirm   (several ids: confirm)
    ros run judgment --target T --executor provider:<id>|copy_packet [--instruction I] [--session <id>]
    ros collect <run> --file <answer> | --abandon --reason R
    ros state <commitment>           Q E J B N of one commitment
    ros state --cards paper|project|person|talk   what the cards of one kind say about themselves
    ros context <commitment|card>    bounded context pack for the session model
    ros map [<judgment|card|commitment:id>] [--no-open]   draw the records as a layered time map and open it
    ros rules [--check]              rule table and open requirements per rule

Most commands check for changes first, except receipt, propose rule, admit --rollback and collect --abandon.
Sessions (source_episodes) run from today to close. Markdown episode cards close via propose episode-close.
"""

from __future__ import annotations

import argparse
import io
import hashlib
import json
import re
import subprocess
import sys
import uuid
from datetime import date, datetime
from contextlib import redirect_stdout
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from researchos_adapters.change_view import (boundary_change_details as _boundary_change_details, counts as basis_counts,  # noqa: E402
                                             card_items, card_markers, change_rows as _change_rows, earlier_text, keep_texts, option_legend, planned_diff, premise_text, recheck_card, render_close, render_group, render_legend, reconfirm_by_source, recheck_view, undo_lines,
                                             render_changes as _render_changes)
from researchos_adapters.context_pack import (AGENT_MARKERS, build_context_pack, card_list, excluded_notes, judgment_marker, pack_notes,  # noqa: E402
                                               portfolio_sensitivity, terminal_channel, visible_state)
from researchos_adapters.command_runner import commit_file  # noqa: E402
from researchos_adapters.reader_view import Reader  # noqa: E402
from researchos_adapters.markdown_repo import build_snapshot, load_config, portfolio_problems  # noqa: E402
from researchos_adapters.writeback import (admitted_at_terminal, unbooked_rollback,  # noqa: E402
                                           WritebackError, as_sent, basis_notes, closed_episode, episode_state_of,  # noqa: E402
                                          landed as landed_block, paste_plan, pin_basis, plan_admit, plan_episode_close, plan_history, plan_reconfirm, refuse_moved, versions_seen)
from researchos_kernel import KERNEL_VERSION, access  # noqa: E402
from researchos_kernel.boundary import (BUDGET_COMPONENTS, budget_problems, budget_spent,  # noqa: E402
                                       completion, declared_budget, exhausted, frozen_budget, ledger_for,
                                       outcome, run_boundary)
from researchos_kernel.judgments import draft_problems, parse_judgments  # noqa: E402
from researchos_kernel.atomic_files import atomic_write_text  # noqa: E402
from researchos_kernel.ledger import (IncompleteLedger, CONFIRMABLE, NOT_ASKED, OPEN_STATUSES, SCOPE_INTENT, binding, digest, landed_or_undone,  # noqa: E402
                                     now_iso, requirement_binding)
from researchos_kernel.messages import MESSAGES, language, name_list, t, unknowns_line  # noqa: E402
from researchos_kernel.admission_state import initial_admission_state, transition_admission_state  # noqa: E402
from researchos_kernel.candidate_envelope import normalize_candidate_envelope  # noqa: E402
from researchos_adapters.filesystem_staging import (FilesystemStagingError, begin_canonical_staging,  # noqa: E402
                                                  confirm_rolled_back, rollback_artifact_mutation)
from researchos_kernel.rule_files import current_read  # noqa: E402
from researchos_kernel.rules import (PURPOSE_VERSION, RULES_RELATIVE, load_rules, relayed_only,  # noqa: E402
                                     write_class)
from researchos_kernel import scope as scope_axis  # noqa: E402
from researchos_kernel.triage import replaced_still_live, triage, waiting_on_triggers  # noqa: E402

SESSION_KEEP = 20


class Context:
    def __init__(self, root: Path, today: date, lang: str = ""):
        self.root = root
        self.today = today
        self.config = load_config(root)
        self.lang = language(lang or self.config.get("language", "zh-CN"))
        self.config["language"] = self.lang
        # Fail closed (Soul §5): "private" admits and dispatches, "personal_vault" admits and never calls a model;
        # a missing, misspelled or other scope runs as the copy-only public starter.
        self.ledger = ledger_for(root, self.config)
        self.config = access.within(self.config, self.ledger.accepted_access())  # what was opened by hand waits for her
        self.runtime_scope = access.scope_of(self.config)
        self.runtime_dir = root / self.config["runtime_dir"]
        self._result = None
        self.opening_budget = None  # set by `today` when its boundary opens a new session

    def boundary(self):
        if self._result is None:
            live = [sid for sid in _open_today(self) if not exhausted(*_session_account(self, sid))]
            self._result = run_boundary(self.root, self.config, snapshot_builder=build_snapshot, today=self.today,
                                        runtime_scope=self.runtime_scope, install_root=ROOT,
                                        ask_room=_ask_room(self, self.opening_budget))
            _record_round(self, self._result, live)  # CC-10: every boundary spends one bnd of each live session
        return self._result

    def refresh(self):
        self._result = None
        return self.boundary()

    def write_class(self) -> dict:
        return write_class(self.root, ROOT)["judgment"]


def emit(args, data: dict, text: str) -> int:
    print(json.dumps(data, ensure_ascii=False, indent=2) if args.json else text)
    return 0


def find_issue(ctx: Context, prefix: str) -> str:
    matches = [issue for issue in ctx.boundary().states["issues"] if issue.startswith(prefix)]
    if len(matches) != 1:
        raise SystemExit(f"requirement id {prefix!r} matches {len(matches)} requirements")
    return matches[0]


# -- today ---------------------------------------------------------------------------
def session_snapshot(result, scope=None) -> dict:
    """The session's starting point. It also carries Sc_ε by extension, frozen at `today`, so that
    `close` judges completion against the scope the session started with (report D4, (H7))."""
    snapshot = result.snapshot
    return {
        "files": {ref: node.file_sha for ref, node in snapshot.nodes.items()},
        "versions": {ref: node.basis_version for ref, node in snapshot.nodes.items()},  # what a basis pins (basis_notes)
        "judgments": {jid: j.block_hash for jid, j in snapshot.judgments.items()},
        "commitments": {cid: dict(c.fields) for cid, c in snapshot.commitments.items()},
        "scope": (scope or result.scope).to_dict() if (scope or result.scope) else {},
        "scope_members": sorted((scope or result.scope).members) if (scope or result.scope) else [],
        "rules": dict(getattr(result, "rule_versions", {}) or {}),  # Ver_ε, frozen with the scope
        # what was already open when the session started (issue -> generation): always this session's
        "open_requirements": {issue: state["generation"] for issue, state in result.states["issues"].items()
                              if state["status"] in OPEN_STATUSES},
    }


def _episode_spec(ctx: "Context", result, intent: str, scope_detail: dict) -> dict:
    """Φ_ε as `today` would freeze it now (CC-6), built by the TaskEnvelope owner."""
    from researchos_kernel.rules import PURPOSE_VERSION, WRITE_CLASS_RELATIVE, _locate
    from researchos_kernel.task_envelope import build_episode_spec
    rules, _ = load_rules(ctx.root, ctx.runtime_scope, ROOT, getattr(result, "kept", ()))
    running = getattr(result, "rule_versions", {}) or {rule_id: rule.get("version", "") for rule_id, rule in rules.items()}
    # The raw bytes, not the parsed contract: a running session's frozen digest must stay comparable.
    contract = _locate(ctx.root, ROOT, WRITE_CLASS_RELATIVE)
    write_class_digest = hashlib.sha256(contract.read_bytes()).hexdigest()  # both the fact and judgment classes
    return build_episode_spec(
        purpose={"intent": intent, "purpose_version": PURPOSE_VERSION},
        context=intent, scope=scope_detail,
        rules=running,
        preserve=[item for rule_id, rule in rules.items() if rule_id in running for item in rule.get("preserve", [])],
        authorization={"fact_writes": "direct_and_recorded", "judgment_writes": "candidate_then_admission",
                       "rule_writes": "researcher_terminal_only", "egress": "context_receipt",
                       "write_class_digest": write_class_digest, "runtime_scope": ctx.runtime_scope},
        budget=declared_budget(ctx.config),
        ask_cap={"asks": declared_budget(ctx.config)["asks"]} if "asks" in declared_budget(ctx.config)
        else {"declared": False},
        source_version_digest=getattr(result, "source_digest", "") or hashlib.sha256(json.dumps(
            result.snapshot.version_map(), sort_keys=True).encode("utf-8")).hexdigest(),
        cutoff=now_iso(), decision_point=getattr(result, "point_id", ""))


def _budget_line(lang: str, budget: dict, spent: dict, spent_out: list) -> str:
    parts = ", ".join(f"{key} {spent.get(key, 0)}/{budget[key]}" for key in BUDGET_COMPONENTS if key in budget)
    if budget.get("boundaries_source") == "kernel_default":
        parts += " (boundaries: kernel default)"
    tail = t(lang, "budget.exhausted", parts=", ".join(spent_out)) if spent_out else ""
    return t(lang, "budget.line", parts=parts, exhausted=tail)


def _record_round(ctx: "Context", result, session_ids) -> None:
    """One boundary evaluated while a session is open is one of its decision boundaries, whether or
    not anything changed (waiting also spends β^bnd). The row names the session and, as its context,
    the kernel's point, so the questions and reopenings of that boundary are attributed to it."""
    if not session_ids:
        return
    with ctx.ledger.lock():
        for sid in session_ids:
            ctx.ledger.decision_point(cutoff=now_iso(), episode_id=sid, context_id=getattr(result, "point_id", ""))


def _session_account(ctx: "Context", session_id: str) -> tuple:
    """(β_ε, spent_t) of one session: the budget it froze and what the ledger charged to it (a narrowed
    session only for its own scope). `today`, `close`, the ask room and dispatch all read this."""
    spec = ctx.ledger.session_start(session_id).get("detail", {}).get("spec")
    return frozen_budget(spec), budget_spent(ctx.ledger, session_id, _session_members(ctx, session_id))


def _open_today(ctx: "Context", known: dict | None = None) -> list:
    """Sessions opened today and not ended, oldest first (from ``known`` when the caller has read them)."""
    known = ctx.ledger.sessions() if known is None else known
    return [sid for sid, row in known.items() if not row["ended"] and row["day"] == ctx.today.isoformat()]


def _ask_room(ctx: "Context", opening: dict | None = None) -> int | None:
    """How many new questions may still be asked: the smallest room of the sessions open today (an
    exhausted session has none), and of the session `today` is about to open (``opening``, its
    declared budget), since that opening boundary is already the new session's. None: no cap."""
    rooms = []
    for sid in _open_today(ctx):
        budget, spent = _session_account(ctx, sid)
        if exhausted(budget, spent):
            rooms.append(0)
        elif isinstance(budget.get("asks"), int):
            rooms.append(max(0, budget["asks"] - spent["asks"]))
    if opening and isinstance(opening.get("asks"), int):
        rooms.append(opening["asks"])
    return min(rooms) if rooms else None


def _session_start(ctx: "Context", session_id: str) -> dict | None:
    """The start snapshot `today` cached for a session; None when that cache is gone or unreadable."""
    try:
        return json.loads((ctx.runtime_dir / "sessions" / f"{session_id}.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _session_members(ctx: "Context", session_id: str) -> set:
    cached = _session_start(ctx, session_id) or {}
    return set(cached.get("scope_members", [])) if cached.get("scope", {}).get("narrowed_by") else set()


FIELD_CONFIRMATION = "field_confirmation"


def _field_digest(commitment_id: str, field: str, value) -> str:
    """The read digest a field confirmation is bound to: the value it was written as (`open_field_confirmations`)."""
    return digest({f"commitment:{commitment_id}": digest(value), "field": field})


def _asks_confirmation(ctx: "Context", issues: dict, fields: dict, row: dict) -> bool:
    """Whether a judgment-class value waits for the researcher or is only recorded. She is asked when an earlier value
    changed: responsibility, always; on a commitment she leads (or led until a change she has not confirmed) the state,
    and the question and priority while it is active. `judgments` never: each judgment is confirmed on its own."""
    cid, key = row["commitment_id"], row["field"]
    own, owner = (issues.get(digest([f"field:{cid}#{name}", PURPOSE_VERSION]), {}) for name in (key, "responsibility"))
    if own.get("status") in {"deferred", "waiting"} or own.get("status") == "open" and own["reason"].endswith(":reopen"):
        return True  # what she put off or reopened stays hers
    if key == "judgments" or not own and not row["before"]:
        return False
    lead = fields.get("responsibility") == "lead" or owner.get("status") in OPEN_STATUSES \
        or owner.get("read_digest") == _field_digest(cid, "responsibility", "lead")
    return key == "responsibility" or lead and (key == "state" or fields.get("state") in ctx.config["active_states"])


def _field_changes(ctx: "Context", started: dict, now: dict, session_id: str) -> tuple:
    """(judgment-class, fact-class field writes) since the session started, for `today` and `close` alike. Each
    judgment-class value has a record pinning it (HJ-12), so a change made between sessions is not lost, and an open
    item that `_asks_confirmation` no longer asks about is set aside. `judgments` is left to admissions, which write it."""
    judged, facts, quiet = [], [], []
    judgment_fields, issues = ctx.write_class()["commitment_fields"], ctx.boundary().states["issues"]
    for cid, fields in sorted(now["commitments"].items()):
        before = started["commitments"].get(cid, {})
        for key in sorted(set(fields) | set(before)):
            row = {"commitment_id": cid, "field": key, "before": before.get(key, ""), "after": fields.get(key, "")}
            record = issues.get(digest([f"field:{cid}#{key}", PURPOSE_VERSION]), {})
            if fields.get(key) != before.get(key):
                (judged if key in judgment_fields else facts).append(row)
            elif key not in judgment_fields or key == "judgments" and record.get("status") not in OPEN_STATUSES:
                continue
            elif record and record["read_digest"] != _field_digest(cid, key, row["after"]):
                judged.append(dict(row, before=t(ctx.lang, "field.last_confirmed" if record["status"] == "resolved" else "field.last_recorded")))
            elif record.get("status") == "open" or not record and row["after"]:
                quiet.append(row if record else dict(row, before=""))
    judged = ctx.ledger.unadmitted_field_changes(judged, session_id)
    held = {(r["commitment_id"], r["field"]) for r in judged + quiet if not _asks_confirmation(ctx, issues, now["commitments"][r["commitment_id"]], r)}
    registered = ctx.ledger.open_field_confirmations(
        judged + quiet, issues, ctx.boundary().requirements, held=held,
        rule={"rule_id": FIELD_CONFIRMATION, "rule_version": KERNEL_VERSION, "purpose_version": PURPOSE_VERSION},
        summary=lambda row: t(ctx.lang, "field.written" if not row["before"] else "field.unconfirmed", commitment=row["commitment_id"],
                              field=row["field"], after=str(row["after"])[:80] or t(ctx.lang, "empty")))
    return judged, facts, registered


def session_completion(ctx: "Context", result, started: dict, session_id: str) -> dict:
    """Report D4 for one session, from what it froze at `today` (H7, P5). `today` and `close` use
    this one function, so they cannot disagree about what counts."""
    frozen = scope_axis.restore(started.get("scope", {}), started.get("scope_members", [])) \
        if started.get("scope_members") is not None and "scope" in started else None
    return completion(result.states["issues"], result.requirements, frozen, today=ctx.today,
                      placements=result.placements, frozen_rules=started.get("rules"),
                      open_at_start=started.get("open_requirements"), judgments_at_start=started.get("judgments"),
                      coverage_domains=getattr(result, "coverage_domains", {}),
                      open_runs=ctx.ledger.unresolved_runs(session_id),
                      unknowns=getattr(result, "unknowns", {}))


def _intent(for_commitment: str | None) -> str:
    """A session's one bounded intent: a commitment, or the whole frozen scope."""
    return f"commitment:{for_commitment}" if for_commitment else SCOPE_INTENT


def _intent_of_target(ctx: Context, target: str) -> str:
    """A card that is a commitment's source stands for that commitment when matching intents."""
    if target.startswith("commitment:"):
        return target
    from researchos_adapters.markdown_repo import parse_portfolio
    portfolio = ctx.root / ctx.config.get("portfolio", "")
    try:
        commitments = parse_portfolio(portfolio.read_text(encoding="utf-8")) if portfolio.is_file() else {}
    except OSError:
        commitments = {}
    owners = [cid for cid, c in commitments.items() if c.get("source_path") == target]
    return f"commitment:{owners[0]}" if len(owners) == 1 else target


def _session_for(ctx: Context, target: str, explicit: str = "", *, required: bool = True) -> str:
    """The open session of today that a command belongs to. An explicit --session must be one of them;
    otherwise the session whose intent is exactly the target, else the one whole-scope session.
    Two candidates are refused rather than guessed: guessing is how one session overwrites another."""
    known = ctx.ledger.sessions()
    today = {sid: known[sid] for sid in _open_today(ctx, known)}
    if explicit:
        if explicit not in today:
            raise SystemExit(f"{explicit} is not a session open today")
        return explicit
    intent = _intent_of_target(ctx, target)
    exact = [sid for sid, row in today.items() if row["intent"] == intent]
    inside = [sid for sid in today if sid not in exact and target and target in _session_members(ctx, sid)]
    whole = [sid for sid, row in today.items() if row["intent"] == SCOPE_INTENT]
    for group in (exact, inside, whole):
        if len(group) == 1:
            return group[0]
        if len(group) > 1:
            raise SystemExit("several sessions are open for this; name one with --session: " + ", ".join(group))
    if required:
        earlier = [sid for sid, row in known.items() if not row["ended"] and row["day"] != ctx.today.isoformat()]
        hint = f" (sessions from earlier days are still open: {', '.join(earlier[-3:])}; close them with " \
               "`ros close --session <id>`)" if earlier else ""
        raise SystemExit("a run needs a session opened today for this target: run `ros today`"
                         + (f" or `ros today --for {intent.split(':', 1)[1]}`" if intent.startswith("commitment:") else "")
                         + hint)
    return ""


def _session_to_close(ctx: Context, args) -> str:
    """Only a session opened today is closed by default; an earlier day's must be named, and a session
    ends once. Nothing is closed by guessing."""
    known, L = ctx.ledger.sessions(), ctx.lang
    if args.session:
        if args.for_commitment:
            raise SystemExit(t(L, "close.both"))
        if args.session not in known:
            raise SystemExit(t(L, "close.no_such", session=args.session))
        if known[args.session]["ended"]:
            raise SystemExit(t(L, "close.ended", session=args.session))
        return args.session
    pool = _open_today(ctx, known)
    if args.for_commitment:
        pool = [sid for sid in pool if known[sid]["intent"] == _intent(args.for_commitment)]
    if not pool:
        earlier = [sid for sid, row in known.items() if not row["ended"]]
        focus = f" --for {args.for_commitment}" if args.for_commitment else ""
        raise SystemExit(t(L, "close.no_session", today="ros today" + focus, close="ros close" + focus)
                         + t(L, "close.earlier", commands=", ".join(f"ros close --session {sid}" for sid in earlier[-3:])) * bool(earlier))
    if len(pool) > 1:
        raise SystemExit(t(L, "close.several", sessions=", ".join(f"{sid} ({known[sid]['intent']})" for sid in pool)))
    return pool[0]


def _session_services(ctx: Context, session_id: str) -> list:
    """The clients that declared themselves on a session's episode rows, in order (each once)."""
    return list(dict.fromkeys(row["detail"]["service"] for row in ctx.ledger.records("episodes")
                              if row.get("episode_id") == session_id and row.get("detail", {}).get("service")))


def cmd_today(ctx: Context, args) -> int:
    intent = _intent(args.for_commitment)
    service, claim = _session_service(args)
    declared = {"service": service, "service_claim": claim} if service else {}
    known = ctx.ledger.sessions()
    if not any(known[sid]["intent"] == intent for sid in _open_today(ctx, known)):
        ctx.opening_budget = declared_budget(ctx.config)  # this boundary is the new session's first (CC-10)
    result = ctx.boundary()
    # The judgment-class field writes are listed as close will list them (HJ-12): since the start of a continued
    # session, and for every session, a field whose value no record pins yet.
    same, snap = [sid for sid in _open_today(ctx, known) if known[sid]["intent"] == intent], session_snapshot(result)
    fields, _, registered = _field_changes(ctx, same and _session_start(ctx, same[-1]) or snap, snap, same[-1] if same else "")
    if registered:
        result = ctx.refresh()
    view = triage(result, ctx.config, ctx.today, only_commitment=args.for_commitment or "")
    view["questions"] = _open_questions(ctx, result, args.for_commitment or "")
    # The date part is the session's day (the real date unless --today pins one), so the id and its day agree.
    session_id = f"{ctx.today:%Y%m%d}T{datetime.now():%H%M%S}-{uuid.uuid4().hex[:4]}"
    sessions = ctx.runtime_dir / "sessions"
    # The Session axis is owned by the ledger's episodes. One session holds one intent (Attention §4.3):
    # a later `today` the same day with the same intent continues it and keeps its starting point and
    # frozen scope (H7); a different intent opens its own session and leaves the other untouched.
    if args.for_commitment and args.for_commitment not in result.snapshot.commitments:
        if args.for_commitment in getattr(result.snapshot, "ambiguous_commitments", frozenset()):
            raise SystemExit(f"commitment {args.for_commitment} is declared more than once in the commitment list; "
                             "make its id unique before focusing a session on it")
        raise SystemExit(f"unknown commitment: {args.for_commitment}")
    # Sc_ε for this session's intent: the frozen scope, or the part of it that belongs to one commitment.
    scope = result.scope
    if scope and args.for_commitment:
        scope = scope_axis.narrow_to_commitment(scope, result.snapshot, args.for_commitment)
    scope_detail = scope.to_dict() if scope else {}
    spec = _episode_spec(ctx, result, intent, scope_detail)
    coverage = {key: value for key, value in result.coverage.items() if key != "uncovered_keys"}
    joined = ""
    with ctx.ledger.lock():  # look up and open under one lock: two `today` calls cannot both open one intent
        known = ctx.ledger.sessions()
        same = [sid for sid in _open_today(ctx, known) if known[sid]["intent"] == intent]
        continuing = bool(same)
        if continuing:
            session_id = same[-1]
            if service and service not in (seen := _session_services(ctx, session_id)):
                # Another client continues this session: a row with neither start nor end, so `sessions()` and the
                # start lookups ignore it; close lists every client's judgment-class changes together.
                ctx.ledger.episode(session_id, detail={**declared, "joined_from": seen[0] if seen else ""})
                joined = seen[0] if seen else t(ctx.lang, "today.joined.unknown")
        else:
            baseline = dict(session_snapshot(result, scope), scope=scope_detail)
            for row in fields:  # listed at the start, so close lists it too: its baseline is the record, not the value
                baseline["commitments"][row["commitment_id"]][row["field"]] = row["before"]
            atomic_write_text(sessions / f"{session_id}.json", json.dumps(baseline, ensure_ascii=False))
            ctx.ledger.episode(session_id, start=now_iso(), object_ids=[intent] if intent != SCOPE_INTENT else [],
                               detail={"open": view["total_open"], "scope": scope_detail, "coverage": coverage,
                                       "day": ctx.today.isoformat(), "spec": spec, **declared})
    if not continuing:
        _record_round(ctx, result, [session_id])  # the opening boundary is this session's first
    start = ctx.ledger.session_start(session_id).get("detail", {})
    frozen_spec = start.get("spec") or {}
    from researchos_kernel.task_envelope import episode_spec_changes
    spec_changes = episode_spec_changes(frozen_spec, spec) if frozen_spec else []
    known = ctx.ledger.sessions()
    stale = [sid for sid, row in known.items() if not row["ended"] and row["day"] != ctx.today.isoformat()]
    live = {sid for sid, row in known.items() if not row["ended"]} | {session_id}
    cached = sorted(sessions.glob("*.json"), key=lambda p: (p.stat().st_mtime_ns, p.name))
    for old in [p for p in cached if p.stem not in live][:-SESSION_KEEP or None]:
        old.unlink()  # the start snapshots are a cache; an open session's is never pruned
    view["completion"] = session_completion(ctx, result, _session_start(ctx, session_id) or {}, session_id)
    view["waiting_on_trigger"] = waiting_on_triggers(result, args.for_commitment or "")
    budget_now, spent_now = _session_account(ctx, session_id)
    data = {"session_id": session_id, "kernel_version": KERNEL_VERSION,
            "changed": {k: len(v) for k, v in result.changed.items()},
            "change_details": _boundary_change_details(result),
            "transitions": len(result.transitions), "stale_sessions": stale,
            "budget": {"limits": budget_now, "spent": spent_now, "exhausted": exhausted(budget_now, spent_now),
                       "problems": budget_problems(ctx.config)},
            "spec": frozen_spec or None, "spec_proposed": spec,
            "spec_changes_pending": spec_changes if continuing else [],
            "portfolio_problems": portfolio_problems(ctx.root, ctx.config, result.snapshot.commitments),
            "basis_groups": basis_counts(result, ctx.ledger),
            "relayed_unconfirmed": sorted(j.id for j in result.snapshot.judgments.values()
                                          if not j.historical and relayed_only(j, result.states)),
            "replaced_still_live": replaced_still_live(result.snapshot, result.states), **view}
    shown = frozen_spec.get("scope_declaration") and start.get("scope") or scope_detail
    data.update(services=_session_services(ctx, session_id),
                joined=t(ctx.lang, "today.joined", first=joined, service=service) if joined else "")
    data = Reader(result, ctx.lang, ctx.ledger.asks()).screen(data)
    return emit(args, data, _render_today(ctx, data, shown=shown, coverage=coverage, continuing=continuing,
                                          problems=len(result.problems), show_all=args.all))


def _render_today(ctx: Context, data: dict, *, shown: dict, coverage: dict, continuing: bool, problems: int,
                  show_all: bool) -> str:
    """The text of `today`, from the same data its --json prints (one boundary, one emit)."""
    L = ctx.lang
    changed, status, budget = data["changed"], data["completion"], data["budget"]
    lines = [t(L, "today.header", date=ctx.today.isoformat(), session=data["session_id"])] + \
        ["  ! " + data["joined"]] * bool(data["joined"]) + [
             t(L, "today.since", added=changed["added"], modified=changed["modified"],
               removed=changed["removed"], transitions=data["transitions"], open=data["total_open"]), ""]
    change_rows = data["change_details"]["items"]
    lines.append(t(L, "today.changes"))
    lines += _render_changes(L, change_rows if show_all else change_rows[:10], related=show_all)
    if not change_rows:
        lines.append("  " + t(L, "none"))
    if not show_all and len(change_rows) > 10:
        lines.append("  " + t(L, "change.omitted", n=len(change_rows) - 10))
    lines.append("")
    if shown and (show_all or (shown.get("cross_scope_keys") or coverage.get("coverage_unknown_in_scope") or coverage.get("coverage_unknown_unowned")
                               or coverage.get("evaluated_match_count") != coverage.get("in_scope_match_count"))):
        # 完成报告要能核对范围：归属节点、跨范围键数、两类覆盖未知及其分母；全部为零时只在 --all 与 --json 里给出。
        lines.append(t(L, "today.scope", node=shown["scope_node"], members=shown["scope_member_count"],
                       cross=len(shown["cross_scope_keys"]), uncovered=coverage.get("coverage_unknown_in_scope", 0),
                       unowned=coverage.get("coverage_unknown_unowned", 0), evaluated=coverage.get("evaluated_match_count", 0),
                       domain=coverage.get("in_scope_match_count", 0)))
        lines.append("")
    if not status.get("scope_frozen"):
        lines.append("  ! " + t(L, "close.unfrozen"))
    if continuing and not data["spec"]:
        lines.append("  ! " + t(L, "today.spec_none"))
    elif data["spec_changes_pending"]:
        # CC-6: the running episode keeps the spec it froze; a changed spec is the next episode's.
        lines.append("  ! " + t(L, "today.spec_changed", parts=", ".join(data["spec_changes_pending"])))
    listed = {row["issue_id"] for group in data["today"] + data["decision"] for row in group["items"]}  # the rest are not shown today
    hidden = [{"commitment_title": t(L, "network"), "items": data["network"]}] + data["support"] + data["needs_review"]
    rest = [row["issue_id"] for row in status["unfinished"] if row["issue_id"] not in listed]
    lines.append(t(L, "today.completion", unfinished=len(status["unfinished"]), held=len(status["held"]), waiting=len(status["waiting"]),
                   rest=t(L, "today.completion.rest", n=len(rest), where=name_list(L, [g["commitment_title"] for g in hidden if any(
                       r["issue_id"] in rest for r in g["items"])])) if rest else "",
                   outside=t(L, "today.completion.outside", outside=status["out_of_scope_open"], unowned=status["unowned_open"])
                   if show_all or status["out_of_scope_open"] or status["unowned_open"] else ""))
    lines += ["  " + unknowns_line(L, status)] * (show_all or any(status.get("unknown_kinds", {}).values()))
    lines += ["  ↻ " + t(L, "unknowns.run", run=run_id) for run_id in status["runs_unknown"]]
    if (shown or {}).get("narrowed_by"):
        lines.append("  " + t(L, "today.narrowed", intent=shown["narrowed_by"]))
    lines += ["  " + _budget_line(L, budget["limits"], budget["spent"], budget["exhausted"])] * (show_all or bool(budget["exhausted"]))
    if budget["exhausted"]:
        # CC-10: the episode has stopped. It asks nothing more, dispatches nothing, and closes as budget_stopped.
        lines.append("  ! " + t(L, "budget.stopped", session=data["session_id"]))
    lines += ["  ! " + problem for problem in budget["problems"]]
    lines.append("")
    if rows := data["portfolio_problems"]:  # a missing portfolio file is one line, without the header
        head = [] if rows[0]["field"] == "portfolio" else [
            t(L, "today.portfolio_problems", n=len(rows), path=ctx.config["portfolio"])]
        lines += head + ["  ! " + row["text"] for row in rows] + [""]

    shown_groups = data["today"] + data["decision"] + (data["support"] + data["needs_review"] + [{"items": data["network"]}] if show_all else [])
    legend = option_legend(L, shown_groups)

    def group(row: dict) -> list:
        return render_group(L, row, legend)

    def question(row: dict) -> list:
        why = t(L, f"why.{row['why']}") if f"why.{row['why']}" in MESSAGES[language(L)] else row["why"]
        options = sorted(row["options"], key=lambda option: option != "cancel") if row["why"] == "subject_absent" else row["options"]
        return [f"  ? [{row['short_id']}] {row['summary']}", "      " + t(L, "question.why", why=why)] + [
            f"      {chr(65 + i)} {t(L, 'answer.' + option)} → ros answer {row['short_id']} {option}"
            + {"cancel": " --reason " + t(L, "ph.reason"), "defer": " --until " + t(L, "ph.date")}.get(option, "")
            for i, option in enumerate(options)]  # when its judgment is gone, cancelling is the likely answer: offered first

    def section(key: str, render, head: str = "") -> list:
        rows = data[key]
        return ([t(L, head or f"today.{key}", n=len(rows), templates=ROOT / "09_templates")] + (["  " + t(L, "none")] if not rows else [])
                + [line for row in rows for line in render(row)] + [""])
    # Today is derived from the research portfolio and never truncated; support items in mainline fold into one line.
    copy_only = ctx.runtime_scope == "public_starter"
    lines += section("today", group) + section("decision", group)
    if data["support"]:
        lines += section("support", group, "today.support.title") if show_all else [t(L, "today.support", n=len(data["support"])), ""]
    lines += section("questions", question)
    if data["waiting_on_trigger"]:
        lines.append(t(L, "today.waiting", n=len(data["waiting_on_trigger"])))
        lines += [f"  … [{row['short_id']}] {row['summary']} — {t(L, 'trigger.date', date=row['trigger'][5:]) if row['trigger'].startswith('date:') else row['trigger']}" for row in data["waiting_on_trigger"]]
        lines.append("")
    elsewhere = sum(len(row["items"]) for row in data["needs_review"]) + len(data["network"])
    if show_all:
        lines.append(t(L, "today.elsewhere.title", n=elsewhere))
        for row in data["needs_review"]:
            lines += group(row)
        if data["network"]:
            lines += render_group(L, {"commitment_title": t(L, "network"), "items": data["network"]}, legend)
    else:
        lines += [t(L, "today.elsewhere.count", n=elsewhere, where=name_list(L, [g["commitment_title"] for g in hidden if g["items"]]))] * bool(elsewhere)
    lines += render_legend(L, legend)
    if problems:
        lines.append(t(L, "today.problems", n=problems))
    lines += [t(L, "today.basis_groups" + "_copy" * copy_only, n=data["basis_groups"]["judgments"], groups=data["basis_groups"]["groups"])] * bool(data["basis_groups"]["groups"])
    relayed = data.get("relayed_unconfirmed", [])
    if relayed:
        lines.append(t(L, "today.relayed_unconfirmed", n=len(relayed), ids=", ".join(relayed[:5]) + (" …" if len(relayed) > 5 else ""),
                       first=relayed[0]))
    replaced = data.get("replaced_still_live", [])
    if replaced:
        lines.append(t(L, "today.replaced_still_live", n=len(replaced), rows=("; " if L == "en" else "；").join(
            t(L, "today.replaced_row", **row) for row in replaced), first=replaced[0]["id"]))
    if data["stale_sessions"]:
        lines.append(t(L, "today.stale_sessions", n=len(data["stale_sessions"]), ids=", ".join(data["stale_sessions"][-3:])))
    return "\n".join(lines)


def _date_arg(value: str | None, flag: str, *, today: date) -> date:
    """A YYYY-MM-DD argument that names a real day after today (a deferral). Every date ros takes
    passes here, so `2026-02-30`, today or a past day is refused everywhere."""
    try:
        day = date.fromisoformat(value) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value or "") else None
    except ValueError:
        day = None
    if day is None:
        raise SystemExit(f"{flag} must be a real date YYYY-MM-DD")
    if day <= today:
        raise SystemExit(f"{flag} {day.isoformat()} must be after today")
    return day


# -- answer: the exit of a bounded question (report D3) ------------------------------------
def _open_questions(ctx: Context, result, only_commitment: str = "") -> list:
    rows = []
    for ask_id, question in sorted(ctx.ledger.asks().items()):
        if question.get("state") != "asked":
            continue
        issue_id = (question.get("issue_ids") or [""])[0]
        if result.states["issues"].get(issue_id, {}).get("status") != "waiting":
            continue
        commitment = result.requirements.get(issue_id, {}).get("commitment_id", "")
        if only_commitment and commitment != only_commitment:
            continue
        detail = question.get("detail", {})
        rows.append({"ask_id": ask_id, "short_id": ask_id[:10], "issue_id": issue_id, "commitment_id": commitment,
                     "summary": detail.get("summary", ""), "why": detail.get("why", ""),
                     "options": question.get("options", [])})
    return rows


def cmd_answer(ctx: Context, args) -> int:
    """One answer to one bounded question; every option has its own destination (report D3)."""
    result = ctx.boundary()
    asks = ctx.ledger.asks()
    matches = [ask_id for ask_id, question in asks.items() if ask_id.startswith(args.question)
               and question.get("state") == "asked"]
    if len(matches) != 1:
        raise SystemExit(t(ctx.lang, "question.no_match", id=args.question, n=len(matches)))
    ask_id = matches[0]
    question = asks[ask_id]
    issue_id = (question.get("issue_ids") or [""])[0]
    state = result.states["issues"].get(issue_id)
    if not state or state["status"] != "waiting":
        raise SystemExit(f"the requirement behind {ask_id[:10]} is no longer waiting on this question")
    option = args.option
    if option not in question.get("options", []):
        raise SystemExit(f"{option} is not offered for this question (a decision stands in for a check "
                         f"only where the check's basis is researcher judgment); offered: {', '.join(question.get('options', []))}")
    if option in {"cancel", "satisfied"} and not args.reason:
        raise SystemExit(f"answer {option} needs --reason")
    if option == "defer":
        until = _date_arg(args.until, "--until", today=ctx.today) if args.until else None
        if until:
            trigger = f"date:{until.isoformat()}"
        elif args.trigger:
            trigger = f"event:{args.trigger}"
        else:
            raise SystemExit("answer defer needs --until YYYY-MM-DD or --trigger <event>")
    else:
        trigger = "next_specification" if option == "narrow" else ""
    registration = result.requirements.get(issue_id, {})
    bound = requirement_binding(issue_id, state, registration)
    channel = _decision_channel(ctx.lang, f"answer:{option}", ask_id[:10])
    summary = state.get("summary", "")
    if channel[0] != "researcher_decision":
        # Any answer moves the requirement (closes, narrows, defers, reopens it): the researcher's alone, as with
        # ros decide cancel and defer. Relayed, the answer is recorded as asserted and the question stays open.
        with ctx.ledger.lock():
            _record_decision(ctx, f"answer:{option}", issue_id, channel, operation="ask", bound=bound,
                             ask_id=ask_id, reason=args.reason or "", action=f"{option}_not_applied")
        emit(args, {"ask_id": ask_id, "answer": option, "applied": False, "permission_state": channel[0]},
             t(ctx.lang, "answer.needs_terminal", id=ask_id[:10], option=option, flags="".join(
                 f" --{name} {value if name == 'until' else json.dumps(value, ensure_ascii=False)}" for name in ("until", "trigger", "reason") if (value := getattr(args, name)))))
        return 1
    with ctx.ledger.lock():
        decision = _record_decision(ctx, f"answer:{option}", issue_id, channel, operation="ask", bound=bound,
                                    ask_id=ask_id, reason=args.reason or "")
        reason = f"researcher_answer:{option}"
        if option == "satisfied":
            check = ctx.ledger.check("met", requirement_id=registration.get("rule_id", ""), bound=bound,
                                     checked_state_ids=[registration.get("binding", "")],
                                     basis=f"established by the researcher's answer to bounded question {ask_id[:10]} "
                                           f"(decision {decision['id'][:10]}, {channel[0]})")
            ctx.ledger.transition(bound, "resolved", reason, summary=summary, check_ids=[check["id"]])
        elif option == "unsatisfied":
            check = ctx.ledger.check("unmet", requirement_id=registration.get("rule_id", ""), bound=bound,
                                     checked_state_ids=[registration.get("binding", "")],
                                     basis=f"established unmet by the researcher's answer to {ask_id[:10]}")
            ctx.ledger.transition(bound, "open", reason, summary=summary, check_ids=[check["id"]])
        elif option == "cancel":
            ctx.ledger.transition(bound, "cancelled", reason, summary=summary)
        else:  # narrow, defer: still an unclosed requirement, waiting on a registered trigger
            ctx.ledger.transition(bound, "waiting", reason, summary=summary, reopen_trigger=trigger)
        ctx.ledger.restate_ask(ask_id, question, issue_id, "answered", answer=option, reopen_trigger=trigger,
                               detail={**question.get("detail", {}), "decision_id": decision["id"],
                                       "reason": args.reason or ""})
    return emit(args, {"ask_id": ask_id, "answer": option, "reopen_trigger": trigger,
                       "permission_state": channel[0]}, t(ctx.lang, "answer.done", id=ask_id[:10], option=option))


# -- close ---------------------------------------------------------------------------
def cmd_close(ctx: Context, args) -> int:
    session_id = _session_to_close(ctx, args)
    started = _session_start(ctx, session_id)
    # The ledger says the session exists; when only its start snapshot (a cache) is gone, changes since
    # the start and the frozen scope cannot be recomputed, so nothing is reported as unchanged or complete.
    cache_note = "" if started is not None else t(ctx.lang, "close.cache_missing")
    result = ctx.boundary()
    if cache_note:
        # No baseline. Field and file changes cannot be recomputed (the note says so), but a judgment
        # block that was never admitted still needs confirmation: it is listed as if new.
        snap = session_snapshot(result)
        accepted = {jid: set().union(*(result.states.get(key, {}).get(jid, set()) for key in
                    ("admitted_judgments", "confirmed_judgments", "history_judgments"))) for jid in snap["judgments"]}
        started = {"judgments": {jid: h for jid, h in snap["judgments"].items() if h in accepted[jid]},
                   "commitments": snap["commitments"], "files": snap["files"]}
    now = session_snapshot(result)
    write_class = ctx.write_class()
    judgment_changes = []
    admitted = result.states["admitted_judgments"]
    confirmed, relayed = result.states.get("confirmed_judgments", {}), result.states.get("relayed_judgments", {})
    for jid, block_hash in sorted(now["judgments"].items()):
        before = started["judgments"].get(jid)
        if before != block_hash:
            judgment = result.snapshot.judgments[jid]
            judgment_changes.append({"judgment_id": jid, "change": "added" if before is None else "modified",
                                     "path": judgment.path, "conclusion": judgment.conclusion,
                                     "admitted": block_hash in admitted.get(jid, set()), "history": block_hash in result.states.get("history_judgments", {}).get(jid, set()),
                                     "confirmed_post_hoc": block_hash in confirmed.get(jid, set()), "relayed": block_hash in relayed.get(jid, set())})
    judgment_changes += [{"judgment_id": jid, "change": "removed"} for jid in sorted(set(started["judgments"]) - set(now["judgments"]))]
    field_changes, fact_fields, registered = _field_changes(ctx, started, now, session_id)
    if registered:
        result = ctx.refresh()  # the confirmations just registered are this session's own open work
    # Out_ε against the scope frozen when the session started, not a scope recomputed now (H7).
    report = session_completion(ctx, result, started, session_id)
    session_budget, spent = _session_account(ctx, session_id)
    spent_out = exhausted(session_budget, spent)
    out = outcome(report, stopped_by_researcher=True, exhausted_components=spent_out)
    asked = spent["asks"]  # the questions attributed to this session, the same count its budget spends
    pending_questions = [{"ask_id": ask_id[:10], "summary": q.get("detail", {}).get("summary", ""),
                          "trigger": f"answer:{ask_id}"} for ask_id, q in sorted(ctx.ledger.asks().items())
                         if q.get("state") == "asked"]
    changed_files = sorted(ref for ref, sha in now["files"].items() if started["files"].get(ref) != sha)
    from researchos_kernel.boundary import diff_versions
    file_changes = _change_rows(diff_versions(started["files"], now["files"]), result.snapshot)
    removed_commitments = sorted(set(started["commitments"]) - set(now["commitments"]))
    # Candidates the researcher declined at her terminal since this session started, read off the
    # ledger order (as unadmitted_field_changes does), never off wall-clock time.
    records = ctx.ledger.records()
    start = next((i for i, row in enumerate(records) if row.get("collection") == "episodes"
                  and row.get("episode_id") == session_id and row.get("start")), len(records))
    candidates = ctx.ledger.candidates()
    declined = [{"candidate_id": (row["payload"]["candidate_ids"] or [""])[0],
                 "how": row["payload"]["detail"].get("how", ""), "object_id": row["payload"]["detail"].get("object_id", ""),
                 "decision_id": row["id"], "target": candidates.get((row["payload"]["candidate_ids"] or [""])[0], {}).get("payload", {}).get("target", "")}
                for row in records[start + 1:] if row.get("collection") == "trajectory" and row.get("kind") == "decision"
                and row["payload"].get("detail", {}).get("action") == "candidate_rejected"]
    # Candidates returned since this session started that the researcher has not decided yet, by the same order.
    returned = dict.fromkeys(cid for row in records[start + 1:] if row.get("collection") == "trajectory"
                             and row.get("kind") == "attempt" for cid in row["payload"].get("output_ids", []))
    pending = [{"candidate_id": cid, "target": body.get("target", ""), "judgment_id": drafted.get("id", ""), "conclusion": drafted.get("fields", {}).get("conclusion", ""),
                "basis": [ref for ref, _ in drafted.get("basis", [])]} for cid in returned for body in [candidates.get(cid, {}).get("payload", {})] for drafted in [body.get("judgment", {})]
               if cid in candidates and not landed_or_undone(candidates[cid]["payload"])
               and (candidates[cid]["payload"].get("admission_state") or {}).get("decision_state") != "rejected"]
    # Applied by hand and its block then confirmed at the terminal: settled, though not an admission.
    by_hand = [{"candidate_id": row["candidate_id"], "judgment_id": jid} for row in pending if (jid := candidates[row["candidate_id"]]["payload"].get("judgment", {}).get("id")) and now["judgments"].get(jid) in confirmed.get(jid, set())]
    pending = [row for row in pending if row["candidate_id"] not in {r["candidate_id"] for r in by_hand}]
    change_details = {"baseline": "session_start", "baseline_available": not bool(cache_note),
                      "scope": "observed_graph", "files": None if cache_note else file_changes,
                      "removed_commitments": None if cache_note else removed_commitments}
    judgment_paths = [ref for ref in changed_files if ref.startswith(tuple(write_class["path_prefixes"]))]
    fact_files = [ref for ref in changed_files if ref not in judgment_paths]
    scope_detail = started.get("scope", {})
    coverage = {key: value for key, value in result.coverage.items() if key != "uncovered_keys"}
    held = [dict(row, kind="question") for row in report["held"]] + [dict(row, kind="trigger") for row in report["waiting"]]
    held_note = cache_note or ("" if report["scope_frozen"] else t(ctx.lang, "close.unfrozen"))
    service, claim = _session_service(args)
    services = list(dict.fromkeys(_session_services(ctx, session_id) + [service] * bool(service)))
    with ctx.ledger.lock():
        ctx.ledger.episode(session_id, end=now_iso(), outcome=out, held=held, asked=asked, detail={
            "judgment_changes": len(judgment_changes), "judgment_fields": len(field_changes),
            "judgment_paths": judgment_paths, "fact_files": len(fact_files), "fact_fields": len(fact_fields),
            "scope": scope_detail, "coverage": coverage, "unfinished": len(report["unfinished"]),
            "out_of_scope_open": report["out_of_scope_open"], "unowned_open": report["unowned_open"],
            "pending_questions": len(pending_questions), "note": held_note,
            "runs_unknown": report["runs_unknown"], "unknown_kinds": report["unknown_kinds"],
            "budget": session_budget, "budget_spent": spent,
            "budget_exhausted": spent_out, **({"service": service, "service_claim": claim} if service else {})})
    data = {"session_id": session_id, "outcome": out, "completion": report, "held": held, "asked": asked,
            "change_details": change_details,
            "pending_questions": pending_questions, "open_runs": report["runs_unknown"], "note": held_note,
            "scope": scope_detail, "coverage": coverage, "fact_files": fact_files, "fact_fields": fact_fields,
            "judgment_changes": judgment_changes, "judgment_fields": field_changes, "judgment_paths": judgment_paths,
            "declined_candidates": declined, "pending_candidates": pending, "confirmed_candidates": by_hand,
            "services": services}
    return emit(args, data := Reader(result, ctx.lang, ctx.ledger.asks()).screen(data), render_close(ctx.lang, data, _budget_line(ctx.lang, session_budget, spent, spent_out), args.all))


def cmd_propose(ctx: Context, args) -> int:
    if args.kind == "rule":
        return _propose_rule(ctx, args)
    if not args.target:
        raise SystemExit(f"propose {args.kind} needs --target")
    if args.kind == "episode-close":
        return _propose_episode_close(ctx, args)
    if not args.file:
        raise SystemExit("propose judgment needs --file")
    if args.executor not in PROPOSE_EXECUTORS:
        raise SystemExit("a provider or copy-packet result enters through `ros run` / `ros collect`, not propose")
    created = _propose_judgments(ctx, Path(args.file).read_text(encoding="utf-8"), args.file, args.target,
                                 executor=args.executor,
                                 session_id=_session_for(ctx, args.target, args.session or "", required=False))
    lines = [t(ctx.lang, "propose.done", n=len(created))] + [f"  ros admit {cid}" for cid in created]
    from researchos_kernel.judgments import Judgment
    stored = ctx.ledger.candidates()
    waits = {cid: note.strip() for cid in created
             if (note := premise_text(ctx.boundary(), ctx.config, ctx.lang, ctx.today, Judgment.from_dict(stored[cid]["payload"]["judgment"])))}
    lines += [f"  ! {line}" for note in waits.values() for line in note.splitlines() if line]
    bound = stored[created[0]]["payload"].get("session_id", "") if created else ""
    opened = (_session_start(ctx, bound) or {}).get("versions", {}) if bound else {}
    notes = [note for cid in created for note in
             basis_notes(ctx.root, ctx.boundary().snapshot, Judgment.from_dict(stored[cid]["payload"]["judgment"]), opened, ctx.lang)]
    lines += [f"  ! {note}" for note in notes]
    if created and not bound:
        lines.append("  ! " + t(ctx.lang, "propose.unbound"))
    return emit(args, {"candidates": created, "session_id": bound, "premises": waits, "notes": notes}, "\n".join(lines))


PROPOSE_EXECUTORS = ("session_agent", "script")


def _propose_judgments(ctx: Context, text: str, origin: str, target: str, *, executor: str, run_id: str = "",
                       session_id: str = "", sent: dict | None = None) -> list:
    """One entry for every executor's judgment drafts: parsed, checked, and recorded as candidates. ``sent``: the
    versions a run was dispatched with. Nothing here writes a card; admission is a separate decision (Soul §3)."""
    found, problems = parse_judgments(text, origin)
    problems += draft_problems(text)
    if problems or not found:
        raise SystemExit("\n".join(problems) or "no judgment block found in file")
    if len(found) > 3:
        raise SystemExit("at most 3 judgment blocks per proposal")
    result = ctx.boundary()
    if target.startswith("commitment:"):
        if target.split(":", 1)[1] not in result.snapshot.commitments:
            raise SystemExit(f"unknown commitment: {target}")
    elif target not in result.snapshot.nodes:  # as ros context: a card outside the scanned graph is never shown again
        raise SystemExit(f"target card not found in the scanned graph: {target}")
    ids = [judgment.id for judgment in found]
    for judgment in found:  # every block is checked before any is recorded: all or none
        if judgment.id in result.snapshot.judgments or ids.count(judgment.id) > 1:
            raise SystemExit(t(ctx.lang, "judgment.id_taken", id=judgment.id))
        earlier, whole = judgment.changes
        unknown = [item for item in earlier if item not in result.snapshot.judgments]
        if judgment.fields.get("changes") and (whole is None or not earlier or unknown):
            raise SystemExit(t(ctx.lang, "propose.changes_unread", id=judgment.id, unknown=", ".join(unknown) or "-"))
        for basis in judgment.basis:
            if not result.snapshot.resolve(basis.ref)[0]:
                raise SystemExit(f"basis cannot be resolved: {basis.ref}")
    # Freeze even unversioned references at proposal time; a later admit may not bless a different basis.
    from researchos_kernel.judgments import BasisRef
    try:
        found = found if sent is None else [as_sent(result.snapshot, judgment, sent) for judgment in found]
        found = tuple(replace(judgment, basis=tuple(
            BasisRef(item.ref, result.snapshot.resolve(item.ref)[1])
            for item in pin_basis(result.snapshot, judgment.basis, refresh=False))) for judgment in found)
    except WritebackError as error:
        raise SystemExit(str(error))
    rows = []
    for judgment in found:
        envelope = _new_candidate("judgment", judgment.conclusion,
                                  [{"kind": "basis", "value": basis.ref} for basis in judgment.basis], {
            "save_target": target,
            "object_type": "judgment",
            "object_id": judgment.id,
            "object_path": target if not target.startswith("commitment:") else result.snapshot.portfolio_path,
            "proposed_state": judgment.conclusion,
            "decision_rationale": judgment.fields.get("basis", ""),
        })
        rows.append((envelope["candidate_id"], judgment, envelope))
    with ctx.ledger.lock():
        for candidate_id, judgment, envelope in rows:
            ctx.ledger.record_candidate(envelope, {"target": target, "judgment": judgment.to_dict(),
                                                   "admission_state": _proposed_state(),
                                                   "created_at": now_iso(), "executor": executor, "run_id": run_id,
                                                   "session_id": session_id})
        if not run_id:  # a run records its own single attempt, linked to its dispatch decision
            ctx.ledger.attempt("", "returned", [cid for cid, _, _ in rows],
                               detail={"judgment_ids": [j.id for _, j, _ in rows], "target": target,
                                       "executor": executor})
    created = [cid for cid, _, _ in rows]
    return created


def _new_candidate(candidate_type: str, summary: str, source_refs: list, writeback: dict) -> dict:
    """A fresh CandidateEnvelope for anything ros proposes: the researcher must confirm it, and it is
    proposed, not admitted (HJ-2). Every proposal path builds its envelope here."""
    return normalize_candidate_envelope({
        "candidate_id": f"c-{uuid.uuid4().hex[:8]}",
        "candidate_type": candidate_type, "summary": summary, "source_refs": source_refs,
        "proposed_writeback": writeback, "required_confirmation": "researcher",
        "validation": {"workflow_status": "proposed", "evidence_state": "candidate"},
        "admission_state": _proposed_state(),
    })


def _rule_file(ctx: Context, rule_id: str) -> str:
    """The descriptor file that declares ``rule_id``, or the path a new one would take."""
    directory = ctx.root / RULES_RELATIVE
    for path in sorted(directory.glob("*.json")) if directory.is_dir() else []:
        try:
            if json.loads(path.read_text(encoding="utf-8")).get("id") == rule_id:
                return str(path.relative_to(ctx.root))
        except (OSError, json.JSONDecodeError):
            continue
    return f"{RULES_RELATIVE}/{rule_id.replace('_', '-')}.json"


def _semver(value: str) -> tuple:
    try:
        return tuple(int(part) for part in str(value).split("."))
    except ValueError:
        return ()


def _propose_rule(ctx: Context, args) -> int:
    """A rule revision is a candidate like any other (Soul §6, HJ-5b): the revised descriptor plus its
    scope, the sessions it comes from, counterexamples, version, review date, retirement condition and
    rollback target. Nothing here changes a rule; the current rules keep running until admission."""
    from researchos_kernel.rules import check_problems, delegation_problems, load_contract, load_registry
    from researchos_kernel.descriptor_schema import violations
    from researchos_kernel.rule_evolution import RuleEvolutionError, build_rule_candidate
    if not args.file:
        raise SystemExit("propose rule needs --file <revision.json> with a descriptor and a revision record")
    try:
        body = json.loads(Path(args.file).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise SystemExit(f"cannot read {args.file}: {error}")
    descriptor, revision = body.get("descriptor"), body.get("revision")
    if not isinstance(descriptor, dict) or not isinstance(revision, dict):
        raise SystemExit("the file needs {\"descriptor\": {...}, \"revision\": {...}}")
    contract, problems = load_contract(ctx.root, ROOT)
    if not contract:
        raise SystemExit("no rule contract to validate against: " + "; ".join(problems))
    found = violations(descriptor, contract) or check_problems(descriptor)
    if found:
        raise SystemExit("the revised descriptor does not meet the current contract: " + "; ".join(found[:5]))
    reasons = delegation_problems(descriptor, write_class(ctx.root, ROOT))
    if reasons:
        raise SystemExit("resolver=script is only for bounded, reversible fact maintenance: " + "; ".join(reasons))
    current, _ = load_registry(ctx.root, ROOT)
    before = current.get(descriptor["id"])
    if before and _semver(descriptor["version"]) <= _semver(before["version"]):
        raise SystemExit(f"a revision must raise the version above {before['version']}")
    rollback = f"{descriptor['id']}@{before['version']}" if before else f"{descriptor['id']}@none"
    if not before and (ctx.root / _rule_file(ctx, descriptor["id"])).exists():
        raise SystemExit(f"{_rule_file(ctx, descriptor['id'])} already exists and declares another rule; "
                         "a new rule cannot take its file")
    if revision.get("rollback_target", rollback) != rollback:
        raise SystemExit(f"rollback_target must be the version this revision replaces: {rollback}")
    known = ctx.ledger.sessions()
    unknown = [sid for sid in revision.get("source_episodes", []) if sid not in known]
    if unknown:
        raise SystemExit("source_episodes must be sessions recorded here: " + ", ".join(unknown))
    major, minor, patch = (list(_semver(descriptor["version"])) + [0, 0, 0])[:3]
    if max(minor, patch) >= 1000 or len(_semver(descriptor["version"])) > 3:
        raise SystemExit("rule versions are MAJOR.MINOR.PATCH with MINOR and PATCH below 1000")
    try:
        record = build_rule_candidate({
            "statement": f"{descriptor['id']} {descriptor['version']}: {descriptor.get('summary_en') or descriptor.get('summary_zh', '')}",
            "scope": revision.get("scope"), "source_episodes": revision.get("source_episodes"),
            "counterevidence": revision.get("counterevidence"), "version": major * 1_000_000 + minor * 1_000 + patch,
            "review_date": revision.get("review_date"), "retire_trigger": revision.get("retire_trigger"),
            "rollback_target": rollback, "created_at": datetime.now().astimezone().isoformat(timespec="seconds")})
    except RuleEvolutionError as error:
        raise SystemExit(f"revision record incomplete: {error}")
    relative = _rule_file(ctx, descriptor["id"])
    base = hashlib.sha256((ctx.root / relative).read_bytes()).hexdigest() if (ctx.root / relative).is_file() else ""
    envelope = _new_candidate(
        "rule_revision", record["statement"][:240],
        [{"kind": "episode", "value": sid} for sid in record["source_episodes"]],
        {"save_target": relative, "object_type": "rule", "object_id": descriptor["id"],
         "object_path": relative, "current_state": before["version"] if before else "absent",
         "proposed_state": descriptor["version"], "decision_rationale": args.reason or ""})
    candidate_id = envelope["candidate_id"]
    with ctx.ledger.lock():
        attempt = ctx.ledger.attempt("", "returned", [candidate_id], detail={"rule_id": descriptor["id"], "action": "rule_revision"})
        ctx.ledger.record_candidate(envelope, {"target": relative, "descriptor": descriptor, "revision": record,
                                               "base_file_sha": base, "attempt_id": attempt["id"],
                                               "admission_state": _proposed_state(), "created_at": now_iso()})
    lines = [t(ctx.lang, "propose.done", n=1), f"  ros admit {candidate_id}"]
    return emit(args, {"candidates": [candidate_id], "rule_id": descriptor["id"], "target": relative}, "\n".join(lines))


def _admit_rule_revision(ctx: Context, args, candidate_id: str) -> int:
    """Land a rule revision through staging (CA-8, P5). The adoption is judged against the rules
    that are running now: the candidate's descriptor is validated by the current contract, it must
    still revise the file it was proposed against, and no check it introduces takes part in its
    own adoption. The new version applies from the next session (Ver_{ε+1})."""
    from researchos_kernel.descriptor_schema import violations
    from researchos_kernel.rules import load_contract
    from researchos_kernel.rule_evolution import normalize_rule_version
    payload = ctx.ledger.candidates()[candidate_id]["payload"]  # cmd_admit has refused a landed one
    relative, descriptor = payload["target"], payload["descriptor"]
    if ctx.runtime_scope != "public_starter":
        if not (ctx.root / RULES_RELATIVE).is_dir():  # one file here would hide every rule the vault borrows
            raise SystemExit(t(ctx.lang, "admit.rule_borrowed", path=RULES_RELATIVE))
        # A rule reshapes every later completion judgment: only the researcher's own answer on this
        # machine's terminal admits it. An agent may propose a revision, never admit one.
        sys.stderr.write(planned_diff(ctx.root, relative, json.dumps(descriptor, ensure_ascii=False, indent=2) + "\n")[1])
        channel = _decision_channel(ctx.lang, "rule_revision", descriptor["id"], declinable=True)
        if channel[1] == "terminal_declined":
            return _decline_candidate(ctx, args, candidate_id, "rule_revision", descriptor["id"], channel)
        if channel[0] != "researcher_decision":
            raise SystemExit(f"a rule revision is admitted only at the researcher's terminal: run "
                             f"`ros admit {candidate_id}` there yourself")
    with ctx.ledger.lock():
        stored = _pending_candidate(ctx, candidate_id)
        path = ctx.root / relative
        now_sha = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""
        if now_sha != payload.get("base_file_sha", ""):
            raise SystemExit(f"the rule changed since this revision was proposed; propose again: {relative}")
        contract, problems = load_contract(ctx.root, ROOT)
        found = violations(descriptor, contract) if contract else problems or ["no contract"]
        if found:
            raise SystemExit("the revision does not meet the current contract: " + "; ".join(found[:5]))
        new_text = json.dumps(descriptor, ensure_ascii=False, indent=2) + "\n"
        fallback = _copy_fallback(ctx, args, "rule_revision", relative, new_text)
        if fallback is not None:
            return fallback
        decision = _record_decision(ctx, "rule_revision", descriptor["id"], channel, candidate_id)
        revision = payload["revision"]
        version = normalize_rule_version({
            "schema_id": revision["schema_id"], "object_kind": "rule_version",
            "rule_version_ref": f"{descriptor['id']}@{descriptor['version']}", "rule_id": revision["rule_id"],
            "version": revision["version"], "statement": revision["statement"], "scope": revision["scope"],
            "source_episodes": revision["source_episodes"], "counterevidence": revision["counterevidence"],
            "review_date": revision["review_date"], "retire_trigger": revision["retire_trigger"],
            "rollback_target": revision["rollback_target"], "stability": "stable",
            "supersedes": [revision["rollback_target"]], "human_disposition_ref": decision["id"],
            "claim_boundary": revision["claim_boundary"]})  # built before anything is written
        admission = _admit_axes(stored["payload"].get("admission_state"))

        def record(receipt: dict) -> None:
            transaction = receipt.get("transaction_id", "")
            attempt = _attempt(ctx, decision, "applied", [relative], transaction_id=transaction)
            effect = ctx.ledger.effect(attempt["id"], [{"object_id": descriptor["id"], "change": "rule_revised",
                                                        "path": relative, "content_id": descriptor["version"]}],
                                       detail={"how": "admit_candidate", "candidate_id": candidate_id,
                                               "decision_id": decision["id"], "rule_version": version,
                                               "receipt_id": receipt.get("receipt_id", ""), "transaction_id": transaction,
                                               "changes": receipt.get("changes", []), "admission_state": admission,
                                               "applies_from": "next_session"})
            # CA-8: the adoption rests on the contract and the decision in force, never on the candidate's checks.
            ctx.ledger.check("met", requirement_id="rule_revision_admission", checked_state_ids=[descriptor["id"]],
                             supports_effect_ids=[effect["id"]],
                             basis=f"descriptor valid under the contract in force; base file unchanged since proposal; "
                                   f"decision channel {channel[0]} ({channel[1]}); "
                                   f"the candidate's own checks were not evaluated")
            _record_candidate_state(ctx, stored, admission, receipt_id=receipt.get("receipt_id", ""))
            ctx.ledger.accept_rule_file(path.name, hashlib.sha256(new_text.encode("utf-8")).hexdigest())
        receipt, _ = _land(ctx, decision, relative, new_text, now_sha or None, record,
                           what=f"rule revision {descriptor['id']}")
    ctx.refresh()
    text = t(ctx.lang, "admit.rule", id=descriptor["id"], version=descriptor["version"], path=relative) + \
        t(ctx.lang, "admit.receipt", transaction=receipt.get("transaction_id", ""))
    return emit(args, {"rule_id": descriptor["id"], "version": descriptor["version"], "path": relative,
                       "transaction_id": receipt.get("transaction_id", ""), "admission_state": admission,
                       "applies_from": "next_session"}, text)


def _propose_episode_close(ctx: Context, args) -> int:
    """Closing an episode is a decision: it becomes a candidate first and lands only on admission."""
    if not args.reason:
        raise SystemExit("propose episode-close needs --reason")
    result = ctx.boundary()
    target = args.target
    node = result.snapshot.nodes.get(target)
    if not node:
        raise SystemExit(f"episode not found in the scanned graph: {target}")
    try:
        episode_state_of(ctx.root, target)  # the same reader admit writes with
    except WritebackError as error:
        raise SystemExit(f"{target}: {error}")
    place = scope_axis.placements_from_snapshot(result.snapshot, ctx.ledger.closure_receipts())[target]
    if place.closed:
        raise SystemExit(f"episode already closed by receipt {place.closure_receipt}: {target}")
    envelope = _new_candidate("episode_close", f"close episode {target}",
                              [{"kind": "episode", "path": target, "value": node.file_sha}], {
        "save_target": target, "object_type": "episode", "object_id": node.id, "object_path": target,
        "current_state": place.episode_state, "proposed_state": "closed",
        "decision_rationale": args.reason,
        "impact_scope": f"leaves cl({place.scope}); the file stays and remains citable",
    })
    candidate_id = envelope["candidate_id"]
    with ctx.ledger.lock():
        attempt = ctx.ledger.attempt("", "returned", [candidate_id], detail={"episode": target, "action": "episode_close"})
        ctx.ledger.record_candidate(envelope, {"target": target, "episode_close": {
            "path": target, "identity": node.id, "file_sha": node.file_sha, "reason": args.reason,
            "scope": place.scope, "attempt_id": attempt["id"]},
            "admission_state": _proposed_state(), "created_at": now_iso()})
    lines = [t(ctx.lang, "propose.done", n=1), f"  ros admit {candidate_id}"]
    return emit(args, {"candidates": [candidate_id]}, "\n".join(lines))


def _admit_episode_close(ctx: Context, args, candidate_id: str) -> int:
    """Land one closure through staging. The closure receipt id is the id of the effect recorded
    for it, minted before the write so the source can name it (the staging receipt cannot be
    named inside the file its digest covers; the effect binds the two). Check, plan, write and
    record happen under the ledger lock, so two admissions cannot both land."""
    snapshot = ctx.boundary().snapshot
    episode = ctx.ledger.candidates()[candidate_id]["payload"]["episode_close"]["path"]
    # As for a judgment candidate, the public starter only shows the planned change, so it asks nothing first.
    channel = ("invoker_asserted", "copy_fallback") if ctx.runtime_scope == "public_starter" else \
        _decision_channel(ctx.lang, "episode_close", episode, declinable=True)
    if channel[1] == "terminal_declined":
        return _decline_candidate(ctx, args, candidate_id, "episode_close", episode, channel)
    if channel[0] != "researcher_decision" and ctx.runtime_scope != "public_starter":
        # Closing an episode leaves the scope, which closes requirements: relayed, it is only recorded as asserted.
        with ctx.ledger.lock():
            _record_decision(ctx, "episode_close", episode, channel, candidate_id, operation="retain_if_consistent",
                             action="close_not_applied")
        emit(args, {"episode": episode, "applied": False, "permission_state": channel[0]},
             t(ctx.lang, "admit.episode_needs_terminal", id=episode))
        return 1
    with ctx.ledger.lock():
        stored = _pending_candidate(ctx, candidate_id)
        close = stored["payload"]["episode_close"]
        relative = close["path"]
        path = ctx.root / relative
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != close["file_sha"]:
            raise SystemExit(f"episode changed since it was proposed; propose again: {relative}")
        place = scope_axis.placements_from_snapshot(snapshot, ctx.ledger.closure_receipts()).get(relative)
        if place and place.closed:
            raise SystemExit(f"episode already closed by receipt {place.closure_receipt}: {relative}")
        closure_id = f"episode-close-{uuid.uuid4().hex[:16]}"
        try:
            relative, new_text, before_sha = plan_episode_close(ctx.root, relative, closure_id)
        except WritebackError as error:
            raise SystemExit(str(error))  # nothing decided: the episode cannot be written
        fallback = _copy_fallback(ctx, args, "episode_close", relative, new_text)
        if fallback is not None:
            return fallback
        decision = _record_decision(ctx, "episode_close", relative, channel, candidate_id)
        admission = _admit_axes(stored["payload"].get("admission_state"))

        def record(receipt: dict) -> None:
            transaction = receipt.get("transaction_id", "")
            closed_episode(ctx.root, relative, closure_id)
            after_sha = next((str(c.get("new_digest") or "") for c in receipt.get("changes", [])
                              if c.get("path") == relative), "")
            bound = binding(attempt_id=close.get("attempt_id", ""), source_version_vector=close["file_sha"])
            attempt = _attempt(ctx, decision, "applied", [relative], transaction_id=transaction,
                               proposal_attempt_id=close.get("attempt_id", ""))
            effect = ctx.ledger.effect(attempt["id"], [{
                "object_id": relative, "episode_identity": close["identity"], "content_id": after_sha,
                "change": "episode_closed", "path": relative, "prior_file_sha": close["file_sha"]}],
                detail={"how": "admit_candidate", "candidate_id": candidate_id, "binding": bound,
                        "decision_id": decision["id"],
                        "reason": close.get("reason", ""), "scope": close.get("scope", ""),
                        "receipt_id": receipt.get("receipt_id", ""), "transaction_id": transaction,
                        "changes": receipt.get("changes", []), "admission_state": admission},
                record_id=closure_id)
            ctx.ledger.check("met", requirement_id="episode_closure", bound=bound, checked_state_ids=[relative],
                             supports_effect_ids=[effect["id"]],
                             basis="frontmatter_parsed_back,closure_receipt_named_in_source,staging_receipt_committed")
            _record_candidate_state(ctx, stored, admission, receipt_id=receipt.get("receipt_id", ""),
                                    closure_receipt=closure_id)
        receipt, _ = _land(ctx, decision, relative, new_text, before_sha, record, what=f"closure of {relative}")
        transaction = receipt.get("transaction_id", "")
    commit = _commit(ctx, relative, f"ros admit: close episode {relative}") if args.commit else ""
    ctx.refresh()
    text = t(ctx.lang, "admit.episode_closed", path=relative, receipt=closure_id) + \
        (t(ctx.lang, "admit.commit", commit=commit) if commit else "") + \
        t(ctx.lang, "admit.receipt", transaction=transaction)
    return emit(args, {"episode": relative, "closure_receipt": closure_id, "commit": commit,
                       "receipt_id": receipt.get("receipt_id", ""), "transaction_id": transaction,
                       "admission_state": admission}, text)


def cmd_receipt(ctx: Context, args) -> int:
    """Look up one closure receipt: the effect, the checks that support it, the candidate, and
    whether a rollback has revoked it."""
    trajectory = ctx.ledger.trajectory()
    found = ctx.ledger.closure_receipts(trajectory).get(args.receipt_id)
    if not found:
        raise SystemExit(f"closure receipt not found in the local ledger: {args.receipt_id}")
    effect = found["record"]
    checks = [row for row in trajectory if row.get("kind") == "check"
              and args.receipt_id in row.get("payload", {}).get("supports_effect_ids", [])]
    detail = effect["payload"].get("detail", {})
    candidate = ctx.ledger.candidates().get(detail.get("candidate_id", ""), {})
    change = next(c for c in effect["payload"]["changes"] if c.get("change") == "episode_closed")
    data = {"closure_receipt": args.receipt_id, "at": effect.get("at", ""), "episode": change.get("path", ""),
            "identity": found["identity"], "revoked": found["revoked"],
            "reason": detail.get("reason", ""), "candidate_id": detail.get("candidate_id", ""),
            "attempt_id": effect["payload"].get("attempt_id", ""),
            "admission_state": detail.get("admission_state", {}), "staging_receipt_id": detail.get("receipt_id", ""),
            "transaction_id": detail.get("transaction_id", ""), "checks": [row["payload"]["result"] for row in checks],
            "candidate_type": candidate.get("envelope", {}).get("candidate_type", "")}
    text = t(ctx.lang, "receipt.row", **{k: data[k] for k in ("closure_receipt", "episode", "at", "reason",
                                                               "candidate_id", "transaction_id")})
    if found["revoked"]:
        text += t(ctx.lang, "receipt.revoked")
    return emit(args, data, text)


def _commit(ctx: Context, path: str, message: str) -> str:
    commit, problem = commit_file(ctx.root, path, message)
    if problem:  # the write has landed: say so here; the reply still gives its receipt
        print(t(ctx.lang, "admit.not_committed", path=path, reason=problem), file=sys.stderr)
    return commit


def _write_through_staging(ctx: Context, relative: str, new_text: str, *, run_id: str,
                           expected_digest: str | None) -> dict:
    """The mutation owner is filesystem_staging: pre-image, digests, receipt and rollback."""
    policy = {"operation": "canonical_writeback", "network_access": "disabled", "credential_access": "denied",
              "allowed_write_targets": [{"path": relative, "mode": "file"}]}
    staging = begin_canonical_staging(root=ctx.root, runtime_scope=ctx.runtime_scope, run_id=run_id, authority_policy=policy)
    try:
        working = staging.verify_for_launch(root=ctx.root, authority_policy=policy)
        target = working / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(new_text.encode("utf-8"))  # keep the caller's line endings exactly
        return staging.promote(expected_preimages={relative: expected_digest})
    finally:
        staging.abort()  # only this attempt's scratch directory; rollback files and receipts live separately


def _copy_fallback(ctx: Context, args, how: str, relative: str, new_text: str, judgment_id: str = "") -> int | None:
    """Soul §5: the public starter keeps canonical promotion off and offers a copy fallback.
    A write that would land in a source is shown as the planned change and not made; nothing is decided
    or recorded. A judgment's text to paste follows the diff. Returns None where promotion is allowed."""
    if ctx.runtime_scope != "public_starter":
        return None
    before, diff = planned_diff(ctx.root, relative, new_text)
    reason = "public_starter: copy fallback only; nothing was written to or admitted into the durable sources"
    steps, pasted = paste_plan(ctx.lang, relative, before, new_text, judgment_id) if judgment_id else ([], "")
    return emit(args, {"promoted": False, "how": how, "path": relative, "reason": reason, "planned_diff": diff, **({"paste": steps} if judgment_id else {})},
                t(ctx.lang, "admit.copy_fallback", how=how, path=relative) + "\n" + diff + (pasted + "\n" + t(ctx.lang, "admit.copy_next", path=relative, id=judgment_id) if judgment_id else ""))


def _decision_channel(lang: str, how: str, object_id: str, declinable: bool = False) -> tuple:
    """(permission_state, evidence) for a decision ros records (admission, rollback, answer, decide).
    Soul §1: only the researcher decides, so
    `researcher_decision` is recorded only when the researcher answered on this machine's
    terminal. Anything else — an agent relaying a chat confirmation, a script — is what it is:
    a decision asserted by whoever ran ros, with the channel written down. So is a pseudo-terminal
    an agent client opened, which its environment gives away. A "no" at the terminal
    stops the command, except where a candidate awaits her answer (``declinable``): there the
    refusal is her decision too, returned as `terminal_declined` for the caller to record."""
    if _CARD_CONFIRMED:  # one terminal answer for every ticked item of a review card (`ros admit --card`)
        return "researcher_decision", _CARD_CONFIRMED
    hers, evidence, marker = terminal_channel()
    if hers:
        kind, _, action = how.partition(":")  # answer:<option> and decide:<action> share one question each
        sys.stderr.write(t(lang, f"prompt.{kind}", id=object_id, action=action) + t(lang, "prompt.yes_no"))
        sys.stderr.flush()
        if sys.stdin.readline().strip().lower() not in {"y", "yes"}:
            if declinable:
                return "researcher_decision", "terminal_declined"
            raise SystemExit(t(lang, "decline.stopped", how=how, id=object_id))
        return "researcher_decision", "terminal_confirmation"
    if marker and evidence.startswith("channel:tty"):
        print(t(lang, "channel.agent_terminal", marker=marker), file=sys.stderr)
    return "invoker_asserted", evidence


def _record_decision(ctx: Context, how: str, object_id: str, channel: tuple, candidate_id: str = "",
                     operation: str = "admit", bound: dict | None = None, **detail) -> dict:
    """HJ-1: the admission is a recorded decision, written after the target is validated and
    before anything lands. Caller holds the lock."""
    permission, evidence = channel
    return ctx.ledger.decision(operation, bound=bound, read_set=[object_id],
                               candidate_ids=[candidate_id] if candidate_id else [], permission_state=permission,
                               detail={"how": how, "object_id": object_id, "decided_at": now_iso(),
                                       "decision_evidence": evidence, **detail})


def _attempt(ctx: Context, decision: dict, status: str, outputs: list, **detail) -> dict:
    """decision -> attempt -> effect: a refused or failed write is recorded, not left implicit."""
    return ctx.ledger.attempt(decision["id"], status, outputs, detail=detail)


def _land(ctx: Context, decision: dict, relative: str, new_text: str, before_sha: str | None, record, *,
          what: str) -> tuple:
    """Land one admitted write and record it: (staging receipt, what ``record(receipt)`` returned).

    The one copy of the landing protocol for every admission. A write the staging owner refuses is
    recorded as refused. A write that landed but could not be recorded is rolled back, and the
    journal says so with a failed attempt and a `writeback_rolled_back` effect on its transaction,
    so `derive_states` and the closure receipts never count it as landed. Caller holds the lock."""
    try:
        receipt = _write_through_staging(ctx, relative, new_text, expected_digest=before_sha,
                                         run_id=f"ros-admit-{uuid.uuid4().hex[:8]}")
    except FilesystemStagingError as error:
        if not error.receipt:  # stopped before any file was touched
            _attempt(ctx, decision, "refused", [], reason=str(error))
            raise SystemExit(f"write refused by the staging owner: {error}" + t(ctx.lang, "admit.file_moved") * ("preimage_conflict" in error.code))
        transaction = error.receipt.get("transaction_id", "")
        _attempt(ctx, decision, "failed", [], reason=str(error), transaction_id=transaction)
        raise SystemExit(f"{what} failed ({error}); transaction {transaction} " + (
            f"could NOT be undone: check {relative} against the copy under {error.receipt.get('rollback_ref', '')}"
            if error.code == "filesystem_compensation_failed" else "was undone and nothing is changed"))
    transaction = receipt.get("transaction_id", "")
    try:
        return receipt, record(receipt)
    except Exception as error:  # written but not fully recorded: undo it, say where
        try:
            rollback_artifact_mutation(root=ctx.root, receipt=receipt)
            undone = "rolled back"
        except (FilesystemStagingError, OSError) as rollback_error:
            undone = f"NOT rolled back ({rollback_error}); run: ros admit --rollback {transaction}"
        try:  # best effort: the journal must not keep claiming a write that was undone
            failed = _attempt(ctx, decision, "failed", [], transaction_id=transaction, reason=str(error))
            if undone == "rolled back":
                ctx.ledger.effect(failed["id"], [{"object_id": decision["payload"]["detail"]["object_id"],
                                                  "change": "writeback_rolled_back", "path": relative}],
                                  detail={"transaction_id": transaction, "reason": "recording failed"})
        except Exception:  # noqa: BLE001 - the message below still says what happened
            undone += " (and the journal could not record the undo)"
        raise SystemExit(f"{what} was written but could not be recorded ({error}); transaction {transaction} {undone}")


def _pending_candidate(ctx: Context, candidate_id: str) -> dict:
    """The stored candidate, refused when it is unknown, already went through admission, or was
    declined by the researcher (a declined candidate stays declined; admitting it needs a new proposal)."""
    stored = ctx.ledger.candidates().get(candidate_id)
    if not stored:
        raise SystemExit(f"candidate not found: {candidate_id}; a candidate is kept in the vault that proposed or collected it (--root)")
    done = landed_or_undone(stored.get("payload", {}))
    if done:
        raise SystemExit(f"candidate already admitted ({done}): {candidate_id}" + "; propose it again to write it" * (done == "rolled_back"))
    if (stored["payload"].get("admission_state") or {}).get("decision_state") == "rejected":
        raise SystemExit(f"candidate declined by the researcher (decision {stored['payload'].get('declined_by', '')}); "
                         f"propose again to admit it: {candidate_id}")
    return stored


def _decline_candidate(ctx: Context, args, candidate_id: str, how: str, object_id: str, channel: tuple) -> int:
    """Soul §1: the researcher's "no" at her terminal is her decision. It is recorded, the candidate
    ends rejected, and nothing is written to any source. Caller has not taken the lock."""
    with ctx.ledger.lock():
        stored = _pending_candidate(ctx, candidate_id)
        state = stored["payload"].get("admission_state") or initial_admission_state(authority_role="normative")
        if state.get("decision_state") == "unproposed":  # legacy candidates predate _proposed_state
            state = _advance(state, ("decision_state", "proposed"))
        rejected = _advance(state, ("decision_state", "rejected"))
        decision = _record_decision(ctx, how, object_id, channel, candidate_id, operation="retire",
                                    action="candidate_rejected")
        _record_candidate_state(ctx, stored, rejected, declined_by=decision["id"])
    return emit(args, {"candidate_id": candidate_id, "how": how, "object_id": object_id, "declined": True,
                       "decision_id": decision["id"], "admission_state": rejected},
                t(ctx.lang, "admit.declined", candidate=candidate_id, how=how, object=object_id))


POST_HOC = frozenset({"confirm_existing_block", "reconfirm_confirmed", "mark_history"})  # break-glass lineage (HJ-8); history


def _record_admission(ctx: Context, judgment_id: str, landed: dict, how: str, *,
                      receipt: dict, admission: dict, candidate_id: str = "", decision_id: str = "",
                      attempt_id: str = "", commitment_field_change: dict | None = None, from_block: str = "") -> None:
    """Record the effect and its check. The caller holds the ledger lock.

    A block that reached the card without prior authorization and is confirmed afterwards is
    break-glass (Soul §3, HJ-8): the record says so, it closes only the confirmation requirement, and it is never
    counted as an admission. A relayed admission (``from_block``) stays one when she confirms it; a judgment kept as history keeps what ``from_block`` had."""
    post_hoc, history = how in POST_HOC, how == "mark_history"
    effect = ctx.ledger.effect(attempt_id, [{"object_id": judgment_id, "content_id": landed["block_hash"],
                                     "change": "judgment_kept_as_history" if history else "direct_change_confirmed" if post_hoc else "judgment_admitted",
                                     "path": landed["path"], **({"from_content_id": from_block} if history else {})}]
                               + [{"object_id": judgment_id, "content_id": landed["block_hash"], "change": "judgment_repinned",
                                   "from_content_id": from_block, "path": landed["path"]}] * bool(from_block and not history),
                               detail={"how": how, "decision_id": decision_id, "receipt_id": receipt.get("receipt_id", ""),
                                       "transaction_id": receipt.get("transaction_id", ""),
                                       "changes": receipt.get("changes", []),
                                       "authorization": "post_hoc_break_glass" if post_hoc and not history else "prior_decision",
                                       "commitment_field_change": commitment_field_change or {},
                                       "admission_state": admission, "candidate_id": candidate_id})
    if post_hoc:
        ctx.ledger.check("met", requirement_id="change_confirmation", checked_state_ids=[judgment_id],
                         supports_effect_ids=[effect["id"]],
                         basis="researcher kept the judgment as history; its text gains no confirmation" if history else
                               "researcher confirmed a change made without prior authorization; "
                               "closes the confirmation requirement only, not an admission")
        return
    ctx.ledger.check("met", requirement_id="judgment_admission", checked_state_ids=[judgment_id],
                     supports_effect_ids=[effect["id"]],
                     basis="block_parsed_back,basis_pinned_to_current_versions,staging_receipt_committed")


def _advance(state: dict, *steps) -> dict:
    for axis, target in steps:
        state = transition_admission_state(state, axis=axis, target=target)
    return state


def _proposed_state() -> dict:
    """A candidate is proposed when it is proposed, not when it is admitted."""
    return _advance(initial_admission_state(authority_role="normative"), ("decision_state", "proposed"))


def _admit_axes(state: dict | None) -> dict:
    """The researcher's admission from wherever the candidate stands. Validation passes only
    after the landed write parsed back, which every caller checks before recording this."""
    state = state or initial_admission_state(authority_role="normative")
    if state.get("decision_state") == "unproposed":  # legacy candidates predate _proposed_state
        state = _advance(state, ("decision_state", "proposed"))
    return _advance(state, ("decision_state", "accepted"), ("mutation_state", "staged"), ("validation_state", "pending"),
                    ("mutation_state", "applied"), ("validation_state", "passed"))


def _record_candidate_state(ctx: Context, stored: dict, state: dict, **extra) -> None:
    """One admission state per candidate: the envelope carries the same axes as the payload
    (its owner strips authority_role to none; the payload keeps the role). Caller holds the lock."""
    envelope = normalize_candidate_envelope({**stored["envelope"], "admission_state": state})
    ctx.ledger.record_candidate(envelope, dict(stored.get("payload", {}), admission_state=state, **extra))


def _block_to_write(ctx: Context, candidate: dict, snapshot) -> str:
    """Where a judgment candidate goes and the exact block admission would write there, for the terminal to show
    before it asks: the researcher confirms the text, not an id."""
    from researchos_kernel.judgments import Judgment
    judgment = Judgment.from_dict(candidate["payload"]["judgment"])
    try:
        relative, new_text, _ = plan_admit(ctx.root, snapshot, target=candidate["payload"]["target"], judgment_id=judgment.id,
                                           fields=judgment.fields, basis=judgment.basis, today=ctx.today, lang=ctx.lang)
    except WritebackError as error:
        raise SystemExit(str(error))  # refused before anything is asked
    block = next(j.raw for j in parse_judgments(new_text, relative)[0] if j.id == judgment.id)
    return t(ctx.lang, "admit.preview", path=relative) + "\n\n" + block + "\n" + earlier_text(ctx.lang, judgment, snapshot) + premise_text(ctx.boundary(), ctx.config, ctx.lang, ctx.today, judgment)


def _admit_judgment_candidate(ctx: Context, args, candidate_id: str, snapshot) -> tuple:
    """Check, plan, write and record under the ledger lock, so two admissions cannot both land."""
    from researchos_kernel.judgments import Judgment
    asked = Judgment.from_dict(_pending_candidate(ctx, candidate_id)["payload"]["judgment"])
    seen, object_id = versions_seen(snapshot, asked), asked.id
    if ctx.runtime_scope != "public_starter" and not _CARD_CONFIRMED and terminal_channel()[0]:
        # the researcher is about to be asked; a review card has shown its blocks already
        sys.stderr.write(_block_to_write(ctx, _pending_candidate(ctx, candidate_id), snapshot) + "\n")
    elif not _CARD_CONFIRMED:  # a relay or the copy-only starter: no block is shown, the premise is still said
        sys.stderr.write(premise_text(ctx.boundary(), ctx.config, ctx.lang, ctx.today, asked))
    # The public starter only shows the planned change (copy fallback below), so it asks nothing first.
    channel = ("invoker_asserted", "copy_fallback") if ctx.runtime_scope == "public_starter" else \
        _decision_channel(ctx.lang, "admit_candidate", object_id, declinable=True)
    if channel[1] == "terminal_declined":
        return _decline_candidate(ctx, args, candidate_id, "admit_candidate", object_id, channel)
    with ctx.ledger.lock():
        stored = _pending_candidate(ctx, candidate_id)
        payload = stored.get("payload", {})
        judgment = Judgment.from_dict(payload["judgment"])
        # The snapshot is older than her answer: a basis may have moved, or another admission written this id, since.
        now = build_snapshot(ctx.root, ctx.config)[0]
        refuse_moved(seen, now, ctx.lang)
        if any(not item.version for item in judgment.basis):
            raise SystemExit("candidate has an unversioned basis; review current evidence and propose again")
        field_change = {}
        if payload["target"].startswith("commitment:"):
            from researchos_adapters.markdown_repo import parse_portfolio
            cid = payload["target"].split(":", 1)[1]
            before = parse_portfolio((ctx.root / snapshot.portfolio_path).read_text(encoding="utf-8"))
        try:
            relative, new_text, before_sha = plan_admit(ctx.root, now, target=payload["target"], judgment_id=judgment.id,
                                            fields=judgment.fields, basis=judgment.basis, today=ctx.today, lang=ctx.lang,
                                            relayed=channel[0] != "researcher_decision" and channel[1] != "copy_fallback")
        except WritebackError as error:
            raise SystemExit(str(error))  # nothing decided: the target cannot be written
        if payload["target"].startswith("commitment:"):
            after = parse_portfolio(new_text)
            if cid in before and cid in after and before[cid].get("judgments") != after[cid].get("judgments"):
                field_change = {"commitment_id": cid, "field": "judgments",
                                "before_digest": digest(before[cid].get("judgments")),
                                "after_digest": digest(after[cid].get("judgments"))}
        # Only a session open now sees the hand-applied judgments: line as a write to confirm (HJ-12); one opened
        # after it is applied starts from it, so the hint names a confirmation only when one will be listed.
        tracked = field_change and any(started["commitments"].get(cid, {}).get("judgments") != after[cid].get("judgments")
                                       for sid in _open_today(ctx) if (started := _session_start(ctx, sid)))
        fallback = _copy_fallback(ctx, args, "admit_candidate", relative, new_text, judgment.id)
        if fallback is not None:
            return fallback
        decision = _record_decision(ctx, "admit_candidate", judgment.id, channel, candidate_id, **({"said": args.said} if args.said else {}))
        admission = _admit_axes(payload.get("admission_state"))

        def record(receipt: dict) -> dict:
            landed = landed_block(ctx.root, relative, judgment.id)
            attempt = _attempt(ctx, decision, "applied", [judgment.id], transaction_id=receipt.get("transaction_id", ""))
            _record_admission(ctx, judgment.id, landed, "admit_candidate", receipt=receipt, admission=admission,
                              candidate_id=candidate_id, decision_id=decision["id"], attempt_id=attempt["id"],
                              commitment_field_change=field_change)
            _record_candidate_state(ctx, stored, admission, receipt_id=receipt.get("receipt_id", ""), landed=landed)
            return landed
        receipt, landed = _land(ctx, decision, relative, new_text, before_sha, record,
                                what=f"admission of {judgment.id}")
    return judgment.id, landed, receipt, admission, channel


def cmd_recheck(ctx: Context, args) -> int:
    if args.sheet:
        from researchos_adapters.comparison import compare_sides
        return emit(args, *compare_sides(ctx.root, Reader(None, ctx.lang, snapshot=build_snapshot(ctx.root, ctx.config)[0]), args.sheet, ctx.lang))
    result = ctx.boundary()
    reader = Reader(result, ctx.lang)
    kept_new = keep_texts(ctx.ledger, result.snapshot, result.snapshot.judgments.values())
    if args.card:
        card = ctx.runtime_dir / f"recheck-card-{ctx.today.isoformat()}.md" if args.card == "auto" else Path(args.card)
        titles = tuple(t(lang, "card.title", date="").split("（")[0].split(" (")[0] for lang in ("zh-CN", "en"))
        if card.exists() and not (card.is_file() and card.read_text(encoding="utf-8", errors="replace").startswith(titles)):
            raise SystemExit(f"{card} exists and is not a re-check card; name another path")
        atomic_write_text(card, reader.scrub(recheck_card(ctx.root, result, ctx.ledger, ctx.lang, ctx.today.isoformat(), reader)))
        return emit(args, {"card": str(card), "kept_new": kept_new}, str(card))
    data, text = recheck_view(ctx.root, result, ctx.ledger, ctx.lang, ctx.config, reader, copy_only=ctx.runtime_scope == "public_starter",
                              everything=args.all)
    return emit(args, dict(reader.screen(data), kept_new=kept_new), reader.scrub(text))


def _admit_by_source(ctx: Context, args) -> int:
    relayed = []

    def one(judgment_id: str) -> str:
        with redirect_stdout(io.StringIO()) as out:
            code = cmd_admit(ctx, argparse.Namespace(**{**vars(args), "reconfirm_source": "", "reconfirm": judgment_id, "json": True}))
        if code:  # a relay reached it: recorded as a proposal, nothing reconfirmed
            relayed.append(judgment_id)
            raise SystemExit(code)
        return json.loads(out.getvalue())["transaction_id"]
    data, text = reconfirm_by_source(ctx.boundary(), ctx.ledger, args.reconfirm_source, args.except_ids, one, ctx.lang, lambda: ctx.boundary().snapshot)
    text = t(ctx.lang, "admit.source_needs_terminal", ids=", ".join(relayed)) if relayed else text  # the channel, not the sources
    return emit(args, data, text) if data["reconfirmed"] else emit(args, data, text) + 1


_CARD_CONFIRMED = ""


def _admit_card(ctx: Context, args) -> int:
    """Run every ticked item of a review card after one answer at this terminal (tick on a card,
    confirm once, instead of one bare-id question per judgment). Each item is still recorded on its own.
    Each item is checked against the snapshot it was made at, before the question and again right before it runs:
    the block and the basis versions its marker names must still be the current ones, else it is not run and the
    card must be made again. A step that exits non-zero is a failure, not done."""
    global _CARD_CONFIRMED
    items, snapshot = card_items(Path(args.card).read_text(encoding="utf-8")), ctx.boundary().snapshot
    failed, runnable = [], []
    for action, ident, marker in items:
        judgment = snapshot.judgments.get(ident)
        if action != "admit" and (not marker or not judgment or marker not in card_markers(snapshot, judgment)):
            failed.append(f"{ident}（{t(ctx.lang, 'card.stale' if marker else 'card.no_marker')}）")
            continue
        runnable.append((action, ident, marker))
    for number, (action, ident, _) in enumerate(runnable, 1):
        print(f"  {number}. {action} {ident}  {(snapshot.judgments[ident].conclusion[:50] if ident in snapshot.judgments else '')}", file=sys.stderr)
        if action == "admit":
            try:
                print(_block_to_write(ctx, _pending_candidate(ctx, ident), snapshot), file=sys.stderr)
            except (SystemExit, KeyError) as error:  # a rule revision or a refusal: said here, and again when it runs
                print(f"     {error}", file=sys.stderr)
    done, writes, base = [], [], {**vars(args), "json": True, "card": "", "candidate": None, "confirm": None, "reconfirm": None, "history": None}
    if runnable:
        channel = _decision_channel(ctx.lang, f"card:{len(runnable)}", str(len(runnable)))
        if channel[0] != "researcher_decision":
            raise SystemExit("a review card runs only from your own terminal, where it asks once")
        _CARD_CONFIRMED = f"{channel[1]}:card:{digest([args.card, runnable])[:10]}"
        ctx.refresh()  # the answer may have come long after the card was checked: check each item again before it runs
    try:
        for action, ident, marker in runnable:
            if action != "admit":  # what she saw on the card is what she confirmed; a newer version is not
                now = ctx.boundary().snapshot  # each write below refreshes, so this is current for every item
                if not now.judgments.get(ident) or marker not in card_markers(now, now.judgments[ident]):
                    failed.append(f"{ident}（{t(ctx.lang, 'card.stale')}）")
                    continue
            steps = [("history", ident)] if action == "history" else [("candidate", ident)] if action == "admit" else \
                ([("confirm", ident)] if action == "confirm_reconfirm" else []) + [("reconfirm", ident)]
            try:
                for number, (key, value) in enumerate(steps):
                    with redirect_stdout(io.StringIO()) as out:
                        code = cmd_admit(ctx, argparse.Namespace(**{**base, key: value}))
                    if isinstance(code, int) and code:  # a refusal or a copy fallback wrote nothing for this step
                        raise SystemExit(f"{key} exited {code}" + ("; confirmed, not reconfirmed" if number else ""))
                    writes.append((ident, json.loads(out.getvalue()).get("transaction_id", "")))
                done.append(ident)
            except SystemExit as error:
                failed.append(f"{ident}（{str(error)[:80]}）")
    finally:
        _CARD_CONFIRMED = ""
    text = t(ctx.lang, "card.done", n=len(done)) + ("\n" + t(ctx.lang, "card.failed", rows=("; " if ctx.lang == "en" else "；").join(failed)) if failed else "")
    return emit(args, {"done": done, "failed": failed, "transactions": writes}, text + undo_lines(ctx.lang, writes))


def cmd_admit(ctx: Context, args) -> int:
    if getattr(args, "rollback", ""):
        return _cmd_rollback(ctx, args)
    if getattr(args, "card", ""):
        return _admit_card(ctx, args)
    if getattr(args, "reconfirm_source", ""):
        return _admit_by_source(ctx, args)
    result = ctx.boundary()
    snapshot, receipt = result.snapshot, {}
    if args.said and not args.candidate:
        raise SystemExit(t(ctx.lang, "admit.said_unused"))
    if args.candidate:
        candidate = _pending_candidate(ctx, args.candidate)  # nothing to ask about; each path checks again under its lock
        if args.said and (ctx.runtime_scope == "public_starter" or candidate.get("envelope", {}).get("candidate_type") != "judgment"):
            raise SystemExit(t(ctx.lang, "admit.said_unused"))  # it would not be kept, so it is not taken
        if candidate.get("envelope", {}).get("candidate_type") == "rule_revision":
            return _admit_rule_revision(ctx, args, args.candidate)
        if candidate.get("envelope", {}).get("candidate_type") == "episode_close":
            return _admit_episode_close(ctx, args, args.candidate)
        admitted = _admit_judgment_candidate(ctx, args, args.candidate, snapshot)
        if isinstance(admitted, int):
            return admitted  # copy fallback or the researcher's refusal: nothing written
        judgment_id, landed, receipt, admission, channel = admitted
        how = "admit_candidate"
    else:
        how = "confirm_existing_block" if args.confirm else "mark_history" if args.history else "reconfirm_basis"
        judgment_id = args.confirm or args.reconfirm or args.history
        seen = versions_seen(snapshot, snapshot.judgments.get(judgment_id))
        block = snapshot.judgments[judgment_id].block_hash if judgment_id in snapshot.judgments else ""
        if args.reconfirm and block not in result.states["admitted_judgments"].get(judgment_id, set()):
            # A reconfirm re-pins the basis of what was already accepted; it cannot promote a block.
            # An admitted judgment stays admitted; one only confirmed after the fact stays that; one
            # never confirmed has nothing to reconfirm (HJ-8).
            # Classified by the block as it stands: a hand edit since the acceptance is not re-pinned
            # into an admission (a basis change elsewhere does not change the block's own hash).
            how = "reconfirm_confirmed"
            if block not in result.states.get("confirmed_judgments", {}).get(judgment_id, set()):
                raise SystemExit(f"this version of {judgment_id} was never admitted or confirmed (it may have been "
                                 f"edited since): confirm it first (ros admit --confirm {judgment_id}) or propose it")
        try:
            if args.confirm:
                judgment = snapshot.judgments.get(args.confirm)
                if not judgment:
                    raise SystemExit(f"judgment not found: {args.confirm}")
                if (judgment.block_hash in result.states.get("confirmed_judgments", {}).get(judgment.id, set())
                        | result.states["admitted_judgments"].get(judgment.id, set())) \
                        and not relayed_only(judgment, result.states):  # a relayed admission is hers once she confirms it
                    raise SystemExit(f"this version of {judgment.id} is already confirmed or admitted")
                landed = {"path": judgment.path, "block_hash": judgment.block_hash, "line": judgment.line}
            if not args.confirm or relayed_only(judgment, result.states):  # the card says "relayed": her confirmation replaces it
                relative, new_text, before_sha = (plan_history if args.history else plan_reconfirm)(
                    ctx.root, snapshot, judgment_id, ctx.today, lang=ctx.lang, **({"repin": False} if args.confirm else {}))
        except WritebackError as error:
            raise SystemExit(str(error))  # nothing decided: the target is not there or cannot be written
        sys.stderr.write("" if args.history else premise_text(result, ctx.config, ctx.lang, ctx.today, snapshot.judgments[judgment_id]))
        if args.reconfirm or args.history:
            fallback = _copy_fallback(ctx, args, how, relative, new_text, judgment_id)
            if fallback is not None:
                return fallback
        if args.confirm and not _CARD_CONFIRMED and terminal_channel()[0] and (relayed_only(judgment, result.states) or judgment.changes[0]):
            said = ctx.ledger.relayed_words(judgment_id)  # what she is about to confirm, not only its id
            sys.stderr.write(judgment.raw + "\n" + earlier_text(ctx.lang, judgment, snapshot)
                             + ("\n" + t(ctx.lang, "admit.said", said=said) + "\n") * bool(said) + "\n")
        channel = _decision_channel(ctx.lang, how, judgment_id)
        if channel[0] != "researcher_decision":
            # Confirming, reconfirming or retiring what was already written closes a requirement, which is the
            # researcher's alone, as with ros decide confirm: relayed, it is recorded as asserted and stays open.
            with ctx.ledger.lock():
                _record_decision(ctx, how, judgment_id, channel, operation="retain_if_consistent",
                                 action="confirm_not_applied")
            asked = "history" if args.history else "confirm" if args.confirm else "reconfirm"
            emit(args, {"judgment_id": judgment_id, "applied": False, "permission_state": channel[0]}, t(ctx.lang, f"admit.{asked}_needs_terminal", id=judgment_id))
            return 1
        post_hoc = how in POST_HOC
        with ctx.ledger.lock():
            args.history or refuse_moved(seen, build_snapshot(ctx.root, ctx.config)[0], ctx.lang)
            decision = _record_decision(ctx, how, judgment_id, channel, operation="retain_if_consistent" if post_hoc else "admit")
            if args.confirm and not relayed_only(judgment, result.states):
                admission = initial_admission_state()  # not an admission: no decision axis is claimed
                attempt = _attempt(ctx, decision, "confirmed_without_write", [judgment_id], transaction_id="")
                _record_admission(ctx, judgment_id, landed, how, receipt=receipt, admission=admission,
                                  decision_id=decision["id"], attempt_id=attempt["id"])
            else:
                admission = initial_admission_state() if post_hoc else _admit_axes(None)

                def record(receipt: dict) -> dict:
                    landed = landed_block(ctx.root, relative, judgment_id)
                    attempt = _attempt(ctx, decision, "applied", [judgment_id],
                                       transaction_id=receipt.get("transaction_id", ""))
                    _record_admission(ctx, judgment_id, landed, how, receipt=receipt, admission=admission,
                                      decision_id=decision["id"], attempt_id=attempt["id"],
                                      from_block=judgment.block_hash if args.confirm else block if args.history else "")
                    return landed
                receipt, landed = _land(ctx, decision, relative, new_text, before_sha, record,
                                        what=f"reconfirmation of {judgment_id}")
    commit = _commit(ctx, landed["path"], f"ros admit: {judgment_id}") if args.commit and receipt else ""
    refreshed = ctx.refresh()  # local boundary: chained effects are recorded in the same round
    keep_texts(ctx.ledger, refreshed.snapshot, [j for j in [refreshed.snapshot.judgments.get(judgment_id)] if j])
    relayed = channel[0] != "researcher_decision"  # this decision's own channel, not a set derived afterwards
    text = t(ctx.lang, "admit.history" if args.history else "admit.confirmed_relay" if args.confirm and receipt else "admit.confirmed" if how in POST_HOC else "admit.relayed" if relayed else "admit.done",
             id=judgment_id, path=landed["path"], line=landed["line"]) + \
        (t(ctx.lang, "admit.commit", commit=commit) if commit else "")
    text += t(ctx.lang, "admit.receipt", transaction=receipt.get("transaction_id", "")) if receipt else ""
    return emit(args, {"judgment_id": judgment_id, **landed, "commit": commit, "relayed": relayed,
                       "receipt_id": receipt.get("receipt_id", ""), "transaction_id": receipt.get("transaction_id", ""),
                       "admission_state": admission}, text)


def _cmd_rollback(ctx: Context, args) -> int:
    """Undo one admitted write through the same owner that made it."""
    if ctx.runtime_scope == "public_starter":
        # The copy-only starter writes no source, so it may not undo one either, even if an earlier
        # writing run left a rollback receipt under the same root.
        raise SystemExit("the public starter is copy-only: it writes no source and rolls none back")
    stored = ctx.root / "06_active_context/work_state/.artifact-rollbacks" / args.rollback / "receipt.json"
    if not stored.is_file():
        raise SystemExit(f"receipt not found: {args.rollback}")
    channel = _decision_channel(ctx.lang, "rollback", args.rollback)
    if channel[0] != "researcher_decision" and admitted_at_terminal(ctx.ledger.trajectory(), args.rollback):
        # A relay may undo only an admission that was itself relayed; what she admitted at her terminal she undoes there.
        with ctx.ledger.lock():
            _record_decision(ctx, "rollback", args.rollback, channel, operation="rollback", action="rollback_not_applied")
        emit(args, {"rolled_back": "", "transaction_id": args.rollback, "applied": False, "permission_state": channel[0]},
             t(ctx.lang, "admit.rollback_needs_terminal", id=args.rollback))
        return 1
    with ctx.ledger.lock():  # one lock from the receipt to the last row: two calls cannot both book one rollback
        decision = _record_decision(ctx, "rollback", args.rollback, channel, operation="rollback")
        try:
            receipt = json.loads(stored.read_text(encoding="utf-8"))  # as it stands now, not as it was before she answered
            if not isinstance(receipt, dict) or receipt.get("transaction_id") != args.rollback:
                raise FilesystemStagingError("filesystem_rollback_invalid")  # another transaction's receipt: undo and book nothing
            if receipt.get("status") == "prepared" and channel[0] != "researcher_decision":
                raise FilesystemStagingError("filesystem_rollback_invalid")
            unbooked, effect = unbooked_rollback(ctx.ledger.trajectory(), args.rollback, receipt)
            result = (confirm_rolled_back if unbooked else rollback_artifact_mutation)(root=ctx.root, receipt=receipt)
        except FilesystemStagingError as error:
            _attempt(ctx, decision, "refused", [], reason=str(error))
            raise SystemExit(f"rollback refused: {error}" + t(ctx.lang, "admit.rollback_moved") * (error.code == "filesystem_rollback_conflict"))
        except (OSError, ValueError) as error:
            _attempt(ctx, decision, "failed", [], reason=str(error), transaction_id=args.rollback)
            raise SystemExit(f"rollback not finished ({error}); run it again: ros admit --rollback {args.rollback}")
        attempt = _attempt(ctx, decision, "applied", [args.rollback], transaction_id=args.rollback)
        # The candidate keeps its history: its mutation axis moves to rolled_back, nothing is
        # deleted. It is found through the effect this transaction recorded, not its latest receipt.
        candidates = ctx.ledger.candidates()
        owners = {row["payload"]["detail"].get("candidate_id") for row in ctx.ledger.trajectory()
                  if row.get("kind") == "effect" and row["payload"].get("detail", {}).get("transaction_id") == args.rollback}
        for candidate_id in sorted(owner for owner in owners if owner in candidates):
            candidate = candidates[candidate_id]
            if (candidate["payload"].get("admission_state") or {}).get("mutation_state") == "applied":
                _record_candidate_state(ctx, candidate, _advance(candidate["payload"]["admission_state"],
                                                                 ("mutation_state", "rolled_back")),
                                        rolled_back_by=args.rollback)
        effect = effect or ctx.ledger.effect(attempt["id"], [{"object_id": str(change.get("path", "")), "content_id": str(change.get("prior_digest") or ""),
                                         "change": "writeback_rolled_back", "path": str(change.get("path", ""))}
                                        for change in receipt.get("changes", [])],
                                   detail={"transaction_id": args.rollback, "result": result})
        accepted = (ctx.ledger.read_cursor().get("rule_files") or {}) if unbooked else {}
        for change in receipt.get("changes", []):
            if str(change.get("path", "")).startswith(RULES_RELATIVE + "/"):
                name = Path(change["path"]).name
                # The version this rollback restored, not whatever the file holds by now. Booked late, it moves the
                # acceptance only from the version it undid: one she confirmed in between stays.
                if not unbooked or accepted.get(name, "") == change.get("new_digest"):
                    ctx.ledger.accept_rule_file(name, change.get("prior_digest") or "")
        ctx.ledger.check("met", requirement_id="writeback_rollback", supports_effect_ids=[effect["id"]],
                         basis="rollback_receipt_verified")
    return emit(args, {"rolled_back": args.rollback, **result},
                t(ctx.lang, "admit.rolled_back", transaction=args.rollback))


def _decide_batch(ctx: Context, args) -> int:
    """Confirm several field or rule file changes after one terminal answer, each recorded on its own."""
    global _CARD_CONFIRMED
    states, registry = ctx.boundary().states["issues"], ctx.boundary().requirements
    ids = list(dict.fromkeys(find_issue(ctx, prefix) for prefix in args.requirement))
    for issue_id in ids:
        if args.action != "confirm" or states[issue_id]["status"] not in OPEN_STATUSES and states[issue_id]["reason"] != NOT_ASKED or not str(registry.get(issue_id, {}).get("binding", "")).startswith(CONFIRMABLE):
            raise SystemExit(f"several ids are only for confirm of open judgment-class field, rule file or access changes ({issue_id[:10]}); nothing moved")
        print(f"  {issue_id[:10]}  {states[issue_id].get('summary', '')[:70]}", file=sys.stderr)
    if (channel := _decision_channel(ctx.lang, "decide_batch:confirm", str(len(ids))))[0] != "researcher_decision":
        raise SystemExit("confirming several items runs only from your own terminal, where it asks once")
    done, failed, _CARD_CONFIRMED = [], [], f"{channel[1]}:decide:{digest(ids)[:10]}"
    try:
        for issue_id in ids:
            try:
                with redirect_stdout(io.StringIO()):
                    done.append(cmd_decide(ctx, argparse.Namespace(**{**vars(args), "requirement": [issue_id]})) or issue_id[:10])
            except SystemExit as error:
                failed.append(f"{issue_id[:10]}（{str(error)[:80]}）")
    finally:
        _CARD_CONFIRMED = ""
    return emit(args, {"done": done, "failed": failed}, t(ctx.lang, "decide_batch.done", n=len(done))
                + ("\n" + t(ctx.lang, "card.failed", rows=("; " if ctx.lang == "en" else "；").join(failed)) if failed else "")) + bool(failed)


def cmd_decide(ctx: Context, args) -> int:
    if len(args.requirement) > 1:  # several ids: confirm only, asked once
        return _decide_batch(ctx, args)
    issue_id = find_issue(ctx, args.requirement[0])
    state = ctx.boundary().states["issues"][issue_id]
    payload = {"action": args.action, "reason": args.reason or ""}
    until = ""
    if args.action == "defer":
        payload["until"] = until = _date_arg(args.until, "--until", today=ctx.today).isoformat()
    if args.action == "cancel" and not args.reason:
        raise SystemExit("cancel needs --reason")
    registry = ctx.boundary().requirements.get(issue_id, {})
    if args.action == "confirm" and state["status"] not in OPEN_STATUSES and state["reason"] != NOT_ASKED:
        raise SystemExit(f"{issue_id[:10]} is {state['status']}: there is nothing open to confirm")
    if args.action == "confirm" and not str(registry.get("binding", "")).startswith(CONFIRMABLE):
        # HJ-12: a requirement that needs a check to hold is not closed by saying so (Soul §3).
        raise SystemExit("confirm is for a judgment-class field, rule file or access change (ros admit --confirm <judgment> "
                         "confirms a judgment block; other requirements close on their declared check)")
    bound = requirement_binding(issue_id, state, registry)
    # Soul §1: every decision here is the researcher's only when answered at this machine's terminal;
    # an agent relaying a confirmation is recorded as invoker_asserted, whatever the action.
    channel = _decision_channel(ctx.lang, f"decide:{args.action}", issue_id[:10])
    if args.action in {"cancel", "confirm"} and channel[0] != "researcher_decision":
        # Closing a requirement by saying so is the researcher's alone: relayed, the request is recorded
        # as asserted and nothing moves. The requirement keeps its state until she answers at the terminal.
        with ctx.ledger.lock():
            ctx.ledger.decision("admit" if args.action == "confirm" else "retire", bound=bound,
                                permission_state=channel[0],
                                detail={"action": f"{args.action}_not_applied", "binding": registry.get("binding", ""),
                                        "reason": payload["reason"], "decision_evidence": channel[1]})
        emit(args, {"issue_id": issue_id, **payload, "applied": False, "status": state["status"],
                    "permission_state": channel[0]},
             t(ctx.lang, "decide.needs_terminal", id=issue_id[:10], action=args.action, reason_flag=t(ctx.lang, "decide.reason_flag") if args.action == "cancel" else ""))
        return 1
    # deferred is entered only by the researcher's own decision (architecture, requirement axis): relayed, the
    # deferral is recorded as a proposal (in_effect False) and the requirement and its question keep their state.
    relayed = args.action == "defer" and channel[0] != "researcher_decision"
    with ctx.ledger.lock():
        if args.action == "confirm":
            # Confirmation is of the value she was shown: read the field as it stands under the lock, not the digest taken when the command began.
            kind, _, subject = str(registry["binding"]).partition(":")
            if kind != "field":
                read, accept = current_read(kind, subject, ctx.ledger, ctx.root, ROOT, lambda: build_snapshot(ctx.root, ctx.config)[0])
                now = digest(read)
            else:
                from researchos_adapters.markdown_repo import parse_portfolio
                cid, _, key = subject.partition("#")
                current = parse_portfolio((ctx.root / ctx.boundary().snapshot.portfolio_path).read_text(encoding="utf-8")).get(cid)
                now = _field_digest(cid, key, dict(current.fields).get(key, "") if current else "")
            if now != state["read_digest"]:
                raise SystemExit(t(ctx.lang, "decide.field_changed", id=issue_id[:10]))
        trigger = state.get("reopen_trigger", "")
        if state["status"] == "waiting" and trigger.startswith("answer:") and not relayed:
            question = ctx.ledger.asks().get(trigger[7:])
            if question and question.get("state") == "asked":
                ctx.ledger.restate_ask(trigger[7:], question, issue_id, "withdrawn",
                                       detail={"reason": f"decided directly with ros decide {args.action}"})
        if args.action == "defer":
            ctx.ledger.decision("defer", bound=bound, detail={"reason": payload["reason"], "until": until, "in_effect": not relayed,
                                                               "decision_evidence": channel[1]}, permission_state=channel[0])
        elif args.action == "confirm":
            ctx.ledger.decision("admit", bound=bound, permission_state=channel[0],
                                detail={"action": f"{kind}_confirmed", "binding": registry.get("binding", ""),
                                        "value": state["read_digest"], "reason": payload["reason"],
                                        "decision_evidence": channel[1]})
        to = {"defer": "deferred", "cancel": "cancelled", "reopen": "open", "confirm": "resolved"}[args.action]
        if not relayed:
            ctx.ledger.transition(bound, to, f"{channel[0]}:{args.action}", summary=state.get("summary", ""), until=until)
            if args.action == "confirm" and kind != "field":
                accept()
    return emit(args, {"issue_id": issue_id, **payload, **({"permission_state": channel[0], "in_effect": False} if relayed else {})},
                t(ctx.lang, "decide.defer_relayed" if relayed else "decide.done", id=issue_id[:10], action=args.action, until=until, reason_flag=f" --reason {json.dumps(args.reason, ensure_ascii=False)}" * bool(args.reason)))


# -- state / context / rules ---------------------------------------------------------------------
def cmd_state(ctx: Context, args) -> int:
    if bool(args.commitment) == bool(args.cards):
        raise SystemExit("ros state takes a commitment id or --cards <kind>, one of the two")
    result, reader = ctx.boundary(), Reader(ctx.boundary(), ctx.lang)
    snapshot = result.snapshot
    if args.cards:
        return emit(args, *card_list(snapshot, args.cards, ctx.lang, reader.field))
    commitment = snapshot.commitments.get(args.commitment)
    if not commitment:
        raise SystemExit(f"unknown commitment: {args.commitment}")
    judgments = [j for j in snapshot.judgments.values() if snapshot.commitment_for_judgment(j) == commitment.id]
    evidence = []
    for ref in [commitment.get("source_path")] + [b.ref for j in judgments for b in j.basis]:
        resolved, _ = snapshot.resolve(ref) if ref else ("", "")
        if resolved and resolved not in evidence:
            evidence.append(resolved)
    view = triage(result, ctx.config, ctx.today, only_commitment=commitment.id)
    mark = judgment_marker(snapshot, result.states, ctx.lang, label := portfolio_sensitivity(ctx.root, snapshot)[0])
    open_rows = [row for group in view["today"] + view["decision"] + view["support"] + view["needs_review"] for row in group["items"]]
    judgments, evidence, open_rows, withheld = visible_state(result, label, judgments, evidence, open_rows)
    open_rows, said = reader.screen(open_rows), lambda name, value: value if reader.field(name) else reader.gap
    data = {"commitment_id": commitment.id, "title": commitment.title if reader.field("title") else commitment.id, "Q": said("question", commitment.get("question")),
            "E": evidence, "withheld": withheld,
            "J": reader.screen([{"id": j.id, "conclusion": j.conclusion, "conditions": j.fields.get("conditions", ""), "path": j.path,
                   "admitted": j.block_hash in result.states["admitted_judgments"].get(j.id, set()),
                   "confirmed_post_hoc": j.block_hash in result.states.get("confirmed_judgments", {}).get(j.id, set()),
                   "confirmation": state, "marks": marks, **{name: status == name for name in ("stale", "unresolved", "historical", "premise", "no_basis")}}
                  for j in judgments for state, status, marks in [mark(j)]]),
            "B": [{"id": r["short_id"], "summary": r["summary"]} for r in open_rows], "N": said("next_step", commitment.get("next_step"))}
    L = ctx.lang
    lines = [t(L, "state.header", title=data["title"], id=commitment.id, state=said("state", commitment.state)),
             t(L, "state.q", value=data["Q"] or t(L, "not_written")), t(L, "state.e")]
    lines += [f"  · {ref}" for ref in evidence or [t(L, "none")]]
    lines += [t(L, "state.j")] + [f"  · {j['id']}: {j['conclusion']}" + t(L, "state.confirmed_post_hoc") * (j["confirmed_post_hoc"] and not j["admitted"])
                               + "".join("  " + mark for mark in j["marks"])
                               + ("\n" + t(L, "state.conditions", value=j["conditions"])) * bool(j["conditions"]) for j in data["J"]] + (["  " + t(L, "none")] if not data["J"] else [])
    lines += [t(L, "state.b")] + [f"  · [{b['id']}] {b['summary']}" for b in data["B"]] \
        + (["  " + t(L, "none")] if not data["B"] else [])
    lines += [t(L, "state.n", value=data["N"] or t(L, "not_written"))] + [t(L, "state.withheld", **withheld)] * any(withheld.values())
    return emit(args, data, "\n".join(lines))


SERVICE_NAME = re.compile(r"[A-Za-z0-9_.-]{1,40}")


def _session_service(args) -> tuple:
    """(service, claim source) of where a pack goes. Every source here is a claim, not proof:
    an explicit flag, an environment variable, or the agent host's own marker. None → unknown."""
    import os
    for value, source in ((getattr(args, "service", ""), "flag:--service"), (os.environ.get("RESEARCHOS_SESSION_SERVICE", ""), "env:RESEARCHOS_SESSION_SERVICE"),
                          *((name if os.environ.get(marker) else "", f"env:{marker}") for marker, name in AGENT_MARKERS.items())):
        if value:
            if not SERVICE_NAME.fullmatch(value):
                raise SystemExit("--service must be a short name: letters, digits, _ . - (at most 40)")
            return f"session_agent:{value}", source
    return "", "none"


def cmd_context(ctx: Context, args) -> int:
    """Deliver a bounded context pack to the session Agent and record what left (Soul §4).

    Only public and internal sources are delivered; sensitive ones need the researcher's own
    terminal confirmation; private and unrecognised labels are excluded. A whole card or a whole
    section (`card#heading`) is delivered or excluded, never cut mid-text. Observation and citation stay unknown, and so
    does egress when the destination service cannot be named. The session Agent's own direct
    reads of the repository do not pass through here and are not covered by this receipt."""
    service, service_source = _session_service(args)
    reader = Reader(ctx.boundary(), ctx.lang, claimed=service)  # who asks is told by the client's own marker; --service only narrows it
    data = build_context_pack(ctx.boundary(), ctx.ledger, ctx.root, ctx.config, ctx.runtime_scope, args.target,
                              service=service, service_source=service_source, surface="cli:ros context", delivery="ros_context:stdout", masked=None if reader.whole else reader.scrub)
    data["excluded"], kept = reader.excluded(data["excluded"], {ctx.boundary().snapshot.resolve(args.target)[0]: args.target})
    footer = "\n\n" + t(ctx.lang, "context.footer", delivered=len(data["delivered"]), excluded=len(data["excluded"]),
                         truncated=t(ctx.lang, "context.capacity", n=data["dropped"]) if data["dropped"] else "") + \
        excluded_notes(ctx.lang, kept) + t(ctx.lang, "context.hidden", n=len(data["excluded"]) - len(kept)) * (len(data["excluded"]) > len(kept)) + pack_notes(ctx.lang, data["delivered"]) + t(ctx.lang, "context.masked") * data["masked"] + \
        t(ctx.lang, "context.receipt", receipt=data["receipt_id"], service=service or t(ctx.lang, "context.no_service"))
    return emit(args, {key: value for key, value in data.items() if key not in ("dropped", "masked", "sent")}, data["pack"] + footer)


def cmd_map(ctx: Context, args) -> int:
    """Draw the time map from the records as they stand and open it. Read-only: no boundary runs and no record is written."""
    from researchos_adapters.time_map import drawn_map
    with drawn_map(ctx.root, ctx.config, ctx.ledger, args.target, today=ctx.today, show=not args.no_open) as (data, text):
        return emit(args, data, text)


def _session_state(ctx: Context, session_id: str) -> str:
    row = ctx.ledger.sessions().get(session_id)
    return "none" if row is None else "ended" if row["ended"] else "open"


def cmd_run(ctx: Context, args) -> int:
    """Hand one bounded task to a provider or a copy packet. The executor receives context only via
    the context builder, its output enters only as candidates, and every step lands on the Run and
    Observation axes of the one run-state owner (Kernel §2.1). Nothing is admitted here."""
    from researchos_adapters.provider_adapter import ExecutionRequest, ProviderAdapterError, parse_executor_ref
    from researchos_adapters.dispatch import launched_nothing, provider_for, run_ledger, run_lifecycle, run_record  # frozen: only run/collect load it (S3a)
    try:
        kind, provider_id = parse_executor_ref(args.executor)
    except ProviderAdapterError:
        raise SystemExit("--executor must be provider:<id> or copy_packet")
    if kind not in {"provider", "copy_packet"}:
        raise SystemExit("the session Agent runs `ros context` and `ros propose` itself; `ros run` is for provider:<id> or copy_packet")
    if kind == "provider" and ctx.runtime_scope != "private":
        raise SystemExit(t(ctx.lang, "run.copy_only"))
    session = _session_for(ctx, args.target, args.session)  # run_requires_session
    if exhausted(*_session_account(ctx, session)):
        raise SystemExit(t(ctx.lang, "budget.stopped", session=session))  # CC-10: a stopped episode dispatches nothing
    adapter = provider_for(ctx.config, ctx.runtime_scope, provider_id) if kind == "provider" else None
    if kind == "provider" and adapter is None:
        raise SystemExit(f"provider:{provider_id} is not dispatchable from ros in this version")
    run_id = f"ros-run-{uuid.uuid4().hex[:12]}"
    task_id = "task:" + hashlib.sha256(f"ros-run:{args.task}:{args.target}".encode("utf-8")).hexdigest()
    # A copy packet is a local file; where it goes next is unknown, so its egress stays unknown (Soul §4).
    service = args.executor if kind == "provider" else ""
    reader = Reader(ctx.boundary(), ctx.lang, whole=False, service=service)
    context = build_context_pack(ctx.boundary(), ctx.ledger, ctx.root, ctx.config, ctx.runtime_scope, args.target, service=service, service_source="executor" if service else "none",
                                 surface=f"cli:ros run {args.executor}", delivery=f"ros_run:{args.executor}",
                                 destination=args.executor, run_id=run_id, task_id=task_id, episode_id=session, masked=reader.scrub)
    prompt = t(ctx.lang, "run.prompt", target=args.target, instruction=args.instruction or t(ctx.lang, "run.default")) \
        + "\n\n" + context["pack"]
    ledger = run_ledger(ctx.root, ctx.config, ctx.runtime_scope)
    if ledger is not None:
        ledger.reserve(run_record(run_id, "submitted", task_id))
    with ctx.ledger.lock():
        decision = ctx.ledger.decision("compose", read_set=context["delivered"], episode_id=session, detail={
            "action": "run_dispatched", "task": args.task, "target": args.target, "executor": args.executor,
            "run_id": run_id, "task_id": task_id, "context_receipt_id": context["receipt_id"], "sent": context["sent"]})
    if kind == "copy_packet":
        packet = ctx.runtime_dir / "packets" / f"{run_id}.md"
        atomic_write_text(packet, prompt)
        if ledger is not None:
            ledger.claim_dispatch(run_id)  # the packet has left this process: running, effects unknown
        data = {"run_id": run_id, "executor": args.executor, "packet": str(packet), "next": f"ros collect {run_id}",
                "lifecycle": run_lifecycle("open", "running", "delivery_unknown", "none", "unproposed", "unknown")}
        return emit(args, data, t(ctx.lang, "run.packet", path=packet, run=run_id) + excluded_notes(ctx.lang, [row for row in context["excluded"] if reader.ref(row["ref"])]))
    if ledger is not None and not ledger.claim_dispatch(run_id):
        raise SystemExit(f"{run_id} was already dispatched; it is reconciled, never sent twice")
    try:
        execution = adapter.execute(ExecutionRequest(
            prompt=prompt, timeout=int(ctx.config.get("run_timeout", 600)), work_session_id=session, run_id=run_id))
        error = "" if execution.ok else (execution.error_type or "provider_failed")
    except ProviderAdapterError as exc:
        error = exc.code
    except KeyboardInterrupt:
        error = "provider_interrupted"  # launched work may have happened; never silently retry it
    except Exception as exc:  # noqa: BLE001 - any backend failure is recorded, never left running
        error = f"provider_exception:{type(exc).__name__}"
    if error:
        # A failure before launch sent nothing and may be retried; otherwise what the backend did is unknown.
        effects = "none" if launched_nothing(error) else "unknown"
        if ledger is not None:
            ledger.observe(run_record(run_id, "failed", task_id, side_effects=effects))
        with ctx.ledger.lock():
            ctx.ledger.attempt(decision["id"], "failed", [], detail={"executor": args.executor, "run_id": run_id,
                                                                   "error": error, "side_effects": effects})
        data = {"run_id": run_id, "executor": args.executor, "error": error,
                "lifecycle": run_lifecycle("open", "failed", "fresh", "none", "unproposed", effects)}
        emit(args, data, t(ctx.lang, "run.failed", run=run_id, error=error))
        return 1
    return _finish_run(ctx, args, run_id, execution.stdout, decision, ledger, final_if_invalid=True)


def _finish_run(ctx: Context, args, run_id: str, output: str, decision: dict, ledger, *, final_if_invalid: bool) -> int:
    """A returned output is a result, not a change: judgment drafts become candidates through the same
    path as the session Agent's, all or none; anything else is an invalid result, recorded as such."""
    from researchos_adapters.dispatch import run_lifecycle, run_record
    detail = decision["payload"]["detail"]
    executor, target, task_id = detail["executor"], detail["target"], detail.get("task_id", "")
    try:
        created = _propose_judgments(ctx, output, run_id, target, executor=executor, run_id=run_id,
                                     session_id=decision.get("episode_id", ""), sent=detail.get("sent", {}))
        result, problem = "writeback", ""
    except SystemExit as exc:
        created, result, problem = [], "invalid", str(exc)
    final = bool(created) or final_if_invalid
    if ledger is not None and final:
        # Returned is not harmless: what the executor did besides answering is not ours to certify.
        ledger.observe(run_record(run_id, "completed", task_id, side_effects="unknown"))
    with ctx.ledger.lock():
        ctx.ledger.attempt(decision["id"], "returned" if created else "invalid", created,
                           detail={"executor": executor, "run_id": run_id, "problem": problem,
                                   "retryable": not final})
    session = _session_state(ctx, decision.get("episode_id", ""))
    if session == "none":
        session = "ended"  # its session record is gone: the run is tracked on its own, as after a session ends
    lifecycle = (run_lifecycle(session, "completed", "fresh", result, "proposed" if created else "unproposed", "unknown") if final
                 else run_lifecycle(session, "running", "delivery_unknown", "none", "unproposed", "unknown"))  # unreadable answer: stays open
    data = {"run_id": run_id, "executor": executor, "candidates": created, "result": result, "problem": problem,
            "lifecycle": lifecycle}
    lines = [t(ctx.lang, "run.done", run=run_id, n=len(created))] + [f"  ros admit {cid}" for cid in created]
    if problem:
        lines.append("  ! " + problem)
    emit(args, data, "\n".join(lines))
    return 0 if created else 1


def cmd_collect(ctx: Context, args) -> int:
    """Bring a copy packet's answer back: only a run this machine dispatched as a copy packet, and
    only until one usable answer has been collected. The label records the route, not who wrote it.
    ``--abandon`` also applies to unresolved provider runs: the researcher states that this run's
    observation stays unknown. That is recorded as the unknown it is (CC-11), not as a result, and
    the episode may then close — a run nobody will collect must not block completion forever."""
    from researchos_adapters.dispatch import run_ledger
    if bool(args.abandon) == bool(args.file):
        raise SystemExit("give either --file <answer> or --abandon --reason <why>")
    with ctx.ledger.lock():
        runs, _ = ctx.ledger.dispatches()
    decision = runs.get(args.run_id)
    if not decision:
        kind = "run" if args.abandon else "copy-packet run"
        raise SystemExit(f"no {kind} {args.run_id} was dispatched here; use the vault (--root) whose `ros run` started it")
    if not args.abandon and decision["payload"]["detail"].get("executor") != "copy_packet":
        raise SystemExit(f"no copy-packet run {args.run_id} was dispatched here; use the vault (--root) whose `ros run` wrote the packet")
    # Giving up is possible for as long as the run's observation is unknown; collecting an answer
    # only for as long as none has been collected.
    if args.run_id not in (ctx.ledger.unresolved_runs("") if args.abandon else ctx.ledger.open_runs()):
        raise SystemExit(f"{args.run_id} was already {'resolved' if args.abandon else 'collected'}")
    ledger = run_ledger(ctx.root, ctx.config, ctx.runtime_scope)
    if args.abandon:
        if not args.reason:
            raise SystemExit("--abandon needs --reason: the record must say why no answer will come")
        return _abandon_run(ctx, args, decision, ledger)
    return _finish_run(ctx, args, args.run_id, Path(args.file).read_text(encoding="utf-8"), decision, ledger, final_if_invalid=False)


def _abandon_run(ctx: Context, args, decision: dict, ledger) -> int:
    """The researcher gives up on a dispatched run. What the executor did stays unknown and is written
    down as unknown; the run stops being an open question for the kernel."""
    from researchos_adapters.dispatch import run_record
    detail = decision["payload"]["detail"]
    if ledger is not None:
        ledger.observe(run_record(args.run_id, "interrupted", detail.get("task_id", ""), side_effects="unknown"))
    with ctx.ledger.lock():
        ctx.ledger.attempt(decision["id"], "abandoned", [],
                           detail={"executor": detail.get("executor", ""), "run_id": args.run_id,
                                   "reason": args.reason, "side_effects": "unknown", "retryable": False})
    data = {"run_id": args.run_id, "result": "abandoned", "reason": args.reason, "side_effects": "unknown"}
    return emit(args, data, t(ctx.lang, "run.abandoned", run=args.run_id, reason=args.reason))


def cmd_rules(ctx: Context, args) -> int:
    result = ctx.boundary()
    rules, problems = load_rules(ctx.root, ctx.runtime_scope, ROOT, result.kept)
    counts = {}
    for issue_id, state in result.states["issues"].items():
        if state["status"] in OPEN_STATUSES:
            rule_id = result.requirements.get(issue_id, {}).get("rule_id", "?")
            counts[rule_id] = counts.get(rule_id, 0) + 1
    lines = [t(ctx.lang, "rules.row", id=r["id"], version=r["version"], family=r["family"], executor=r["executor"],
               resolver=r["resolver"], open=counts.get(r["id"], 0)) for r in rules.values()]
    all_problems = problems + result.problems + [row["text"] for row in portfolio_problems(ctx.root, ctx.config,
                                                                                            result.snapshot.commitments)]
    if args.check:
        heading = t(ctx.lang, "rules.problems", n=len(all_problems))
        lines += ["", heading if all_problems else heading.rstrip(":：")] + [f"  · {p}" for p in all_problems]
    data = {"rules": list(rules), "open_by_rule": counts, "problems": all_problems}
    emit(args, data, "\n".join(lines))
    return 1 if args.check and problems else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="ros", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--today", type=date.fromisoformat, default=None, help=argparse.SUPPRESS)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--lang", choices=["zh-CN", "en"], default="")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    common.add_argument("--lang", choices=["zh-CN", "en"], default=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=True)

    def command(name: str) -> argparse.ArgumentParser:
        return sub.add_parser(name, parents=[common])  # every command also takes --json and --lang

    service_help = "the client this session Agent runs in (e.g. codex); recorded on the session"
    p = command("today")
    p.add_argument("--for", dest="for_commitment")
    p.add_argument("--all", action="store_true")
    p.add_argument("--service", default="", help=service_help)
    p = command("close")
    p.add_argument("--session")
    p.add_argument("--for", dest="for_commitment")
    p.add_argument("--all", action="store_true", help="also print the scope line when nothing in it needs you")
    p.add_argument("--service", default="", help=service_help)
    p = command("propose")
    p.add_argument("kind", choices=["judgment", "episode-close", "rule"])
    p.add_argument("--file")
    p.add_argument("--target", default="")
    p.add_argument("--reason")
    p.add_argument("--executor", default="session_agent", help="session_agent (default) or script")
    p.add_argument("--session", default="", help="the open session this draft belongs to")
    p = command("run")
    p.add_argument("task", choices=["judgment"])
    p.add_argument("--target", required=True)
    p.add_argument("--executor", required=True, help="provider:<id> or copy_packet")
    p.add_argument("--instruction", default="", help="what the executor should examine")
    p.add_argument("--session", default="", help="the open session this run belongs to")
    p = command("collect")
    p.add_argument("run_id")
    p.add_argument("--file")
    p.add_argument("--abandon", action="store_true", help="give up on this run; its observation stays unknown")
    p.add_argument("--reason", default="")
    p = command("admit")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("candidate", nargs="?")
    group.add_argument("--confirm")
    group.add_argument("--reconfirm")
    group.add_argument("--reconfirm-source", dest="reconfirm_source", metavar="SOURCE[,SOURCE]")
    group.add_argument("--history", metavar="JUDGMENT", help="keep a judgment only as history: its basis is no longer re-checked")
    group.add_argument("--card", help="run the ticked items of a review card (ros recheck --card) after one answer")
    p.add_argument("--said", default="", help="with a judgment candidate: the researcher's own words the agent relays, kept in the ledger as said; they confirm nothing")
    p.add_argument("--except", dest="except_ids", default="", help="with --reconfirm-source: judgment ids to leave")
    p.add_argument("--commit", action="store_true", help="make one small Git commit of the written file")
    group.add_argument("--rollback", metavar="TRANSACTION", help="undo one admitted write by its staging transaction")
    p = command("decide")
    p.add_argument("requirement", nargs="+", help="one id; several ids only with confirm, asked once")
    p.add_argument("action", choices=["defer", "cancel", "reopen", "confirm"])
    p.add_argument("--until")
    p.add_argument("--reason")
    p = command("state")
    p.add_argument("commitment", nargs="?")
    p.add_argument("--cards", choices=["paper", "project", "person", "talk"], help="list the cards of one kind instead")
    p = command("context")
    p.add_argument("target")
    p.add_argument("--service", default="", help="the service the session Agent runs on (recorded as egress)")
    p = command("map")
    p.add_argument("target", nargs="?", default="", help="a judgment id, a card or commitment:<id>; without it, the overview")
    p.add_argument("--no-open", action="store_true", help="write the page without opening the browser")
    p = command("recheck").add_mutually_exclusive_group()
    p.add_argument("sheet", nargs="?", default="", help="<card>#<comparison sheet>: compare the settings its two sides ran with")
    p.add_argument("--card", nargs="?", const="auto", default="", help="write a Markdown review card to tick (default: the runtime directory)")
    p.add_argument("--all", action="store_true", help="also list judgments that belong to no active research")
    p = command("rules")
    p.add_argument("--check", action="store_true")
    p = command("receipt")
    p.add_argument("receipt_id")
    p = command("answer")
    p.add_argument("question")
    p.add_argument("option", choices=["satisfied", "unsatisfied", "narrow", "cancel", "defer"])
    p.add_argument("--until", default="")
    p.add_argument("--trigger", default="")
    p.add_argument("--reason", default="")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if not (root / "config" / "ros.json").is_file():
        # Before a config there is no language setting; English unless --lang says otherwise.
        lang = language(args.lang or "en")
        hint = t(lang, "root.missing.demo") if (ROOT / "examples" / "scheduler-demo").is_dir() else ""
        print(t(lang, "root.missing", root=root) + hint, file=sys.stderr)
        return 2
    ctx = Context(root, args.today or date.today(), args.lang)
    if ctx.runtime_scope == "public_starter" and (getattr(args, "card", "") or getattr(args, "reconfirm_source", "")):
        raise SystemExit("the public starter is copy-only: reconfirm each judgment with ros admit --reconfirm <id>")
    handler = {"today": cmd_today, "close": cmd_close, "propose": cmd_propose, "admit": cmd_admit,
               "decide": cmd_decide, "state": cmd_state, "context": cmd_context, "map": cmd_map, "rules": cmd_rules,
               "run": cmd_run, "collect": cmd_collect,
               "receipt": cmd_receipt, "answer": cmd_answer, "recheck": cmd_recheck}[args.command]
    ctx.ledger.refuse_incomplete()  # collect, propose rule and admit --rollback append before any boundary would look
    return handler(ctx, args)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except IncompleteLedger as error:
        raise SystemExit(str(error)) from None
