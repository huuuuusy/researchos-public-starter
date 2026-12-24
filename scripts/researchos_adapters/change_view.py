"""What changed, shown rather than announced: in the graph since the last boundary (``ros today``),
in a session when it closes (``ros close``), and in a judgment's basis since it was pinned (``ros recheck``).

For the basis, the kernel groups the judgments by changed source (``rules.basis_groups``). This adapter keeps the
text each basis was pinned against, reads what a pin saw (the kept text, else a Git revision whose
text hashes to it), renders the groups for ``ros recheck``, and picks the judgments that
``ros admit --reconfirm-source`` reconfirms through the ordinary admission path. Before 12-01, 45 of
104 changed pins matched no commit, so a change could only be announced, not shown.
"""

from __future__ import annotations

import difflib
import re
import shlex
import subprocess
from collections import Counter

from researchos_kernel.judgments import strip_judgments, without_judgments
from researchos_kernel.ledger import OPEN_STATUSES, digest
from researchos_kernel.messages import MESSAGES, language, t, unknowns_line
from researchos_kernel.rules import PURPOSE_VERSION, _basis_rows, basis_groups, judgment_status, open_premises, relayed_only
from researchos_kernel.triage import DEADLINE_SOON_DAYS

from .markdown_repo import _strip_relations, commitment_basis_text, parse_portfolio, section_text, sha256_text


def planned_diff(root, relative: str, new_text: str) -> tuple:
    """(the file as it is now, the unified diff to ``new_text``)."""
    before = (root / relative).read_text(encoding="utf-8") if (root / relative).is_file() else ""
    return before, "".join(difflib.unified_diff(before.splitlines(keepends=True), new_text.splitlines(keepends=True),
                                                fromfile=f"a/{relative}", tofile=f"b/{relative}"))


def undo_lines(lang: str, writes: list) -> str:
    """The receipt of each write of one answer, last first: two writes to one file are undone in that order."""
    rows = [t(lang, "admit.receipt_of", id=ident, transaction=transaction) for ident, transaction in reversed(writes) if transaction]
    return "\n" + "\n".join([t(lang, "admit.receipts"), *rows]) if rows else ""


def keep_texts(ledger, snapshot, judgments) -> int:
    """Keep the text behind each basis pinned to its current version; returns how many were new."""
    texts = {}
    for judgment in judgments:
        for _, ref, version, state in _basis_rows(snapshot, judgment):
            if state == "current" and version not in texts and (text := snapshot.text_of(ref)) is not None \
                    and sha256_text(text) == version:  # a file that moved on since the scan is not kept under the old version
                texts[version] = (ref, text)
    return ledger.keep_basis_texts(texts) if texts else 0


def pinned_text(root, snapshot, ref: str, pins: list, kept: dict) -> tuple:
    """(text, "kept" | "git") of ``ref`` as one of ``pins`` saw it, or ("", "") when neither has it."""
    pins = [pin for pin in pins if pin]
    # a commitment is shown as a basis reads it now, without fact fields, whichever version its pin was taken under
    as_basis = commitment_basis_text if ref.startswith("commitment:") else without_judgments
    for version, row in kept.items():
        if pins and row.get("ref") == ref and any(version.startswith(pin) for pin in pins):
            return as_basis(row.get("text", "")), "kept"
    if not pins:
        return "", ""
    if ref.startswith("commitment:"):
        path, key = snapshot.portfolio_path, ref.split(":", 1)[1]

        def read(full: str, _strip):
            commitment = parse_portfolio(full).get(key)
            if not commitment:
                return None
            start, end = commitment.span
            return re.sub(r"^- judgments:.*\n?", "", strip_judgments(full[start:end]), flags=re.MULTILINE).strip()
    else:
        path, _, key = ref.partition("#")

        def read(full: str, strip):
            return section_text(full, key, strip) if key else _strip_relations(strip(full))
    try:
        revisions = subprocess.run(["git", "-C", str(root), "log", "--format=%H", "-n", "80", "--", path],
                                   capture_output=True, text=True, timeout=30).stdout.split()
        for revision in revisions:
            shown = subprocess.run(["git", "-C", str(root), "show", f"{revision}:{path}"],
                                   capture_output=True, text=True, timeout=30)
            for strip in (without_judgments, strip_judgments) if shown.returncode == 0 else ():  # as pinned now, or before 12-23
                text = read(shown.stdout, strip)
                if text is not None and any(sha256_text(each).startswith(pin) for each in (text, as_basis(text)) for pin in pins):
                    return as_basis(text), "git"
    except (OSError, subprocess.SubprocessError):
        pass  # no Git here (a copied starter): the change can only be read as it stands now
    return "", ""


def open_groups(result, ledger) -> dict:
    """``basis_groups`` limited to judgments whose basis re-check is still open: one the researcher
    retired (``ros decide <id> cancel``, for a judgment kept only as history) is not asked again."""
    registry = ledger.requirements()
    still = {registry[issue]["binding"].split(":", 1)[1] for issue, state in result.states["issues"].items()
             if state.get("status") in OPEN_STATUSES and registry.get(issue, {}).get("rule_id") == "basis_recheck"
             and str(registry[issue].get("binding", "")).startswith("judgment:")}
    groups = {ref: [(j, stale) for j, stale in rows if j.id in still] for ref, rows in basis_groups(result.snapshot).items()}
    return {ref: rows for ref, rows in groups.items() if rows}


def counts(result, ledger) -> dict:
    groups = open_groups(result, ledger)
    return {"groups": len(groups), "judgments": len({j.id for rows in groups.values() for j, _ in rows})}


def pin_groups(root, snapshot, ref: str, rows: list, kept: dict) -> list:
    """The judgments on one changed source, split by what each one's own pin saw: [{pins, old, source, changed,
    blank_only, rows}]. Two pins on one source are two diffs; one old text must not stand in for both."""
    found: dict = {}
    for judgment, stale in rows:
        pins = [basis.version for basis in judgment.basis if basis.version and snapshot.resolve(basis.ref)[0] == ref]
        old, source = pinned_text(root, snapshot, ref, pins, kept)
        group = found.setdefault((source, old), {"pins": [], "old": old, "source": source, "rows": []})
        group["pins"] += [pin[:8] for pin in pins if pin[:8] not in group["pins"]]
        group["rows"].append((judgment, stale))
    now = snapshot.text_of(ref) or ""
    for group in found.values():
        group["changed"] = [line for line in difflib.unified_diff(group["old"].splitlines(), now.splitlines(), lineterm="", n=0)
                            if line[:1] in "+-" and not line.startswith(("+++", "---"))] if group["source"] else []
        # Only line-end spaces and blank lines at the end: indentation and blank lines inside can change meaning
        # (code, nested lists, paragraphs), so those changes are shown and not pre-ticked.
        group["blank_only"] = bool(group["source"]) and _trimmed(group["old"]) == _trimmed(now)
    return list(found.values())


def _trimmed(text: str) -> list:
    return [line.rstrip() for line in text.rstrip().splitlines()]


def recheck_view(root, result, ledger, lang: str, copy_only: bool = False) -> tuple:
    """(data, text) for `ros recheck`: each changed source, what changed since a pin, the judgments on it.
    The copy-only public starter reconfirms one judgment at a time, so its hints name `--reconfirm <id>`."""
    snapshot, kept, groups = result.snapshot, ledger.basis_texts(), open_groups(result, ledger)
    # A basis that no longer resolves opens no group; it is named here so it does not vanish (R11 Q1-04).
    lost = sorted(j.id for j in snapshot.judgments.values() if judgment_status(snapshot, j) == "unresolved")
    footer = [t(lang, "recheck.lost", n=len(lost), ids=", ".join(lost))] if lost else []
    if not groups:
        return {"groups": [], "judgments": 0, "unresolved": lost}, "\n".join([t(lang, "recheck.none")] + footer)
    total, sep = counts(result, ledger), ", " if lang == "en" else "、"
    lines, data = [t(lang, "recheck.header", n=total["judgments"], groups=total["groups"]), ""], []
    for ref, rows in groups.items():
        subgroups = pin_groups(root, snapshot, ref, rows, kept)
        title = snapshot.title_of(ref if ref.startswith("commitment:") else ref.partition("#")[0])
        lines.append(t(lang, "recheck.group", title=title, ref=ref, n=len(rows)))
        for sub in subgroups:
            if len(subgroups) > 1:
                lines.append(t(lang, "card.pin_since", pins=sep.join(sub["pins"])))
            if sub["source"]:
                lines.append(t(lang, "recheck.diff", source=t(lang, f"recheck.source.{sub['source']}")))
                lines += ["    " + line[:160] for line in sub["changed"][:12]]
                lines += [t(lang, "recheck.more", n=len(sub["changed"]) - 12)] * (len(sub["changed"]) > 12)
            else:
                lines.append(t(lang, "recheck.nodiff"))
            for judgment, stale in sub["rows"]:
                conclusion = judgment.conclusion if len(judgment.conclusion) <= 60 else judgment.conclusion[:60] + "…"
                others = [other for other in stale if other != ref]
                lines.append(t(lang, "recheck.judgment", id=judgment.id, conclusion=conclusion)
                             + (t(lang, "recheck.other_basis" + "_copy" * copy_only, others=sep.join(others)) if others else ""))
                lines += [t(lang, "recheck.unresolved", ref=basis.ref) for basis, _, _, state in _basis_rows(snapshot, judgment)
                          if state == "unresolved"]
                lines += ["    " + t(lang, "basis.premise_waiting", id=later) for later in _waiting_on(snapshot, judgment)]
        lines.append(t(lang, "recheck.command_copy" if copy_only else "recheck.command", ref=ref))
        if "#" not in ref and not ref.startswith("commitment:"):
            lines.append(t(lang, "recheck.section_hint", ref=ref))
        lines.append("")
        first = subgroups[0]
        data.append({"source": ref, "title": title, "diff_from": first["source"], "changed_lines": first["changed"],
                     "subgroups": [{"pins": sub["pins"], "diff_from": sub["source"], "changed_lines": sub["changed"],
                                    "judgments": [j.id for j, _ in sub["rows"]]} for sub in subgroups],
                     "judgments": [{"id": j.id, "other_changed_sources": [o for o in stale if o != ref],
                                    "waiting": _waiting_on(snapshot, j)} for j, stale in rows]})
    return {"groups": data, "judgments": total["judgments"], "unresolved": lost}, "\n".join(lines + footer).rstrip()


def _waiting_on(snapshot, judgment) -> list:
    """Ids of the judgments that name this one as a premise (probe B, 12-13): they wait on it, and each needs its own reconfirmation once it is settled."""
    return sorted(j.id for j in snapshot.judgments.values() if not j.historical and any(
        snapshot.resolve(basis.ref)[0] == f"judgment:{judgment.id}" for basis in j.basis))


# The labels of a commitment that a hand edit tends to change together: one line and one confirm per commitment
# when more than one of them waits (D.1, v1.8 K3); `question` is prose and keeps its own line.
MERGED_FIELDS = ("priority", "responsibility", "state")
CARD_ITEM = re.compile(r"^- \[([ xX])\] (.+?) `([^`]+)`")
CARD_MARKER = re.compile(r"<!--ros (b=\S* v=\S*)-->")
CARD_ACTIONS = {"重新确认": "reconfirm", "reconfirm": "reconfirm", "作历史": "history", "history": "history",
                "准入": "admit", "admit": "admit", "确认并重新确认": "confirm_reconfirm",
                "confirm and reconfirm": "confirm_reconfirm"}


def card_marker(snapshot, judgment) -> str:
    """The block and the versions of its basis as a card shows them: what a ticked item is checked against when it runs."""
    return f"b={judgment.block_hash[:8]} v={','.join(version[:8] for _, _, version, _ in _basis_rows(snapshot, judgment))}"


def recheck_card(root, result, ledger, lang: str, today: str) -> str:
    """A Markdown card of every judgment whose basis re-check is open: what changed in each source since each
    judgment's own pin, one tick box per judgment. The researcher ticks or changes the action; `ros admit --card`
    runs the ticked ones after one confirmation at their terminal (one question per judgment, as bare ids, could not
    be followed). Each item ends with a marker of the block and basis versions it was made at, so an item whose
    source has moved on since is not run. A judgment whose own pinned text differs from the current text by
    whitespace only is pre-ticked to reconfirm; one whose block was never confirmed reads "confirm and reconfirm"."""
    snapshot, kept, groups = result.snapshot, ledger.basis_texts(), open_groups(result, ledger)
    lines = [t(lang, "card.title", date=today), "", t(lang, "card.howto", root=shlex.quote(str(root))), ""]
    colon, sep = (": ", ", ") if lang == "en" else ("：", "、")
    accepted = {jid: result.states["admitted_judgments"].get(jid, set()) | result.states.get("confirmed_judgments", {}).get(jid, set())
                for jid in snapshot.judgments}
    first = {}
    for number, (ref, rows) in enumerate(groups.items(), 1):
        title = snapshot.title_of(ref if ref.startswith("commitment:") else ref.partition("#")[0])
        lines += [f"## {number}. {title}", "", f"`{ref}`", ""]
        subgroups = pin_groups(root, snapshot, ref, rows, kept)
        for sub in subgroups:
            if len(subgroups) > 1:
                lines += [t(lang, "card.pin_since", pins=sep.join(sub["pins"])), ""]
            if not sub["source"]:
                lines += [t(lang, "recheck.nodiff").strip(), ""]
            elif sub["blank_only"]:
                lines += [t(lang, "card.blank_only"), ""]
            else:
                changed = sub["changed"]
                lines += [t(lang, "card.changed"), "", "```diff", *[line[:200] for line in changed[:20]],
                          *([t(lang, "recheck.more", n=len(changed) - 20).strip()] if len(changed) > 20 else []), "```", ""]
            for judgment, stale in sub["rows"]:
                if judgment.id in first:
                    lines.append(t(lang, "card.seen", id=judgment.id, n=first[judgment.id]))
                    continue
                first[judgment.id] = number
                others = [other for other in stale if other != ref]
                unresolved = [basis.ref for basis, _, _, state in _basis_rows(snapshot, judgment) if state == "unresolved"]
                confirmed = judgment.block_hash in accepted[judgment.id] and not relayed_only(judgment, result.states)
                tick = "x" if sub["blank_only"] and confirmed and not others and not unresolved else " "
                conclusion = judgment.conclusion if len(judgment.conclusion) <= 120 else judgment.conclusion[:120] + "…"
                action = t(lang, "card.act.reconfirm" if confirmed else "card.act.confirm_reconfirm")
                lines.append(f"- [{tick}] {action} `{judgment.id}`{colon}{conclusion} <!--ros {card_marker(snapshot, judgment)}-->")
                lines += [t(lang, "card.also_changed", others=sep.join(others))] * bool(others)
                lines += [t(lang, "card.unresolved", ref=ref_) for ref_ in unresolved]
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def card_items(text: str) -> list:
    """(action, id, marker) for each ticked line of a review card, in order; unticked and unknown lines are ignored.
    ``marker`` is what the card recorded of the block and its basis versions ("" on an old card)."""
    items = []
    for line in text.splitlines():
        match = CARD_ITEM.match(line.strip())
        if match and match.group(1) in "xX" and match.group(2) in CARD_ACTIONS:
            marker = CARD_MARKER.search(line)
            items.append((CARD_ACTIONS[match.group(2)], match.group(3), marker.group(1) if marker else ""))
    return items


def reconfirm_by_source(result, ledger, named: str, except_ids: str, reconfirm, lang: str) -> tuple:
    """Reconfirm, through ``reconfirm(judgment_id)``, each judgment whose changed sources are all among
    ``named`` (comma-separated): the researcher has looked at each of them and says the judgments hold.
    A refusal of one (edited since, unwritable) leaves it as it was; ``reconfirm`` returns its write's transaction
    id. Returns (data, text)."""
    snapshot = result.snapshot
    sources = {snapshot.resolve(part)[0] or part for part in re.split(r"\s*[,，]\s*", named) if part}
    groups = open_groups(result, ledger)
    rows = {judgment.id: stale for source in sources for judgment, stale in groups.get(source, [])}
    excluded = {part for part in re.split(r"[\s,，、]+", except_ids or "") if part}
    todo = sorted(jid for jid, stale in rows.items() if set(stale) <= sources and jid not in excluded)
    done, writes, skipped = [], [], sorted(jid for jid in rows if jid not in todo)
    for judgment_id in todo:
        try:
            writes.append((judgment_id, reconfirm(judgment_id)))
            done.append(judgment_id)
        except SystemExit:
            skipped.append(judgment_id)
    ref = "、".join(sorted(sources))
    text = (t(lang, "admit.source_done", ref=ref, n=len(done), ids=", ".join(done)) if done
            else t(lang, "admit.source_none", ref=ref))
    if skipped:
        text += "\n" + t(lang, "admit.source_skipped", ids=", ".join(skipped))
    return {"source": ref, "reconfirmed": done, "skipped": skipped, "transactions": dict(writes)}, text + undo_lines(lang, writes)


def change_rows(changed: dict, snapshot) -> list:
    """Describe observed membership/version changes, not a body diff or an approval."""
    return [{"ref": ref, "title": snapshot.title_of(ref), "change": change}
            for change in ("added", "modified", "removed") for ref in sorted(changed[change])]


def boundary_change_details(result) -> dict:
    rows = change_rows(result.changed, result.snapshot)
    source_commitments = {}
    for cid, commitment in result.snapshot.commitments.items():
        ref, _ = result.snapshot.resolve(commitment.get("source_path"))
        if ref:
            source_commitments.setdefault(ref, set()).add(cid)
    for row in rows:
        # Current related requirements are not necessarily CAUSED by this boundary's change.
        row["related_requirements"] = [
            {"issue_id": issue, "summary": finding.summary, "status": state["status"]}
            for issue, finding in sorted(result.findings.items())
            if (row["ref"] in finding.read_set or
                row["ref"] == f"commitment:{finding.commitment_id}" or
                finding.commitment_id in source_commitments.get(row["ref"], set()))
            and (state := result.states["issues"].get(issue, {})).get("status") in OPEN_STATUSES]
    return {"baseline": "previous_boundary", "scope": "observed_graph", "items": rows}


def render_changes(lang: str, rows: list, related: bool = True) -> list:
    lines = []
    for row in rows:
        label = row["ref"] if row["title"] == row["ref"] else (row["title"] + ("（{}）", " ({})")[lang == "en"].format(row["ref"]))
        lines.append("  · " + t(lang, "change.row", change=t(lang, 'change.' + row['change']), label=label))
        lines += ["      " + t(lang, "change.related", id=req["issue_id"][:10],
                              status=req["status"], summary=req["summary"])
                  for req in (row.get("related_requirements", []) if related else [])]
    return lines


def render_close(lang: str, data: dict, budget_line: str, show_all: bool) -> str:
    """The text of `close`, from the same data its --json prints."""
    L = lang
    report, scope, coverage, details = data["completion"], data["scope"], data["coverage"], data["change_details"]
    listed, asked_held = report["unfinished"] + data["held"], {row["trigger"][7:] for row in data["held"] if row["trigger"].startswith("answer:")}
    lines = [t(L, "close.header", session=data["session_id"])] + \
        ["  ! " + t(L, "close.services", services=", ".join(data["services"]))] * (len(data.get("services", [])) > 1) + ["",
             t(L, "close.outcome", outcome=data["outcome"], label=t(L, "outcome." + data["outcome"]), unfinished=len(report["unfinished"]),
               held=len(data["held"]), listed=t(L, "close.outcome.listed") if listed else "")]
    # The scope line is for checking the report: with --all, or when something in it is not zero; --json always has it.
    if show_all or scope.get("cross_scope_keys") or coverage.get("coverage_unknown_in_scope") or coverage.get("coverage_unknown_unowned") \
            or coverage.get("evaluated_match_count") != coverage.get("in_scope_match_count") or report["out_of_scope_open"] or report["unowned_open"]:
        lines.append(t(L, "close.scope", node=scope.get("scope_node", "?"), members=scope.get("scope_member_count", "?"),
                       cross=len(scope.get("cross_scope_keys", [])), uncovered=coverage.get("coverage_unknown_in_scope", 0),
                       unowned=coverage.get("coverage_unknown_unowned", 0), evaluated=coverage.get("evaluated_match_count", 0),
                       domain=coverage.get("in_scope_match_count", 0), outside=report["out_of_scope_open"], undefined=report["unowned_open"]))
    lines += [unknowns_line(L, report)] * any(report.get("unknown_kinds", {}).values()) + [budget_line] * bool(data.get("budget_exhausted"))
    if data["note"]:
        lines.append("  ! " + data["note"])
    if report.get("next_episode"):
        lines.append("  » " + t(L, "close.next_episode", n=len(report["next_episode"])))
    lines += [f"  ⏸ [{row['short_id']}] {row['summary']} — " + (t(L, "trigger.date", date=row["trigger"][5:]) if row["trigger"].startswith("date:") else t(
        L, "close.held_question", id=row["trigger"][7:17]) if row["trigger"].startswith("answer:") else row["trigger"]) for row in data["held"]]
    lines += [f"  ? [{row['ask_id']}] {row['summary']} — {t(L, 'close.pending_question')}" for row in data["pending_questions"]
              if row["trigger"][7:] not in asked_held]  # a held question is listed once, above
    # Kernel §2.1: ending the session does not end its runs; each keeps its own tracking.
    lines += ["  ↻ " + t(L, "unknowns.run", run=run_id) for run_id in data["open_runs"]]
    lines += [f"  ○ [{row['short_id']}] {row['summary']}" for row in report["unfinished"][:10]]
    lines += ["  " + t(L, "close.more", n=len(report["unfinished"]) - 10)] * (len(report["unfinished"]) > 10)
    lines += ["", t(L, "close.changes")]
    if not details["baseline_available"]:
        lines.append("  ! " + data["note"])  # the note is why there is no baseline
    else:
        lines += render_changes(L, details["files"])
        lines += ["  · " + t(L, "close.commitment_removed", id=cid) for cid in details["removed_commitments"]]
        if not details["files"] and not details["removed_commitments"]:
            lines.append("  " + t(L, "none"))
    lines += ["", t(L, "close.facts", files=len(data["fact_files"]), fields=len(data["fact_fields"]))]
    for row in data["fact_fields"]:
        lines.append("  · " + t(L, "close.field", id=row["commitment_id"], field=row["field"],
                                 before=row["before"] if row["before"] != "" else t(L, "empty"),
                                 after=row["after"] if row["after"] != "" else t(L, "empty")))
    lines += ["", t(L, "close.judgments")]
    if not (data["judgment_changes"] or data["judgment_fields"] or data["judgment_paths"]):
        lines.append("  " + t(L, "none"))
    for row in data["judgment_changes"]:
        if row.get("admitted"):
            hint = t(L, "close.admitted") + (t(L, "close.relayed_confirmed" if row.get("confirmed_post_hoc") else "close.relayed") if row.get("relayed") else "")
        elif row.get("confirmed_post_hoc"):
            hint = t(L, "close.confirmed_post_hoc")
        elif row["change"] == "removed":
            hint = t(L, "close.removed")
        else:
            hint = f"ros admit --confirm {row['judgment_id']}"
        lines.append("  · " + t(L, "close.block", id=row["judgment_id"], change=t(L, f"change.{row['change']}"),
                                 conclusion=row.get("conclusion") and row["conclusion"] + " " or "", hint=hint))
    issue = lambda row: digest([f"field:{row['commitment_id']}#{row['field']}", PURPOSE_VERSION])[:10]
    merged = {}  # HJ-12: each its own confirmation, by the id _register_field_confirmations gave it
    asked = [row for row in data["judgment_fields"] if not row.get("answered")]
    for row in asked:
        merged.setdefault((row["commitment_id"], row["field"] in MERGED_FIELDS), []).append(row)
    for (cid, labels), rows in merged.items():
        if labels and len(rows) > 1:
            lines.append("  · " + t(L, "close.field.merged", id=cid, issues=" ".join(issue(row) for row in rows),
                                     changes=t(L, "field.sep").join(t(L, "field.change", field=row["field"], before=row["before"] or t(L, "empty"),
                                                                 after=row["after"] or t(L, "empty")) for row in rows)))
            continue
        lines += ["  · " + t(L, "close.field.confirm", id=row["commitment_id"], field=row["field"], issue=issue(row),
                             before=row["before"] or t(L, "empty"), after=row["after"] or t(L, "empty")) for row in rows]
    lines += ["  · " + t(L, "close.field", id=row["commitment_id"], field=row["field"], before=row["before"] or t(L, "empty"),
                         after=row["after"] or t(L, "empty")) + t(L, f"close.field.{row['answered']}")
              for row in data["judgment_fields"] if row.get("answered")]
    if len(asked) > 1:  # one answer for all of them at the researcher's terminal
        lines.append("  " + t(L, "close.field.batch", ids=" ".join(issue(row) for row in asked)))
    for ref in data["judgment_paths"]:
        lines.append("  · " + t(L, "close.path", path=ref))
    if data["declined_candidates"]:
        lines += ["", t(L, "close.declined")]
        lines += ["  · " + t(L, "close.declined_row", candidate=row["candidate_id"], how=row["how"], object=row["object_id"])
                  for row in data["declined_candidates"]]
    if data["pending_candidates"]:
        lines += ["", t(L, "close.pending")]
        lines += ["  · " + t(L, "close.pending_row", candidate=row["candidate_id"], target=row["target"])
                  for row in data["pending_candidates"]]
    if data["confirmed_candidates"]:
        lines += ["", t(L, "close.confirmed_by_hand")] + ["  · " + t(L, "close.confirmed_row", candidate=row["candidate_id"], judgment=row["judgment_id"]) for row in data["confirmed_candidates"]]
    lines += ["", t(L, "close.template")]
    return "\n".join(lines)


# -- propose / admit / decide ------------------------------------------------------------------

def earlier_text(lang: str, judgment, snapshot) -> str:
    """The conclusions of the judgments this one says it changes, to read next to it before answering."""
    return "".join("\n" + t(lang, "admit.earlier", id=item, conclusion=snapshot.judgments[item].conclusion) + "\n"
                   for item in judgment.changes[0] if item in snapshot.judgments)


def premise_text(result, config: dict, lang: str, today, judgment) -> str:
    """Which premises of a judgment are not established now. Said before it is written or confirmed; it stops
    nothing: writing a step that waits for its premise is the researcher's call."""
    found = open_premises(result.snapshot, config, {}, judgment, result.states, today)
    return "".join("\n" + t(lang, f"admit.{kind}", id=premise_id) + "\n"
                   for kind, _, premise_id in (code.partition(":") for _, code in found))


# -- the groups of `ros today` -------------------------------------------------------------
LEGEND_FROM = 3  # a way of handling shared by this many shown items is written once, at the end


def _rows(lang: str, group: dict) -> list:
    """The items of a group as shown. K3: a commitment's labels changed by hand are one row with one confirm."""
    labels = {digest([f"field:{group.get('commitment_id')}#{field}", PURPOSE_VERSION]): field for field in MERGED_FIELDS}
    merged = sorted((row for row in group["items"] if row["issue_id"] in labels), key=lambda row: labels[row["issue_id"]])
    if len(merged) < 2 or not group.get("commitment_id"):
        return group["items"]
    ids, fields = " ".join(row["short_id"] for row in merged), [labels[row["issue_id"]] for row in merged]
    summary = t(lang, "field.merged", commitment=group["commitment_id"], fields=t(lang, "field.sep").join(
        t(lang, "field.value", field=field, value=group[field]) if group.get(field) else field for field in fields))
    one = f"ros decide {t(lang, 'ph.requirement')} cancel --reason {t(lang, 'ph.reason')} / defer --until {t(lang, 'ph.date')}"
    return [{"short_id": ids, "summary": summary, "details": [], "merged": True, "options": [
        {"label": t(lang, "field.opt.confirm_all"), "action": f"ros decide {ids} confirm"},
        {"label": t(lang, "field.opt.one"), "action": one}]}] + [row for row in group["items"] if row not in merged]


def _kind(lang: str, row: dict) -> tuple:
    """The item's options with its own ids taken out: items that are handled the same way have the same kind."""
    def general(action: str) -> str:
        action = action.replace(row["short_id"], t(lang, "ph.requirement"))
        return re.sub(rf"(?<!\S){re.escape(row['judgment_id'])}(?!\S)", t(lang, "ph.judgment"), action) if row.get("judgment_id") else action
    return tuple((option["label"], general(option["action"])) for option in row["options"])


def option_legend(lang: str, groups: list) -> dict:
    """kind -> its number, for the ways of handling that repeat among the groups shown."""
    counts = Counter(_kind(lang, row) for group in groups for row in _rows(lang, group) if row["options"])
    return {kind: number for number, kind in enumerate((kind for kind, n in counts.items() if n >= LEGEND_FROM), 1)}


def render_legend(lang: str, legend: dict) -> list:
    if not legend:
        return []
    lines = [t(lang, "today.legend")]
    for kind, number in legend.items():
        lines += [f"  {f'({number})' if i == 0 else '   '} {chr(65 + i)} {label} → {action}" for i, (label, action) in enumerate(kind)]
    return lines + [""]


def _fill(lang: str, action: str, row: dict) -> str:
    if row.get("merged"):  # its second option names one of its ids, which the reader picks
        return action
    action = action.replace(t(lang, "ph.requirement"), row["short_id"])
    if row.get("due_date") and (row.get("due_days") or 0) > 0:  # a deferral must end after today
        action = action.replace(t(lang, "ph.due"), row["due_date"])
    return action


def _marker(lang: str, group: dict) -> str:
    """What sets a commitment apart in its region: a deadline within a week, why it waits on a decision,
    and a state other than mainline."""
    days, parts = group.get("deadline_days"), []
    if group.get("state", "mainline") not in {"mainline", ""}:  # a state the portfolio does not know is shown as written
        parts.append(t(lang, "today.state." + group["state"]) if "today.state." + group["state"] in MESSAGES[language(lang)] else group["state"])
    if days is not None and days <= DEADLINE_SOON_DAYS:
        parts.append(t(lang, "today.due.past", n=-days) if days < 0 else t(lang, "today.due.today") if days == 0
                     else t(lang, "today.due.soon", n=days))
    parts += [t(lang, "today.reason." + reason) for reason in group.get("reasons", [])]
    return (", " if lang == "en" else "、").join(parts)


def render_group(lang: str, group: dict, legend: dict) -> list:
    marker, bracket = _marker(lang, group), "[{}]" if lang == "en" else "［{}］"
    lines = [f"  ■ {group['commitment_title']}" + ("  " + bracket.format(marker) if marker else "")]
    if group.get("pending"):  # a lead item in Today whose open items are listed under To decide
        lines.append("    " + t(lang, "today.pending", n=group["pending"], step=group.get("next_step") or t(lang, "not_written")))
    elif not group["items"]:  # say what moves it on: its next step, or that it has none
        lines.append("    " + (t(lang, "today.next_step", step=group["next_step"]) if group.get("next_step")
                                else t(lang, "today.no_next_step") if "no_next_step" in group.get("reasons", [])
                                else t(lang, "today.no_items")))
    for row in _rows(lang, group):
        number = legend.get(_kind(lang, row))
        name = f"{row['short_id']} · {row['judgment_id']}" if number and row.get("judgment_id") else row["short_id"]
        lines.append(f"    · [{name}] {row['summary']}" + (f" ({number})" if number else ""))
        lines += [f"        {detail}" for detail in row["details"][:3]]
        if not number:
            lines += [f"        {chr(65 + i)} {option['label']} → {_fill(lang, option['action'], row)}"
                      for i, option in enumerate(row["options"])]
    return lines
