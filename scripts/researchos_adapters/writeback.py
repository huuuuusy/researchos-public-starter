"""Admission write plans: the only code that composes judgment blocks and episode closures.

Nothing here writes. Each ``plan_*`` returns (path, new text, preimage digest) for one file;
the caller lands it through the staging owner (``ros._land``), which writes atomically and
checks the preimage. ``landed`` and ``closed_episode`` then re-read the file and parse it
back, so the caller records an effect bound to the exact block hash (or closure) that landed.
``paste_plan`` turns a judgment plan into text to paste, for the copy-only starter that lands nothing.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import replace
from datetime import date
from pathlib import Path

from researchos_adapters.filesystem_staging import FilesystemStagingError
from researchos_kernel.judgments import SECTION, BasisRef, lost_line, parse_basis, parse_judgments, render_judgment, revisit_parts
from researchos_kernel.messages import t

from .markdown_repo import card_sections, commitment_block_span, split_frontmatter


class WritebackError(ValueError):
    pass


def pin_basis(snapshot, basis: tuple, *, refresh: bool) -> tuple:
    """Pin a basis, rejecting stale pins unless this is an explicit reconfirmation."""
    pinned, unresolved = [], []
    for item in basis:
        ref, version = snapshot.resolve(item.ref)
        if not ref:
            unresolved.append(item.ref)
            continue
        if item.version and not snapshot.current(ref, version, item.version) and not refresh:
            raise WritebackError(f"basis version changed: {item.ref}; review the current evidence and propose again")
        keep = item.version and not refresh
        pinned.append(BasisRef(ref, item.version if keep else version[:8]))
    if unresolved:
        raise WritebackError("unresolved basis: " + ", ".join(unresolved))
    return tuple(pinned)


def as_sent(snapshot, judgment, sent: dict):
    """A returned draft with every reference that carries no version pinned to the one in ``sent`` (ref -> version, as
    the packet was built). One that was not sent, was sent without a version, or whose card changed since is refused:
    pinning it to today's version would say the draft was written from a text its writer never saw."""
    def pin(item):
        ref, version = snapshot.resolve(item.ref)
        if item.version or not ref:
            return item
        origin = ref if sent.get(ref) else ref.partition("#")[0]  # a section of a card sent whole goes by the card
        if not sent.get(origin):
            raise WritebackError(f"basis without a version cannot be checked against what was sent: {item.ref}; add the version it was written from")
        pin_basis(snapshot, (BasisRef(origin, sent[origin]),), refresh=False)
        return BasisRef(ref, version[:8])
    condition, record = judgment.revisit
    fields = dict(judgment.fields, revisit=f"{condition} · {pin(record).text()}") if record else judgment.fields
    return replace(judgment, basis=tuple(pin(item) for item in judgment.basis), fields=fields)


def basis_notes(root: Path, snapshot, judgment, opened: dict, lang: str) -> list:
    """What to tell whoever registers a draft about its basis; said, not refused. A whole card can be the basis. A
    draft written before its source moved looks the same as one written after, unless it carries the version it was
    written from: without one, a card changed since the session opened (``opened``: card -> version) is named."""
    notes = []
    for item in parse_basis(judgment.fields.get("basis", "")):
        ref = snapshot.resolve(item.ref)[0]
        card = snapshot.nodes.get(ref.partition("#")[0])
        if card and not item.version and opened.get(card.ref, card.basis_version) != card.basis_version:
            notes.append(t(lang, "propose.basis_moved", ref=card.ref))
        if sections := card_sections(root, ref):
            notes.append(t(lang, "propose.whole_card", ref=ref, n=len(sections), some=("、" if lang == "zh-CN" else ", ").join(sections[:4])))
    return notes


def versions_seen(snapshot, judgment) -> dict:
    """ref -> version of what a question about ``judgment`` is about: the block itself, each basis, the record a
    revisit watches and the judgments it changes. Taken before the question is shown, because a section
    (``card#heading``) is read from disk whenever it is resolved, so a snapshot kept until the answer would give
    the newer text."""
    if not judgment:
        return {}
    refs = [f"judgment:{item}" for item in (judgment.id, *judgment.changes[0]) if item in snapshot.judgments] \
        + [item.ref for item in (*judgment.basis, judgment.revisit[1]) if item]
    return {ref: snapshot.resolve(ref) for ref in refs}


def refuse_moved(seen: dict, now, lang: str) -> None:
    """Stop when something in ``seen`` changed while the question waited: an answer to one version does not pass
    for the next."""
    moved = [ref for ref, version in seen.items() if now.resolve(ref) != version]
    if moved:
        raise SystemExit(t(lang, "admit.moved", refs=", ".join(moved)))


def _insert_into_card(text: str, block: str) -> str:
    """The card with ``block`` as the last of its Judgments section. The blank lines that followed the text it goes
    after now follow the block, so ``without_judgments`` gives back what the card said before."""
    def after(head: str, line_ends: str, added: str) -> str:
        own = re.match(r"\r?\n|", line_ends).group() or "\n"
        return f"{head}{own}\n{added}{line_ends or own}"
    match = re.search(rf"^{re.escape(SECTION)}\s*$", text, re.MULTILINE)
    if not match:
        head = text.rstrip("\r\n")
        return after(head, text[len(head):], f"{SECTION}\n\n{block}")
    rest = text[match.end():]
    next_heading = re.search(r"^#{1,2} ", rest, re.MULTILINE)
    cut = match.end() + (next_heading.start() if next_heading else len(rest))
    head = text[:cut].rstrip("\r\n")
    return after(head, text[len(head):cut], block) + text[cut:]


def _insert_into_commitment(text: str, commitment_id: str, judgment_id: str, block: str) -> str:
    start, end = commitment_block_span(text, commitment_id)
    if start < 0:
        raise WritebackError(f"commitment not found: {commitment_id}")
    item = text[start:end]
    field = re.search(r"^- judgments:[ \t]*(.*)$", item, re.MULTILINE)
    if field:
        ids = [part for part in re.split(r"[\s,，;；、]+", field.group(1)) if part]
        if judgment_id not in ids:
            ids.append(judgment_id)
        item = item[:field.start()] + "- judgments: " + ", ".join(ids) + item[field.end():]
    else:
        fields = list(re.finditer(r"^- [a-z0-9_]+:.*$", item, re.MULTILINE))
        if not fields:
            raise WritebackError(f"commitment block has no fields: {commitment_id}")
        cut = fields[-1].end()
        item = item[:cut] + f"\n- judgments: {judgment_id}" + item[cut:]
    item = item.rstrip("\n") + f"\n\n{block}\n\n"
    return text[:start] + item + text[end:]


def plan_admit(root: Path, snapshot, *, target: str, judgment_id: str, fields: dict, basis: tuple,
               today: date, lang: str = "zh-CN", relayed: bool = False) -> tuple:
    """Return (path, new text, preimage digest); only the staging owner writes. The card travels without the ledger,
    so an admission an agent relayed says so there, until the researcher confirms it (plan_reconfirm, repin=False)."""
    fields = dict(fields)
    fields["confirmed"] = (f"relayed by an agent ({today.isoformat()}), awaiting the researcher's confirmation"
                           if str(lang).lower().startswith("en") else f"代理转述（{today.isoformat()}），待本人确认") if relayed \
        else fields.get("confirmed") or today.isoformat()
    if judgment_id in snapshot.judgments:
        raise WritebackError(t(lang, "judgment.id_taken", id=judgment_id))
    pinned = pin_basis(snapshot, basis, refresh=False)
    condition, record = revisit_parts(fields.get("revisit", ""))  # the record to watch is pinned like a basis
    if record:
        fields["revisit"] = f"{condition} · {pin_basis(snapshot, (record,), refresh=False)[0].text()}"
    block = render_judgment(judgment_id, fields, pinned, lang)
    if target.startswith("commitment:"):
        path = root / snapshot.portfolio_path
        commitment_id = target.split(":", 1)[1]
        before = path.read_bytes()
        new_text = _insert_into_commitment(before.decode("utf-8"), commitment_id, judgment_id, block)
    else:
        path = root / target
        if not path.is_file() or path.suffix != ".md":
            raise WritebackError(f"target card not found: {target}")
        before = path.read_bytes()
        new_text = _insert_into_card(before.decode("utf-8"), block)
    return path.relative_to(root).as_posix(), new_text, hashlib.sha256(before).hexdigest()


def _refuse_lost_lines(judgment) -> None:
    """A block written by hand may hold lines the fields do not carry. Writing it again would drop them, and with
    them part of what was accepted, so it is refused until the researcher has put them in a field."""
    seen: set = set()
    for number, line in enumerate(judgment.raw.splitlines()[1:], judgment.line + 1):
        why = lost_line(line, seen) if line.strip() != ">" else ""
        if why:
            raise WritebackError(f"{judgment.path}:{number}: judgment {judgment.id}: \"{line.strip()[:80]}\" {why}. "
                                 f"The edited block then needs ros admit --confirm {judgment.id}")


def plan_reconfirm(root: Path, snapshot, judgment_id: str, today: date, lang: str = "zh-CN", repin: bool = True) -> tuple:
    """Return (path, new text, preimage digest) for an explicit re-confirmation; with ``repin`` off only the
    confirmation line changes (a relayed admission the researcher now confirms as it stands)."""
    judgment = snapshot.judgments.get(judgment_id)
    if not judgment:
        raise WritebackError(f"judgment not found: {judgment_id}")
    _refuse_lost_lines(judgment)
    path = root / judgment.path
    before = path.read_bytes()
    text = before.decode("utf-8")
    fields = dict(judgment.fields)
    fields["confirmed"] = today.isoformat()
    # Reconfirming a set-aside option re-pins the record it watches ("still set aside"), but only once its
    # basis is current: a basis change is reviewed on its own and does not also close a revisit unseen (R8).
    condition, record = judgment.revisit
    stale = any(item.version and not snapshot.current(*snapshot.resolve(item.ref), item.version) for item in judgment.basis)
    if repin and record and not stale:
        fields["revisit"] = f"{condition} · {pin_basis(snapshot, (record,), refresh=True)[0].text()}"
    # The rewritten block keeps the labels it was written with; only its pins and date change.
    if re.search(r"^>\s*结论\s*[:：]", judgment.raw, re.MULTILINE):
        lang = "zh-CN"
    elif re.search(r"^>\s*conclusion\s*[:：]", judgment.raw, re.MULTILINE | re.IGNORECASE):
        lang = "en"
    block = render_judgment(judgment_id, fields, pin_basis(snapshot, judgment.basis, refresh=True) if repin else judgment.basis, lang)
    raw = judgment.raw if judgment.raw in text else judgment.raw.replace("\n", "\r\n")
    if text.count(raw) != 1:
        raise WritebackError(f"judgment block changed on disk; run ros today first: {judgment_id}")
    if "\r\n" in raw:
        block = block.replace("\n", "\r\n")
    return judgment.path, text.replace(raw, block, 1), hashlib.sha256(before).hexdigest()


def plan_history(root: Path, snapshot, judgment_id: str, today: date, lang: str = "zh-CN") -> tuple:
    """Return (path, new text, preimage digest) marking a judgment as history: the block gains
    ``状态：历史（date）`` and keeps its basis pins and confirmation date, so it says what it rested on."""
    judgment = snapshot.judgments.get(judgment_id)
    if not judgment:
        raise WritebackError(f"judgment not found: {judgment_id}")
    _refuse_lost_lines(judgment)
    path = root / judgment.path
    before = path.read_bytes()
    text = before.decode("utf-8")
    english = bool(re.search(r"^>\s*conclusion\s*[:：]", judgment.raw, re.MULTILINE | re.IGNORECASE))
    fields = dict(judgment.fields, status=f"history ({today.isoformat()})" if english else f"历史（{today.isoformat()}）")
    block = render_judgment(judgment_id, fields, judgment.basis, "en" if english else "zh-CN")
    raw = judgment.raw if judgment.raw in text else judgment.raw.replace("\n", "\r\n")
    if text.count(raw) != 1:
        raise WritebackError(f"judgment block changed on disk; run ros today first: {judgment_id}")
    return judgment.path, text.replace(raw, block.replace("\n", "\r\n") if "\r\n" in raw else block, 1), \
        hashlib.sha256(before).hexdigest()


def paste_plan(lang: str, relative: str, before: str, after: str, judgment_id: str) -> tuple:
    """(steps, text): what to paste where so that ``relative`` ends as the plan does (blank lines aside): the
    whole judgment block, and the judgments: line when it changes. Line numbers are those of the file as it
    is; the steps go from the bottom of the file up, so doing one does not move the lines of the next."""
    import difflib
    old_lines, new_lines = before.splitlines(), after.splitlines()
    was = next((j for j in parse_judgments(before, relative)[0] if j.id == judgment_id), None)
    steps = []
    if was:  # a reconfirmation rewrites lines inside the block: hand over the block whole
        now = next(j for j in parse_judgments(after, relative)[0] if j.id == judgment_id)
        steps.append({"action": "replace_block", "first_line": was.line, "last_line": was.line + len(was.raw.splitlines()) - 1,
                      "was": old_lines[was.line - 1], "text": now.raw})
    opcodes = [] if was else difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False).get_opcodes()
    for tag, i1, i2, j1, j2 in reversed(opcodes):
        chunk = "\n".join(new_lines[j1:j2]).strip("\n")
        if tag == "equal" or not chunk.strip():
            continue
        replaced = [index for index in range(i1, i2) if old_lines[index].strip()]
        if replaced:
            steps.append({"action": "replace", "first_line": replaced[0] + 1, "last_line": replaced[-1] + 1,
                          "was": old_lines[replaced[0]], "text": chunk})
            continue
        while i1 and not old_lines[i1 - 1].strip():
            i1 -= 1  # after the last line with text; the blank lines around a pasted block are the reader's to leave
        for part in reversed(re.split(r"\n\s*\n", chunk)):  # each paragraph on its own: a field line sits tight, a block does not
            tight = all(line.startswith("- ") for line in part.splitlines())
            steps.append({"action": "insert_line_after" if tight else "insert_after", "after_line": i1,
                          "was": old_lines[i1 - 1] if i1 else "", "text": part})
    text = "\n" + t(lang, "admit.paste.intro", path=relative) + "\n"
    for number, step in enumerate(steps, 1):
        first, last = step.get("first_line", step.get("after_line")), step.get("last_line", 0)
        key = "insert_top" if first == 0 else step["action"]
        text += "\n" + t(lang, f"admit.paste.{key}", n=number, id=judgment_id, was=step["was"].strip()[:60],
                         lines=first if last in (0, first) else f"{first}–{last}") + "\n\n" + step["text"] + "\n"
    return steps, text


def landed(root: Path, relative: str, judgment_id: str) -> dict:
    """Parse a written block back from disk; the effect is recorded only for what actually landed."""
    found, _ = parse_judgments((root / relative).read_text(encoding="utf-8"), relative)
    for judgment in found:
        if judgment.id == judgment_id:
            return {"path": relative, "block_hash": judgment.block_hash, "line": judgment.line}
    raise WritebackError(f"written block could not be parsed back: {judgment_id}")


def _episode_header(text: str) -> tuple:
    """Return (lines, start, end, state_index, value) of an episode's frontmatter, or raise.

    Propose and admit use this one reader, so what one accepts the other can write."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        raise WritebackError("not an episode (no frontmatter)")
    end = next((i for i in range(1, len(lines)) if lines[i].rstrip("\r\n") == "---"), -1)
    if end < 0:
        raise WritebackError("not an episode (unterminated frontmatter)")
    states = [i for i in range(1, end) if re.match(r"episode_state\s*:", lines[i])]
    if len(states) != 1:
        raise WritebackError(f"not an episode (expected one episode_state field, found {len(states)})")
    value = lines[states[0]].split(":", 1)[1].split(" #", 1)[0].strip().strip("\"'").lower()
    if value not in {"open", "closed"}:
        raise WritebackError(f"episode_state must be open or closed, not {value!r}")
    return lines, end, states[0], value


def episode_state_of(root: Path, relative: str) -> str:
    """The episode_state an admission would act on; raises if the frontmatter is not writable."""
    path = root / relative
    if not path.is_file() or path.suffix != ".md":
        raise WritebackError(f"episode not found: {relative}")
    with open(path, encoding="utf-8", newline="") as handle:
        return _episode_header(handle.read())[3]


def plan_episode_close(root: Path, relative: str, receipt_id: str) -> tuple:
    """Return (path, new text, preimage digest) closing one episode, without writing.

    Only frontmatter lines change: ``episode_state`` becomes ``closed``, ``episode_closure_receipt``
    names the receipt (a stale one is replaced). Line endings and the body are kept byte for byte,
    and the planned text must parse back before anything is written."""
    path = root / relative
    if not path.is_file() or path.suffix != ".md":
        raise WritebackError(f"episode not found: {relative}")
    before = path.read_bytes()
    text = before.decode("utf-8")
    lines, end, state_index, _ = _episode_header(text)
    eol = "\r\n" if lines[state_index].endswith("\r\n") else "\n"
    header = []
    for index in range(1, end):
        if index == state_index:
            header += [f"episode_state: closed{eol}", f"episode_closure_receipt: {receipt_id}{eol}"]
        elif not re.match(r"episode_closure_receipt\s*:", lines[index]):
            header.append(lines[index])
    new_text = "".join([lines[0]] + header + lines[end:])
    scalars, _, _ = split_frontmatter(new_text.replace("\r\n", "\n"))
    if (str(scalars.get("episode_state") or "").strip().lower() != "closed"
            or str(scalars.get("episode_closure_receipt") or "").strip() != receipt_id):
        raise WritebackError(f"planned closure would not parse back; nothing written: {relative}")
    return relative, new_text, hashlib.sha256(before).hexdigest()


def closed_episode(root: Path, relative: str, receipt_id: str) -> dict:
    """Parse a closure back from disk; the effect is recorded only for what actually landed."""
    with open(root / relative, encoding="utf-8", newline="") as handle:
        scalars, _, _ = split_frontmatter(handle.read().replace("\r\n", "\n"))
    if (str(scalars.get("episode_state") or "").strip().lower() != "closed"
            or str(scalars.get("episode_closure_receipt") or "").strip() != receipt_id):
        raise WritebackError(f"written closure could not be parsed back: {relative}")
    return {"path": relative, "episode_state": "closed", "closure_receipt": receipt_id}


def admitted_at_terminal(trajectory: list, transaction_id: str) -> bool:
    """Whether the write of this transaction was decided by the researcher at the terminal; a write whose decision
    cannot be traced counts as hers, so a relay never undoes what it cannot show was relayed."""
    rows = trajectory
    attempts = {row["id"]: row["payload"] for row in rows if row.get("kind") == "attempt"}
    decisions = {row["id"]: row["payload"] for row in rows if row.get("kind") == "decision"}
    states = {decisions.get(attempts.get(row["payload"].get("attempt_id"), {}).get("decision_id"), {}).get("permission_state", "")
              for row in rows if row.get("kind") == "effect" and row["payload"].get("detail", {}).get("transaction_id") == transaction_id
              and not any(c.get("change") == "writeback_rolled_back" for c in row["payload"].get("changes", []))}
    return states != {"invoker_asserted"}


def unbooked_rollback(trajectory: list, transaction_id: str, receipt: dict) -> tuple:
    """(whether the files were rolled back and the ledger does not fully say so, the effect it already has if any).
    The check is a rollback's last row; an undo recorded by `_land` is one effect and complete. Caller holds the lock."""
    rows = [row for row in trajectory if row.get("kind") in {"effect", "check"}]
    effects = [row for row in rows if row["kind"] == "effect"
               and row["payload"].get("detail", {}).get("transaction_id") == transaction_id]
    undone = [row for row in effects if any(c.get("change") == "writeback_rolled_back" for c in row["payload"].get("changes", []))]
    if not isinstance(receipt, dict) or receipt.get("status") != "rolled_back":
        return False, None
    checked = {effect_id for row in rows if row["kind"] == "check" for effect_id in row["payload"].get("supports_effect_ids", [])}
    if any("result" not in row["payload"]["detail"] or row["id"] in checked for row in undone):
        return False, None
    if any(row["payload"]["detail"].get("changes", receipt.get("changes")) != receipt.get("changes") for row in effects if row not in undone):
        raise FilesystemStagingError("filesystem_rollback_invalid")  # not the write the ledger recorded
    return True, undone[-1] if undone else None
