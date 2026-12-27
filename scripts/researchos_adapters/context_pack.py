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
import re
import sys
import uuid
from pathlib import Path

from researchos_kernel.context_receipt import AXIS_STATES, CONTEXT_RECEIPT_SCHEMA_ID, normalize_context_receipt
from researchos_kernel.judgments import parse_judgments
from researchos_kernel.messages import t
from researchos_kernel.rules import judgment_status

from .markdown_repo import HEADING, UNLABELED, card_rows, heading_key, section_text, split_frontmatter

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
        kind = kind if kind in {"budget", "sensitive", "private"} else "unlabeled"  # any other label is not recognised
        lines.append("\n  " + t(lang, f"context.why.{kind}", ref=row["ref"]))
    return "".join(lines)


def pack_notes(lang: str, delivered: list) -> str:
    """What a delivered outline or section leaves out, and how to get it."""
    lines = ["\n  " + t(lang, "context.why.outline", ref=ref[8:]) for ref in delivered if ref.startswith("outline:")]
    if any("#" in ref and not ref.startswith(("commitment:", "judgment:", "outline:")) for ref in delivered):
        lines.append("\n  " + t(lang, "context.section_note"))
    return "".join(lines)


def with_status(text: str, path: str, snapshot, states: dict, lang: str) -> tuple:
    """(``text`` with the status of each judgment block on the line above it, the same statuses as a list).
    The line sits in the text it is about, so whatever trims or drops the block takes its status along."""
    lines, said = text.splitlines(), []
    for judgment in reversed(parse_judgments(text, path)[0]):
        status = judgment_status(snapshot, judgment, states)
        if status:
            lines.insert(judgment.line - 1, t(lang, f"context.{status}"))
            said.insert(0, f"- {t(lang, f'context.{status}')} {judgment.id}")
    return ("\n".join(lines) + "\n" if said else text), said


def headings(text: str) -> list:
    """(line index, level, key, heading) of every heading outside a code fence."""
    found, in_fence = [], False
    for index, line in enumerate(text.splitlines()):
        if re.match(r"^\s*(```|~~~)", line):
            in_fence = not in_fence
        match = None if in_fence else HEADING.match(line)
        if match:
            found.append((index, len(match.group(1)), heading_key(match.group(2)), match.group(2)))
    return found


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


def card_list(snapshot, kind: str, lang: str) -> tuple:
    """(data, text): the cards of one kind with what each says about itself, and the next step of the commitment it belongs to.
    Cards follow the sensitivity rule of ros context: a sensitive one is listed only after the researcher's answer in
    their own terminal. The commitment's state and next step are shown as ros state and ros today show them."""
    groups = {"shown": [], "sensitive": [], "withheld": []}
    for node in snapshot.nodes.values():
        if node.kind == kind:
            name = "shown" if node.sensitivity in DELIVERABLE else "sensitive" if node.sensitivity == "sensitive" else "withheld"
            groups[name].append(node.path)
    if groups["sensitive"] and terminal_confirms("", "", "", lang, ask=t(lang, "cards.ask", n=len(groups["sensitive"]))):
        groups["shown"] += groups.pop("sensitive")
    rows = sorted(card_rows(snapshot, groups["shown"]),
                  key=lambda row: (not row["importance"], row["importance"], not row["level"], row["level"], row["title"]))
    for row in rows:
        row["commitments"] = [{"id": cid, "state": snapshot.commitments[cid].state, "next_step": snapshot.commitments[cid].get("next_step")}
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
                          t(lang, "cards.commitment", id=c["id"], state=c["state"], step=c["next_step"] or t(lang, "not_written")))
                  for c in row["commitments"]] + ["  " + t(lang, "cards.unmatched", id=cid) for cid in row["unmatched"]]
    if silent:
        lines += [t(lang, "cards.silent", n=len(silent))] + [t(lang, "cards.title", title=row["title"], path=row["path"]) for row in silent]
    lines += [t(lang, f"cards.{name}", n=n) for name, n in data["not_listed"].items() if n]
    return data, "\n".join(lines)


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
    path = root / snapshot.portfolio_path if snapshot.portfolio_path else None
    if not path or not path.is_file():
        return "unknown", []
    scalars, _, _ = split_frontmatter(path.read_text(encoding="utf-8"))
    declared = str(scalars.get("context_fields") or "").split(" #", 1)[0]
    return (str(scalars.get("sensitivity") or UNLABELED).strip().lower(),
            [field.strip() for field in declared.split(",") if field.strip()])


def build_context_pack(result, ledger, root: Path, config: dict, runtime_scope: str, target: str, *,
                       service: str, service_source: str, surface: str, delivery: str,
                       destination: str = "", run_id: str = "", task_id: str = "",
                       episode_id: str = "") -> dict:
    """The bounded pack for ``target`` over the boundary ``result`` and its receipt; ``ledger``
    records what left and where."""
    snapshot = result.snapshot
    limit = int(config.get("context", {}).get("max_chars", 40000))
    portfolio_label, context_fields = portfolio_sensitivity(root, snapshot)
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
            host = snapshot.nodes.get(judgment.path)
            label = host.sensitivity if host else (portfolio_label if judgment.path == snapshot.portfolio_path
                                                   else "unknown")
            status = judgment_status(snapshot, judgment, result.states)  # one text with the block: a trim keeps or drops both
            blocks.append(("judgment", f"judgment:{judgment.id}", judgment.conclusion or judgment.id, label,
                           (t(config.get("language", "zh-CN"), f"context.{status}") + "\n" if status else "") + judgment.raw))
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
    sections = []
    for ref in refs:
        resolved, version = snapshot.resolve(ref) if ref else ("", "")
        path, _, key = resolved.partition("#")
        node = snapshot.nodes.get(path) if not resolved.startswith(("commitment:", "judgment:")) else None
        if not node or resolved in seen:
            continue
        seen.add(resolved)
        if key:  # one section of a card (a `card#heading` target or basis): its own receipt row
            sections.append(("section", resolved, f"{node.title} § {key}", node.sensitivity,
                             f"# {node.title} § {key}{heading.format(f'{resolved}@{version[:8]}')}\n"
                             + snapshot.text_of(resolved)))
            continue
        body = (root / node.path).read_text(encoding="utf-8")
        where = heading.format(f"{node.path}@{node.basis_version[:8]}")
        marked, said = with_status(body, node.path, snapshot, result.states, lang)
        cards.append(("node", resolved, node.title, node.sensitivity, f"# {node.title}{where}\n{marked}"))
        if len(cards[-1][4]) > limit:  # never fits: it stays a not-delivered row, its outline is offered instead
            cards.append(("outline", f"outline:{resolved}", node.title, node.sensitivity,
                          outline(body, node.title, where, limit, lang, said)))
    cards += sections  # after the whole cards, so a section of a card already delivered is skipped below
    sources = cards + blocks  # the cards a judgment rests on come before the judgments
    dropped = [ref for _, ref, *_ in sources[20:]]  # one receipt records at most 20 sources
    sources = sources[:20]

    egress = ("egressed", f"{service} ({service_source})") if service else None
    parts, delivered, excluded, rows, used = [], [], [], [], 0
    for kind, ref, label, sensitivity, text in sources:
        if kind == "section" and ref.partition("#")[0] in delivered:
            continue  # the whole card is already in the pack
        grant = f"session_scope:{sensitivity}" if sensitivity in DELIVERABLE else \
            ("source_declared_fields:" + ",".join(released) if sensitivity == "declared_fields" else "")
        if sensitivity == "sensitive" and terminal_confirms(ref, label, destination, config.get("language", "zh-CN")):
            grant = "researcher_terminal_confirmation"
        if not grant:
            why = f"sensitivity:{sensitivity}"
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
                                delivery=("delivered", delivery), exclusion=("not_excluded", "ros_context"),
                                **({"egress": egress} if egress else {}))
            parts.append(text)
            delivered.append(ref)
            used += len(text) + 7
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
        pack = t(lang, "context.commitments", ids=", ".join(f"commitment:{cid}" for cid in owners)) + pack
    with ledger.lock():
        # The ledger references the receipt by id and keeps what went where; the receipt itself
        # belongs with the TaskEnvelope of its episode (CC-6), not in a store of its own.
        ledger.decision("inspect", read_set=delivered, episode_id=episode_id, detail={
            "action": "context_delivered", "purpose": target, "service": service or "unknown",
            "service_claim": service_source, "context_receipt_id": receipt["receipt_id"],
            "excluded": excluded, "withheld_fields": withheld_fields})
    return {"delivered": delivered, "excluded": excluded, "service": service or "unknown",
            "service_claim": service_source, "receipt_id": receipt["receipt_id"], "withheld_fields": withheld_fields,
            "context_receipt": receipt, "commitments": owners, "pack": pack, "dropped": len(dropped)}
