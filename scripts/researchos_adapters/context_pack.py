"""The bounded context pack and its ContextReceipt: what an executor may receive, and the record of
what left and where (Soul §4).

Every executor — the session Agent, a provider, a copy packet — receives context only through
``build_context_pack``. Only public and internal sources are delivered; sensitive ones need the
researcher's own terminal confirmation; private and unrecognised labels are excluded. A whole card or
a whole section (``card#heading``) is delivered or excluded, never cut mid-text; a card longer than the
limit by itself is delivered as its header, Agent Summary and table of contents, on its own receipt row.
"""

from __future__ import annotations

import hashlib
import os
import sys
import uuid
from pathlib import Path

from researchos_kernel.context_receipt import AXIS_STATES, CONTEXT_RECEIPT_SCHEMA_ID, normalize_context_receipt
from researchos_kernel.judgments import _basis_rows, parse_judgments
from researchos_kernel.messages import t
from researchos_kernel.rules import _edge_parts, judgment_status, relayed_only

from .markdown_repo import card_rows, heading_key, headings, section_text
from .sensitivity import may_reach

DELIVERABLE = {"public", "internal"}


# Set by an agent client in the shells it starts. Any of them makes an answer the agent's, even on a pseudo-terminal.
# Its absence is no proof of a person: an agent can clear its own environment.
AGENT_MARKERS = {"CLAUDECODE": "claude_code", "CODEX_THREAD_ID": "codex", "GEMINI_CLI": "gemini_cli"}


def terminal_channel() -> tuple:
    """(whether an answer typed here is the researcher's, the channel as evidence, the agent marker found)."""
    marker = next((name for name in AGENT_MARKERS if os.environ.get(name)), "")
    tty = sys.stdin.isatty() and sys.stderr.isatty()
    return tty and not marker, f"channel:{'tty' if tty else 'non_tty'}" + (f",{AGENT_MARKERS[marker]}" if marker else ""), marker


def terminal_confirms(ref: str, label: str, destination: str, lang: str, ask: str = "") -> bool:
    """Soul §4: sensitive material needs the researcher's own confirmation on this machine. A flag
    the session Agent types is not that; an interactive terminal answer is."""
    if not terminal_channel()[0]:
        return False
    # ros context prints the card in this terminal; ros run puts it in the task packet for its executor.
    sys.stderr.write(ask or t(lang, "context.ask.packet" if destination else "context.ask", ref=ref, label=label, destination=destination))
    sys.stderr.flush()
    return sys.stdin.readline().strip().lower() in {"y", "yes"}


def excluded_notes(lang: str, excluded: list) -> str:
    """One line per excluded source saying why, for the text output; the receipt and JSON are unchanged.
    A source over the 20-source limit is already counted in the footer."""
    lines = []
    for row in excluded:
        reason = row["reason"]
        if reason.startswith("capacity:"):
            continue
        kind = reason.split(":")[1] if reason.startswith("sensitivity:") else "budget"
        kind = kind if kind in {"budget", "sensitive", "private", "limited", "internal"} else "unlabeled"  # any other label is not recognised
        lines.append("\n  " + t(lang, f"context.why.{kind}", ref=row["ref"]))
    return "".join(lines)


def pack_notes(lang: str, delivered: list) -> str:
    """What a delivered outline or section leaves out, and how to get it."""
    lines = ["\n  " + t(lang, "context.why.outline", ref=ref[8:]) for ref in delivered if ref.startswith("outline:")]
    if any("#" in ref and not ref.startswith(("commitment:", "judgment:", "outline:")) for ref in delivered):
        lines.append("\n  " + t(lang, "context.section_note"))
    return "".join(lines)


# What this machine's ledger holds about the block as it reads now, and the judgments that say they changed it.
MARKS = {"zh": {"relayed": "现文只有代理转述的记录，本机未见本人对现文的确认", "history": "本人把它留作历史，本机未见本人对现文的确认", "earlier": "现文与本机记录过的版本不同，本机未见对现文的确认",
                "none": "本机没有它的记录，无法核实是否确认", "own": "本人已确认", "before": "；此前另有一版经本人确认", "True": "全部", "False": "一处", "None": "范围未写清",
                "confirmation": "[{state}]", "changed": "[后来的判断改了它（{extent}）：{id}；{state}；{path}]",
                "premise": "[前提 {premise} 有已确认的修订（{extent}），请核对是否影响本判断。见 {id}，{path}]"},
         "en": {"relayed": "the text as it reads now is only on an agent's relay; this machine holds no confirmation of it by the researcher",
                "history": "kept as history by the researcher; this machine holds no confirmation of the text as it reads now",
                "before": "; an earlier version was confirmed by the researcher",
                "earlier": "the text differs from the version on record on this machine, which holds no confirmation of the text as it reads now",
                "none": "no record on this machine, so its confirmation cannot be checked", "own": "confirmed by the researcher",
                "True": "all of it", "False": "part of it", "None": "extent not readable",
                "confirmation": "[{state}]", "changed": "[a later judgment changed it ({extent}): {id}; {state}; {path}]",
                "premise": "[Check whether the confirmed revision of premise {premise} ({extent}) affects this judgment. See {id}, {path}]"}}


def confirmation(judgment, states: dict) -> str:
    """own, relayed, history (kept as history, which confirms nothing the text says), earlier (only another version of the block is on record) or none (nothing is on record here:
    the ledger is local, so neither of these two says the text was never confirmed)."""
    known = states.get("admitted_judgments", {}).get(judgment.id, set()) | states.get("confirmed_judgments", {}).get(judgment.id, set())
    if judgment.block_hash in known:
        return "relayed" if relayed_only(judgment, states) else "own"
    if judgment.block_hash in states.get("history_judgments", {}).get(judgment.id, set()):
        return "history"
    return "earlier" if known or states.get("history_judgments", {}).get(judgment.id) else "none"


def confirmation_words(words: dict, judgment, states: dict, state: str) -> str:
    """What to say about the text as it reads now, and that another version was the researcher's when one was."""
    own = set().union(*(states.get(key, {}).get(judgment.id, set()) for key in ("own_admitted_judgments", "confirmed_judgments")))
    return words[state] + words["before"] * (state in {"relayed", "history"} and bool(own - {judgment.block_hash}))


def host_label(snapshot, path: str, portfolio_label: str) -> str:
    """The sensitivity of the card a judgment is written in; "limited" when the card may not go to this reader."""
    host = snapshot.nodes.get(path)
    if path in snapshot.closed:
        return "limited"
    return host.sensitivity if host else portfolio_label if path == snapshot.portfolio_path else "unknown"


def aim(snapshot, *services: str) -> None:
    """Fix who the snapshot is read for: a card whose ``exportable_to`` leaves them out is not delivered to them.
    The first of ``services`` is what the environment or the executor says; a name the caller types may follow, and as
    every one of them must be allowed, it can only narrow what is delivered."""
    limits = {**{path: (node.to, node.sensitivity) for path, node in snapshot.nodes.items()}, snapshot.portfolio_path: (snapshot.portfolio[2], snapshot.portfolio[0])}
    snapshot.closed = frozenset(path for path, (to, label) in limits.items() if not all(may_reach(to, service, label) for service in services))


def judgment_marker(snapshot, states: dict, lang: str, portfolio_label: str):
    """A function giving (confirmation, basis status, lines to put above it) for one judgment. Make it once per
    pack: the judgments that say they changed another one are indexed here, not searched for again each time.

    The lines are the confirmation unless it is the researcher's own, each later judgment that changed this one
    (all of them, none preferred), each confirmed one that changed a premise this one pins as it reads now, and last
    the status of the basis. The premise line is advice: it changes no status and goes one step, never further.
    A later judgment is named only when its card may be delivered without asking, or is ``card``, the one being
    delivered whole; the same holds for the premise."""
    words, changed_by = MARKS["en" if lang == "en" else "zh"], {}
    for later in sorted(snapshot.judgments.values(), key=lambda j: j.id):
        for earlier in set(later.changes[0]) - {later.id}:
            changed_by.setdefault(earlier, []).append(later)

    def visible(judgment, card: str) -> bool:
        return judgment.path == card or host_label(snapshot, judgment.path, portfolio_label) in DELIVERABLE

    def revised_premises(judgment, card: str) -> list:
        refs = dict.fromkeys(ref for _, ref, _, state in _basis_rows(snapshot, judgment) if state == "current" and ref.startswith("judgment:"))
        return [words["premise"].format(premise=premise.id, id=later.id, extent=words[str(later.changes[1])], path=later.path)
                for premise in (snapshot.judgments[ref[9:]] for ref in refs) if not premise.historical and visible(premise, card)
                for later in changed_by.get(premise.id, [])
                if later.id != judgment.id and later.changes[1] is not None and not later.historical
                and visible(later, card) and confirmation(later, states) == "own"]

    def mark(judgment, card: str = "") -> tuple:
        state, status = confirmation(judgment, states), judgment_status(snapshot, judgment, states)
        lines = [words["confirmation"].format(state=confirmation_words(words, judgment, states, state))] if state != "own" else []
        for later in changed_by.get(judgment.id, []):
            if visible(later, card):
                said = confirmation_words(words, later, states, confirmation(later, states)) + (" " + t(lang, "context.historical") if later.historical else "")
                lines.append(words["changed"].format(extent=words[str(later.changes[1])], id=later.id, state=said, path=later.path))
        lines += revised_premises(judgment, card) if not judgment.historical else []
        return state, status, lines + ([t(lang, f"context.{status}")] if status else [])
    return mark


def visible_refs(snapshot, portfolio_label: str):
    """Whether a judgment, a card or a requirement's subject may be named without asking: the rule of ros context.
    A subject that names two cards needs both."""
    def shown(ref: str) -> bool:
        if ref.startswith("edge:"):
            source, _, target = _edge_parts(snapshot, ref[5:])
            return shown(source) and shown(target)
        if ref.startswith(("commitment:", "field:", "rule:", "access:", "spec:", "coverage:")):
            return True
        if ref.startswith("judgment:"):
            judgment = snapshot.judgments.get(ref[9:])
            return bool(judgment) and shown(judgment.path)
        return host_label(snapshot, ref.partition("#")[0], portfolio_label) in DELIVERABLE
    return shown


def visible_state(result, portfolio_label: str, judgments: list, refs: list, rows: list) -> tuple:
    """(judgments, evidence refs, open rows, how many of each are left out) of one commitment, for ros state:
    what ros context would not deliver is counted, never named. A row whose finding is gone has only the summary the
    ledger kept, which may quote its card from when it was restricted: it is named by its subject as it stands."""
    shown = visible_refs(result.snapshot, portfolio_label)
    kept = ([j for j in judgments if shown(j.path)], [ref for ref in refs if shown(ref)],
            [row if row["issue_id"] in result.findings or subject.startswith(("field:", "rule:", "access:", "commitment:"))
             else dict(row, summary=" · ".join([subject, *row["details"]]))
             for row in rows for subject in [result.requirements.get(row["issue_id"], {}).get("binding", "")] if shown(subject)])
    return *kept, {name: len(every) - len(some) for name, every, some in zip(("judgments", "evidence", "open"), (judgments, refs, rows), kept)}


def with_status(text: str, path: str, mark) -> tuple:
    """(``text`` with the marks of each judgment block on the lines above it, the same marks as a list);
    ``mark`` is a ``judgment_marker``. The lines sit in the text they are about, so whatever trims or drops the
    block takes them along."""
    lines, said = text.splitlines(), []
    for judgment in reversed(parse_judgments(text, path)[0]):
        marks = mark(judgment, path)[2]
        if marks:
            lines[judgment.line - 1:judgment.line - 1] = marks
            said.insert(0, "- " + " ".join([*marks, judgment.id]))
    return ("\n".join(lines) + "\n" if said else text), said


def outline(text: str, title: str, where: str, limit: int, lang: str, said: list) -> str:
    """A card too long for the limit by itself: its header, its Agent Summary, its second-level headings
    with their sizes and the judgments that carry a status (``said``), so the reader can ask for one section (`ros context <card>#<heading>`)."""
    lines, found = text.splitlines(), headings(text)
    end = text.find("\n---", 3) if text.startswith("---") else -1
    keys = [key for _, level, key, _ in found if level == 2]
    toc = []
    for index, level, key, heading in found:
        if level == 2:
            stop = next((i for i, lvl, *_ in found if i > index and lvl <= 2), len(lines))
            toc.append(t(lang, "context.outline.entry", heading=heading, chars=len("\n".join(lines[index:stop])),
                         duplicate=t(lang, "context.outline.duplicate") if keys.count(key) > 1 else ""))
    summary = section_text(text, "Agent Summary")
    return "\n".join(part for part in (
        f"# {title}{where} " + t(lang, "context.outline.head", chars=len(text), limit=limit),
        text[:end + 4] if end != -1 else "", summary or "", t(lang, "context.outline.toc"), *toc, *said) if part)


def card_list(snapshot, kind: str, lang: str, field) -> tuple:
    """(data, text): the cards of one kind with what each says about itself, and the next step of the commitment it belongs to.
    Cards follow the sensitivity rule of ros context: a sensitive one is listed only after the researcher's answer in
    their own terminal. The commitment's state and next step are shown when ``field(name)`` says they may be."""
    groups = {"shown": [], "sensitive": [], "withheld": []}
    for node in snapshot.nodes.values():
        if node.kind == kind:
            name = "shown" if (label := host_label(snapshot, node.path, "")) in DELIVERABLE else "sensitive" if label == "sensitive" else "withheld"
            groups[name].append(node.path)
    if groups["sensitive"] and terminal_confirms("", "", "", lang, ask=t(lang, "cards.ask", n=len(groups["sensitive"]))):
        groups["shown"] += groups.pop("sensitive")
    rows = sorted(card_rows(snapshot, groups["shown"]),
                  key=lambda row: (not row["importance"], row["importance"], not row["level"], row["level"], row["title"]))
    for row in rows:
        row["commitments"] = [{"id": cid, "state": snapshot.commitments[cid].state if field("state") else "", "next_step": snapshot.commitments[cid].get("next_step") if field("next_step") else ""}
                              for cid in row["commitments"]]
    data = {"kind": kind, "cards": rows, "not_listed": {name: len(groups.get(name, [])) for name in ("sensitive", "withheld")}}
    lines = [t(lang, "cards.header", n=len(rows), kind=kind)]
    fields = ("importance", "level", "version")
    said = [row for row in rows if row["commitments"] or row["unmatched"] or any(row[key] for key in fields)]
    silent = [row for row in rows if row not in said]
    for row in said:
        lines.append(t(lang, "cards.title", title=row["title"], path=row["path"]))
        parts = [t(lang, f"cards.{key}", value=row[key]) for key in fields if row[key]]
        unwritten = [t(lang, f"cards.{key}", value="").strip() for key in fields if not row[key]]
        lines.append("  " + " · ".join(parts + [t(lang, "cards.unwritten", names=("、" if lang != "en" else ", ").join(unwritten))] * bool(unwritten)))
        lines += ["  " + (t(lang, "cards.closed", id=c["id"]) if c["state"] == "closed" else
                          t(lang, "cards.commitment", id=c["id"], state=c["state"] or t(lang, "withheld"),
                            step=c["next_step"] or t(lang, "not_written" if field("next_step") else "withheld")))
                  for c in row["commitments"]] + ["  " + t(lang, "cards.unmatched", id=cid) for cid in row["unmatched"]]
    if silent:
        lines += [t(lang, "cards.silent", n=len(silent))] + [t(lang, "cards.title", title=row["title"], path=row["path"]) for row in silent]
    lines += [t(lang, f"cards.{name}", n=n) for name, n in data["not_listed"].items() if n]
    return data, "\n".join(lines)


def elsewhere(snapshot, states: dict, lang: str, cid: str, card: str, labels: set) -> str:
    """One line for a card delivered whole: how many judgments of its commitment are written on other cards, by what is on
    record about them, and the command that delivers them. Only those whose card has one of ``labels`` are counted, and
    none is named; "" when there are none."""
    found = [j for j in snapshot.judgments.values() if j.path != card and snapshot.commitment_for_judgment(j) == cid
             and host_label(snapshot, j.path, snapshot.portfolio[0]) in labels]
    kinds = ["history" if j.historical else "own" if confirmation(j, states) == "own" else "waiting" for j in found]
    return t(lang, "context.elsewhere", id=cid, n=len(found), **{kind: kinds.count(kind) for kind in ("own", "waiting", "history")}) if found else ""


def receipt_axes(**states) -> dict:
    """Receipt axes; every stated axis carries its evidence, the rest stay unknown."""
    axes = {axis: {"state": "unknown", "evidence_ref": ""} for axis in AXIS_STATES}
    for axis, (state, evidence) in states.items():
        axes[axis] = {"state": state, "evidence_ref": evidence[:160]}
    return axes


def portfolio_sensitivity(root: Path, snapshot) -> tuple:
    """(label, declared fields) of the portfolio, which is not a node (its commitments are).

    Soul §4: a source may declare which of its fields are delivered as internal; undeclared
    fields keep the source's label, and the declaration does not change that label."""
    return ("limited", []) if snapshot.portfolio_path in snapshot.closed else snapshot.portfolio[:2]


def build_context_pack(result, ledger, root: Path, config: dict, runtime_scope: str, target: str, *,
                       service: str, service_source: str, surface: str, delivery: str,
                       destination: str = "", run_id: str = "", task_id: str = "",
                       episode_id: str = "", masked=None) -> dict:
    """The bounded pack for ``target`` over the boundary ``result`` and its receipt; ``ledger``
    records what left. ``masked`` takes the paths and ids of restricted cards out of a delivered text. A copy packet
    goes where its carrier takes it, so it holds public sources, and internal ones after one answer at the terminal."""
    snapshot, internal = result.snapshot, None if destination == "copy_packet" else True
    limit = int(config.get("context", {}).get("max_chars", 40000))
    portfolio_label, context_fields = portfolio_sensitivity(root, snapshot)
    mark = judgment_marker(snapshot, result.states, config.get("language", "zh-CN"), portfolio_label)
    withheld_fields, released, owners = [], [], []
    def unconfirmed(cid, fields):  # each judgment has its own confirmation, so the line that lists them is left out
        names = sorted(f"{key} [{i[:10]}]" for i, r in result.requirements.items() if str(r.get("binding", "")).startswith(f"field:{cid}#")
                       and (key := r["binding"].partition("#")[2]) in set(fields) - {"judgments"}
                       and result.states["issues"].get(i, {}).get("status") != "resolved")
        return t(config.get("language", "zh-CN"), "context.unconfirmed", fields=", ".join(names)) if names else ""
    cards, blocks = [], []  # (kind, ref, label, sensitivity, text)
    if target.startswith("commitment:") or target in snapshot.commitments:
        cid = target.split(":", 1)[-1]
        commitment = snapshot.commitments.get(cid)
        if not commitment:
            raise SystemExit(f"unknown commitment: {target}")
        if portfolio_label != "private" or not context_fields:
            # Soul §4: only a private portfolio may release declared fields; a sensitive one still
            # needs the researcher's terminal confirmation, an unrecognised label is excluded.
            cards.append(("commitment", f"commitment:{cid}", commitment.title, portfolio_label,
                          f"# commitment:{cid} {commitment.title}\n" +
                          "\n".join(f"- {k}: {v}" for k, v in commitment.fields.items()) + unconfirmed(cid, commitment.fields)))
        else:
            # Only the fields the source itself declared; the title is a field like any other.
            shown = {k: v for k, v in commitment.fields.items() if k in context_fields}
            released = [k for k in context_fields if k in shown or (k == "title" and commitment.title)]
            withheld_fields = sorted(k for k in commitment.fields if k not in context_fields)
            title = commitment.title if "title" in context_fields else ""
            cards.append(("commitment", f"commitment:{cid}", title or f"commitment:{cid}", "declared_fields",
                          f"# commitment:{cid}" + (f" {title}" if title else "") + "\n" +
                          "\n".join(f"- {k}: {v}" for k, v in shown.items()) + unconfirmed(cid, shown)))
        judgments = [j for j in snapshot.judgments.values() if snapshot.commitment_for_judgment(j) == cid]
        for judgment in judgments:
            blocks.append(("judgment", f"judgment:{judgment.id}", judgment.conclusion or judgment.id,
                           host_label(snapshot, judgment.path, portfolio_label),
                           "\n".join(mark(judgment)[2] + [judgment.raw])))  # one text with the block: a trim keeps or drops both
        refs = [commitment.get("source_path")] + [b.ref for j in judgments for b in j.basis]
    else:
        if not snapshot.resolve(target)[0]:
            base, _, key = target.partition("#")
            card = snapshot.resolve(base)[0] if key else ""
            if card and card in snapshot.nodes:  # a named section that is missing or not unique: say which
                text = (root / card).read_text(encoding="utf-8")
                count = sum(1 for row in headings(text) if row[2] == heading_key(key))
                raise SystemExit(t(config.get("language", "zh-CN"), "context.section.duplicate" if count > 1
                                   else "context.section.missing", ref=card, heading=key))
            raise SystemExit(f"not found in the scanned graph: {target}")
        refs = [target]
    seen = {ref for _, ref, *_ in cards + blocks}
    heading = " ({})" if config.get("language") == "en" else "（{}）"
    lang = config.get("language", "zh-CN")
    sections, versions = [], {ref: snapshot.resolve(ref)[1] for ref in seen}  # each taken before its text is read below
    for ref in refs:
        resolved, version = snapshot.resolve(ref) if ref else ("", "")
        path, _, key = resolved.partition("#")
        node = snapshot.nodes.get(path) if not resolved.startswith(("commitment:", "judgment:")) else None
        if not node or resolved in seen:
            continue
        seen.add(resolved)
        versions[resolved] = version
        if key:  # one section of a card (a `card#heading` target or basis): its own receipt row
            sections.append(("section", resolved, f"{node.title} § {key}", host_label(snapshot, path, ""),
                             f"# {node.title} § {key}{heading.format(f'{resolved}@{version[:8]}')}\n"
                             + snapshot.text_of(resolved)))
            continue
        body = (root / node.path).read_text(encoding="utf-8")
        where = heading.format(f"{node.path}@{node.basis_version[:8]}")
        marked, said = with_status(body, node.path, mark)
        cards.append(("node", resolved, node.title, host_label(snapshot, path, ""), f"# {node.title}{where}\n{marked}"))
        if len(cards[-1][4]) > limit:  # never fits: it stays a not-delivered row, its outline is offered instead
            cards.append(("outline", f"outline:{resolved}", node.title, host_label(snapshot, path, ""),
                          outline(body, node.title, where, limit, lang, said)))
    cards += sections  # after the whole cards, so a section of a card already delivered is skipped below
    sources = cards + blocks  # the cards a judgment rests on come before the judgments
    dropped = [ref for _, ref, *_ in sources[20:]]  # one receipt records at most 20 sources
    sources = sources[:20]

    parts, delivered, excluded, rows, used, whole = [], [], [], [], 0, {}  # whole: the cards in the pack, path -> (grant, text)
    for kind, ref, label, sensitivity, text in sources:
        if kind == "section" and ref.partition("#")[0] in delivered:
            continue  # the whole card is already in the pack
        judgment = snapshot.judgments[ref[9:]] if kind == "judgment" else None
        within, card = whole.get(judgment.path, ("", "")) if judgment else ("", "")
        printed = bool(card) and judgment.raw in card  # its card, just delivered, shows the block under the same marks
        text = "" if printed else text
        grant = f"session_scope:{sensitivity}" if sensitivity in DELIVERABLE else \
            ("source_declared_fields:" + ",".join(released) if sensitivity == "declared_fields" else "")
        if printed:
            grant = within  # what let the card out: the same words are not asked about, sent or counted twice
        elif grant and sensitivity != "public":
            if internal is None:
                internal = terminal_confirms("", "", "", lang, ask=t(lang, "run.ask.internal"))
            grant = grant if internal else ""
        if sensitivity == "sensitive" and not printed and terminal_confirms(ref, label, destination, config.get("language", "zh-CN")):
            grant = "researcher_terminal_confirmation"
        if not grant:
            why = f"sensitivity:{'internal' if internal is False and sensitivity == 'declared_fields' else sensitivity}"
            if sensitivity == "sensitive":
                why += ":needs the researcher's terminal confirmation"
            axes = receipt_axes(authorization=("unauthorized", why), selection=("not_selected", why),
                                delivery=("not_delivered", why), exclusion=("excluded", why),
                                egress=("not_egressed", why))
            excluded.append({"ref": ref, "reason": why})
        elif used + len(text) > limit:
            why = f"budget:max_chars={limit}"
            axes = receipt_axes(authorization=("authorized", grant), selection=("selected", "ros_context"),
                                delivery=("not_delivered", why), exclusion=("excluded", why),
                                egress=("not_egressed", why))
            excluded.append({"ref": ref, "reason": why})
        else:
            axes = receipt_axes(authorization=("authorized", grant), selection=("selected", "ros_context"),
                                delivery=("delivered", delivery), exclusion=("not_excluded", "ros_context"))  # egress stays unknown: a service named here is a claim
            delivered.append(ref)
            if not printed:
                parts.append(masked(text) if masked else text)
                used += len(text) + 7
            if kind == "node":
                whole[ref] = grant, text
        rows.append({"source_id": "", "kind": kind, "ref_digest": hashlib.sha256(ref.encode("utf-8")).hexdigest(),
                     # An excluded source's label is withheld too: an unsalted digest of a private title can be guessed.
                     "label_digest": hashlib.sha256((label if axes["delivery"]["state"] == "delivered" else "").encode("utf-8")).hexdigest(),
                     "requested": True, **axes})
    excluded += [{"ref": ref, "reason": "capacity:20_sources_per_receipt"} for ref in dropped]
    receipt = normalize_context_receipt({
        "schema_id": CONTEXT_RECEIPT_SCHEMA_ID, "receipt_id": "",
        "task_id": task_id or "task:" + hashlib.sha256(f"ros-context:{target}".encode("utf-8")).hexdigest(),
        "run_id": run_id or f"ros-context-{uuid.uuid4().hex[:12]}", "runtime_scope": runtime_scope,
        "producer": {"kind": "ros", "surface": surface, "evidence_class": "server_recorded"},
        "sources": rows, "rejected_claims": []}, trusted_producer=True)
    pack = "\n\n---\n\n".join(parts)
    if refs == [target] and (portfolio_label in DELIVERABLE or (portfolio_label == "private" and context_fields)):
        # A card target, and a portfolio whose commitment ids may leave: named only when this card itself was delivered.
        resolved = snapshot.resolve(target)[0]
        if {resolved, f"outline:{resolved}"} & set(delivered):
            owners = card_rows(snapshot, [resolved.partition("#")[0]])[0]["commitments"]
    if owners:
        # One section brings nothing else with it. A copy packet whose internal sources were not agreed to counts public ones only.
        pointers = [] if "#" in resolved else [elsewhere(snapshot, result.states, lang, cid, resolved, DELIVERABLE if internal else {"public"}) for cid in owners]
        pack = t(lang, "context.commitments", ids=", ".join(f"commitment:{cid}" for cid in owners)) + "".join(pointers) + pack
    with ledger.lock():
        # The ledger references the receipt by id and keeps what went where; the receipt itself
        # belongs with the TaskEnvelope of its episode (CC-6), not in a store of its own.
        ledger.decision("inspect", read_set=delivered, episode_id=episode_id, detail={
            "action": "context_delivered", "purpose": target, "service": service or "unknown",
            "service_claim": service_source, "context_receipt_id": receipt["receipt_id"],
            "excluded": excluded, "withheld_fields": withheld_fields})
    return {"delivered": delivered, "sent": {ref: versions[ref] for ref in (item.removeprefix("outline:") for item in delivered)}, "excluded": excluded, "service": service or "unknown",
            "service_claim": service_source, "receipt_id": receipt["receipt_id"], "withheld_fields": withheld_fields,
            "context_receipt": receipt, "commitments": owners, "pack": pack, "masked": bool(masked) and t(lang, "withheld") in pack, "dropped": len(dropped)}
