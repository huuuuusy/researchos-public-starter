"""Judgment blocks: the first-class, evidence-bound judgment object (plan v4 §4.1).

    > [!judgment] j-occlusion-scope
    > 结论：先比较遮挡条件下的迁移，不扩大数据集。
    > 依据：01_knowledge/projects/example-project.md@3f2a91c0 · commitment:example-paper@9c1b44e7
    > 适用条件：返修仍在进行；没有新增外部数据
    > 放弃的选项：同步扩充数据集
    > 改了：j-dataset-first · 全部 · 返修只剩两周，扩充来不及
    > 确认：2026-09-20

English keys (Conclusion, Basis, Conditions, Rejected, Changes, Confirmed, Commitment) are
accepted as well. Blocks inside fenced code are examples and are ignored.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date

START = re.compile(r"^>\s*\[!judgment\]\s*([A-Za-z0-9][A-Za-z0-9._-]{0,120})\s*$")
DAY_LIKE = re.compile(r"20\d\d\s*[-/.年]\s*\d")  # a day somebody meant, however it is written
KEY_LINE = re.compile(r"^>\s*([^:：]{1,20})[:：]\s*(.*)$")
REF = re.compile(r"^(?P<ref>[^@\s]+?)(?:@(?P<version>[0-9a-f]{7,64}))?$")
SPLIT = re.compile(r"\s*(?:·|、|，|；|,|;)\s*")
SECTION = "## Judgments"  # the heading `ros admit` writes a card's blocks under
FENCE = re.compile(r"^\s*(```|~~~)")

KEYS = {
    "结论": "conclusion", "conclusion": "conclusion",
    "依据": "basis", "basis": "basis",
    "适用条件": "conditions", "conditions": "conditions",
    "放弃的选项": "rejected", "rejected": "rejected", "rejected options": "rejected",
    "改了": "changes", "changes": "changes",
    "重看": "revisit", "revisit": "revisit",
    "确认": "confirmed", "confirmed": "confirmed",
    "承诺": "commitment", "commitment": "commitment",
    "状态": "status", "status": "status",
}
LABELS_ZH = (("conclusion", "结论"), ("basis", "依据"), ("conditions", "适用条件"),
             ("rejected", "放弃的选项"), ("changes", "改了"), ("revisit", "重看"), ("commitment", "承诺"), ("confirmed", "确认"), ("status", "状态"))
LABELS_EN = (("conclusion", "Conclusion"), ("basis", "Basis"), ("conditions", "Conditions"),
             ("rejected", "Rejected"), ("changes", "Changes"), ("revisit", "Revisit"), ("commitment", "Commitment"), ("confirmed", "Confirmed"), ("status", "Status"))


def iso_date(value: str) -> date | None:
    """A YYYY-MM-DD day; anything else (``2026-12``, words, a day that does not exist) is no date."""
    try:
        return date.fromisoformat(value.strip()) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()) else None
    except ValueError:
        return None


@dataclass(frozen=True)
class BasisRef:
    ref: str
    version: str = ""

    def text(self) -> str:
        return f"{self.ref}@{self.version}" if self.version else self.ref


@dataclass(frozen=True)
class Judgment:
    id: str
    path: str
    line: int
    fields: dict = field(default_factory=dict)
    basis: tuple = ()
    block_hash: str = ""
    raw: str = ""

    @property
    def conclusion(self) -> str:
        return self.fields.get("conclusion", "")

    @property
    def commitment(self) -> str:
        return self.fields.get("commitment", "")

    @property
    def historical(self) -> bool:
        """Kept only as history (``状态：历史``, written by ``ros admit --history``): its basis is not re-checked."""
        return self.fields.get("status", "").strip().lower().startswith(("历史", "history"))

    @property
    def revisit(self) -> tuple:
        return revisit_parts(self.fields.get("revisit", ""))

    @property
    def revisit_date(self) -> date | None:
        """The day the 重看 field ends with (``<condition> · 2027-03-01``), or None when it names a record."""
        return iso_date(self.fields.get("revisit", "").rpartition("·")[2])

    @property
    def changes(self) -> tuple:
        """(earlier judgment ids, whole) of ``改了：<id>[、<id>] · 全部|一处 · <what changed and why>``: whole is True
        when this judgment replaces them, False when only part of them changed, None when the line does not read."""
        parts = [part.strip() for part in self.fields.get("changes", "").split("·", 2)]
        whole = {"全部": True, "all": True, "一处": False, "part": False}.get(parts[1].lower()) if len(parts) == 3 and parts[2] else None
        return tuple(item for item in SPLIT.split(parts[0]) if item), whole

    def to_dict(self) -> dict:
        return {"id": self.id, "path": self.path, "line": self.line, "fields": dict(self.fields),
                "basis": [[b.ref, b.version] for b in self.basis], "block_hash": self.block_hash, "raw": self.raw}

    @classmethod
    def from_dict(cls, data: dict) -> "Judgment":
        return cls(id=data["id"], path=data["path"], line=int(data["line"]), fields=dict(data["fields"]),
                   basis=tuple(BasisRef(r, v) for r, v in data["basis"]), block_hash=data["block_hash"],
                   raw=data.get("raw", ""))


def parse_basis(value: str, unmatched: list | None = None) -> tuple:
    """The references of a basis line; a fragment that fits no reference is appended to ``unmatched``
    (when given) instead of vanishing, so the caller can report it."""
    refs = []
    for part in SPLIT.split(value.strip()):
        part = part.strip().strip("`")
        if not part:
            continue
        match = REF.match(part)
        if match:
            refs.append(BasisRef(match.group("ref"), match.group("version") or ""))
        elif unmatched is not None:
            unmatched.append(part)
    return tuple(refs)


def revisit_parts(value: str) -> tuple:
    """(condition, record) of ``重看：<condition> · <ref@version>`` (probe C, 12-13): what change would make a
    set-aside option worth another look, and the record where the researcher writes whether it holds.
    The record is None when the field names none it can follow, as when it ends with a day (``revisit_date``)."""
    condition, _, last = value.rpartition("·")
    if iso_date(last):
        return condition.strip() or value.strip(), None
    match = REF.match(last.strip().strip("`"))
    if condition.strip() and match:
        return condition.strip(), BasisRef(match.group("ref"), match.group("version") or "")
    return value.strip(), None


def block_hash(lines: list) -> str:
    normalized = "\n".join(line.rstrip() for line in lines).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def parse_judgments(text: str, path: str) -> tuple:
    """Return (judgments, problems). Problems are strings; parsing never raises."""
    judgments, problems = [], []
    lines = text.splitlines()
    in_fence = False
    index = 0
    while index < len(lines):
        line = lines[index]
        if FENCE.match(line):
            in_fence = not in_fence
            index += 1
            continue
        start = None if in_fence else START.match(line)
        if not start:
            index += 1
            continue
        block = [line]
        cursor = index + 1
        while cursor < len(lines) and lines[cursor].lstrip().startswith(">") and not START.match(lines[cursor]):
            block.append(lines[cursor])
            cursor += 1
        fields = {}
        for body in block[1:]:
            match = KEY_LINE.match(body.strip())
            if not match:
                continue
            key = KEYS.get(match.group(1).strip().lower()) or KEYS.get(match.group(1).strip())
            if key:
                fields[key] = match.group(2).strip()
        judgment_id = start.group(1)
        if not fields.get("conclusion"):
            problems.append(f"{path}:{index + 1}: judgment {judgment_id} has no conclusion")
        unmatched = []
        basis = parse_basis(fields.get("basis", ""), unmatched)
        problems.extend(f"{path}:{index + 1}: judgment {judgment_id} basis fragment is not a reference: {part}"
                        for part in unmatched)
        judgments.append(Judgment(
            id=judgment_id, path=path, line=index + 1, fields=fields,
            basis=basis, block_hash=block_hash(block), raw="\n".join(block),
        ))
        ending = fields.get("revisit", "").rpartition("·")[2]
        if DAY_LIKE.search(ending) and "/" not in ending.partition("20")[0] and not judgments[-1].revisit_date:
            problems.append(f"{path}:{index + 1}: judgment {judgment_id} revisit does not end in · YYYY-MM-DD, so that day reminds nobody: {ending.strip()}")
        index = cursor
    return tuple(judgments), tuple(problems)


def lost_line(line: str, seen: set) -> str:
    """Why a line of a judgment block would not survive the block being written again, or "" when it would.
    ``seen`` holds the fields read so far in this block."""
    match = KEY_LINE.match(line.strip())
    key = KEYS.get(match.group(1).strip().lower()) if match else None
    if not key:
        return "is not one of the fields and would be lost; put it in a field, on that field's one line"
    if key in seen:
        return "gives a field a second time; only one would be kept"
    seen.add(key)
    return ""


def draft_problems(text: str) -> tuple:
    """What a draft says that would not be written as it reads. The parser keeps the last value of each known field
    and nothing else, which suits a card; a draft is refused instead, so what is admitted is what was drafted.
    Confirmation and status are never a draft's to fill: ``ros admit`` writes them."""
    problems, lines, in_fence, judgment_id, seen = [], text.splitlines(), False, "", set()
    for number, line in enumerate(lines, 1):
        if FENCE.match(line):
            in_fence, judgment_id = not in_fence, ""
            continue
        start = None if in_fence else START.match(line)
        if start:
            judgment_id, seen = start.group(1), set()
            continue
        if not judgment_id:
            continue
        if not line.strip():
            judgment_id = ""
            continue
        if line.strip() == ">":
            continue
        match = KEY_LINE.match(line.strip())
        if match and KEYS.get(match.group(1).strip().lower()) in {"confirmed", "status"}:
            why = "is written by ros admit, not by a draft; remove it"
        else:
            why = lost_line(line, seen)
        if not why:
            continue
        problems.append(f"line {number}: judgment {judgment_id}: \"{line.strip()[:80]}\" {why}")
    return tuple(problems)


def without_judgments(text: str) -> str:
    """The text a basis on this card pins: no judgment blocks, no blank lines in front of them, and no Judgments
    heading with nothing under it. Admitting a judgment into the card (writeback) adds exactly these, so the
    judgments that already rest on the card keep a current basis."""
    kept, heading, in_fence, in_block = [], -1, False, False  # heading: where an empty Judgments section starts

    def drop_blank_tail() -> None:
        while kept and not kept[-1].strip():
            kept.pop()

    def drop_empty_section() -> None:
        after = kept[heading + 1:]
        del kept[heading:]
        drop_blank_tail()
        kept.extend(after)
    for line in text.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
        in_block = not in_fence and bool(START.match(line) or in_block and line.lstrip().startswith(">"))
        if in_block:
            if START.match(line):
                drop_blank_tail()
            continue
        if heading >= 0 and line.strip():
            if not in_fence and re.match(r"#{1,2} ", line):
                drop_empty_section()
            heading = -1
        if not in_fence and line.rstrip() == SECTION:
            heading = len(kept)
        kept.append(line)
    if heading >= 0:
        drop_empty_section()
    return "\n".join(kept)


def strip_judgments(text: str) -> str:
    """Text with judgment blocks removed, the blank lines around them kept: a card's own version, and what a basis
    on a card pinned before 2026-12-23 (``without_judgments`` since then; both are read as current)."""
    out, lines, in_fence, index = [], text.splitlines(), False, 0
    while index < len(lines):
        line = lines[index]
        if FENCE.match(line):
            in_fence = not in_fence
        if not in_fence and START.match(line):
            index += 1
            while index < len(lines) and lines[index].lstrip().startswith(">") and not START.match(lines[index]):
                index += 1
            continue
        out.append(line)
        index += 1
    return "\n".join(out)


def render_judgment(judgment_id: str, fields: dict, basis: tuple, lang: str = "zh-CN") -> str:
    rows = [f"> [!judgment] {judgment_id}"]
    separator = ": " if str(lang).lower().startswith("en") else "："
    for key, label in (LABELS_EN if str(lang).lower().startswith("en") else LABELS_ZH):
        if key == "basis":
            if basis:
                rows.append(f"> {label}{separator}" + " · ".join(b.text() for b in basis))
            continue
        value = str(fields.get(key, "")).strip()
        if value:
            rows.append(f"> {label}{separator}{value}")
    return "\n".join(rows)


def _basis_rows(snapshot, judgment) -> list:
    """(basis, resolved ref, current version, state) for each basis in order; state is unresolved,
    unpinned (no version recorded), changed (pinned to another version) or current."""
    rows = []
    for basis in judgment.basis:
        ref, version = snapshot.resolve(basis.ref)
        state = ("unresolved" if not ref else "unpinned" if not basis.version
                 else "current" if snapshot.current(ref, version, basis.version) else "changed")
        rows.append((basis, ref, version, state))
    return rows


def relayed_only(judgment, ledger_state) -> bool:
    """This version of the block was admitted only on an agent's relay, never by the researcher at the terminal
    nor confirmed by the researcher since (v1.7: relayed admission is the upstream inlet)."""
    accepted = lambda key: judgment.block_hash in ledger_state.get(key, {}).get(judgment.id, set())
    return accepted("relayed_judgments") and not accepted("own_admitted_judgments") and not accepted("confirmed_judgments")
