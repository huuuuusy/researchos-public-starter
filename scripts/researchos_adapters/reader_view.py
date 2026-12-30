"""What an agent or a pipe is shown of the work views: today, state, close and recheck.

The researcher's own terminal keeps the whole view. Anyone else gets the same rows, ids, counts and commands, and only
the words ``ros context`` would hand over: a restricted card, judgment or undeclared portfolio field is replaced by a
placeholder, so nothing pending disappears. The data is screened before it is worded, so the text and --json agree.
Words the ledger or Git kept from before are judged by the label the source had then. Free text that paraphrases a
restricted card cannot be recognised here."""

from __future__ import annotations

import dataclasses
import re
import sys

from researchos_kernel.messages import t

from .context_pack import AGENT_MARKERS, DELIVERABLE, aim, host_label, terminal_channel, visible_refs
from .markdown_repo import split_frontmatter
from .sensitivity import declared_sensitivity, recipients, may_reach

# The portfolio field each group value comes from.
GROUP_FIELDS = {"state": "state", "responsibility": "responsibility", "priority": "priority", "deadline": "deadline",
                "deadline_days": "deadline", "target_date": "target_date", "next_step": "next_step"}


def whole_view() -> bool:
    """The researcher reads this in their own terminal: nothing typed or captured by an agent, and no pipe."""
    return terminal_channel()[0] and sys.stdout.isatty()


def declared_words(text: str) -> list:
    return [name.strip() for name in str(split_frontmatter(text)[0].get("context_fields") or "").split(" #", 1)[0].split(",") if name.strip()]


class Reader:
    """One reader of one boundary result. ``whole``: everything is shown and every method returns what it was given."""

    def __init__(self, result, lang: str, asks: dict | None = None, *, snapshot=None, whole: bool | None = None, service: str | None = None, claimed: str = ""):
        self.result, self.snapshot, self.lang = result, snapshot or result.snapshot, lang
        self.whole = whole_view() if whole is None else whole
        self.asks = asks or {}
        self.gap = t(lang, "withheld")
        if self.whole:
            return
        self.agent = AGENT_MARKERS.get(terminal_channel()[2], "") if service is None else service
        aim(self.snapshot, self.agent, *([claimed] if claimed else []))  # ``service``: an executor or a packet, not this session
        label, declared, _ = self.snapshot.portfolio
        self.open_portfolio = host_label(self.snapshot, self.snapshot.portfolio_path, label) in DELIVERABLE
        self.fields = set() if self.open_portfolio or label != "private" or self.snapshot.portfolio_path in self.snapshot.closed else set(declared)
        self.shown = visible_refs(self.snapshot, label)
        self.words = hidden_words(self.snapshot, self.shown)

    def field(self, name: str) -> bool:
        return self.whole or self.open_portfolio or name in self.fields

    def past(self, path: str) -> bool:
        """The card was restricted once: words kept from before may be from then."""
        row = self.snapshot.remembered.get("cards", {}).get(path, {})
        return row.get("was", "") not in {"", "unlabeled", *DELIVERABLE}

    def ref(self, ref: str) -> bool:
        """Whether a reference may be named; one that is gone from the graph by what the ledger remembers of it."""
        if self.whole or ref.startswith("commitment:"):
            return True
        path = ref.partition("#")[0]
        if path in self.snapshot.nodes or path == self.snapshot.portfolio_path or ref.startswith("judgment:"):
            return self.shown(ref)
        row = self.snapshot.remembered.get("cards", {}).get(path, {})
        return row.get("level") in DELIVERABLE and not self.past(path)

    def judged(self, judgment_id: str) -> bool:
        """The same for a judgment id; one that is gone by the card it was last in."""
        if self.whole or judgment_id in self.snapshot.judgments:
            return self.whole or self.shown(f"judgment:{judgment_id}")
        return any(self.ref(path) for path, row in self.snapshot.remembered.get("cards", {}).items() if judgment_id in row["j"])

    def excluded(self, rows: list, asked: dict) -> tuple:
        """(the rows a pack left out, those that may be named). A restricted source is counted, not named, unless the
        caller named it (``asked``: reference to the words they used)."""
        shown = [row if self.ref(ref) else {**row, "ref": asked.get(ref, self.gap)} for row in rows for ref in [row["ref"].removeprefix("outline:")]]
        return shown, [row for row in shown if self.whole or row["ref"] != self.gap]

    def title(self, ref: str) -> str:
        if not self.ref(ref) or ref.startswith("commitment:") and not self.field("title"):
            return ref
        return self.snapshot.title_of(ref if ref.startswith("commitment:") else ref.partition("#")[0])

    def say(self, issue_id: str, summary: str) -> str:
        """The summary of a requirement, or what kind of thing it is when its words are not open."""
        if self.whole:
            return summary
        registered = self.result.requirements.get(issue_id, {})
        subject, rule, finding = registered.get("binding", ""), registered.get("rule_id", ""), self.result.findings.get(issue_id)
        kind, _, name = subject.partition(":")
        if kind == "field":
            cid, _, key = name.partition("#")
            return summary if self.field(key) else t(self.lang, "withheld.field", id=cid, field=key)
        if kind == "access":
            return summary if name not in self.snapshot.access["cards"] or self.ref(name) and not self.past(name) else t(self.lang, "withheld.access")
        if kind in {"rule", "spec", "coverage"}:
            return summary
        if kind == "commitment":
            return summary if self.open_portfolio else t(self.lang, "withheld.commitment", id=name, rule=rule)
        if finding and finding.judgment_id and not self.judged(finding.judgment_id) or not (self.judged(name) if kind == "judgment" else self.shown(subject) or self.ref(subject)):
            return t(self.lang, "withheld.item", rule=rule)
        judgment = self.snapshot.judgments.get(name) if kind == "judgment" else None
        return summary if finding or not self.past(judgment.path if judgment else subject.partition("#")[0]) else f"{subject} · {rule}"

    def _group(self, group: dict) -> dict:
        cid = group.get("commitment_id")
        if cid:
            group = {key: (None if key == "deadline_days" else "") if key in GROUP_FIELDS and not self.field(GROUP_FIELDS[key]) else value
                     for key, value in group.items()}
            if group.get("next_step") == "" and not self.field("next_step") and self.snapshot.commitments[cid].get("next_step"):
                group["next_step"] = self.gap
            group["commitment_title"] = group["commitment_title"] if self.field("title") else cid
        return group

    def _dict(self, row: dict) -> dict:
        if "commitment_title" in row:
            row = self._group(row)
        if "summary" in row and ("issue_id" in row or "ask_id" in row):
            issue = row.get("issue_id") or next((q.get("issue_ids", [""])[0] for ask, q in self.asks.items() if ask.startswith(row["ask_id"])), "")
            said = self.say(issue, row["summary"])
            if said != row["summary"]:
                binding = self.result.requirements.get(issue, {}).get("binding", "")
                step = self.snapshot.commitments[binding[11:]].get("next_step") if binding[11:] in self.snapshot.commitments and self.field("next_step") else ""
                row = {**row, "summary": said}
                if "details" in row:
                    row["details"] = [t(self.lang, "deadline.next", next=step)] if step else [t(self.lang, "withheld.detail")]
                    row["options"] = [option for option in row["options"] if self.scrub(option["action"]) == option["action"]]
            if "due_date" in row and not (self.field("deadline") and self.field("target_date")):
                row = {**row, "due_date": "", "due_days": None}
        elif {"commitment_id", "field"} <= row.keys() and not self.field(row["field"]):
            row = {**row, **{side: self.gap for side in ("before", "after") if row.get(side)}}
        elif {"field", "text", "value"} <= row.keys() and row.get("id") and not self.field(row["field"]):
            row = {**row, "value": "", "text": t(self.lang, "withheld.problem", id=row["id"], field=row["field"])}
        elif {"ref", "change"} <= row.keys():
            row = {**row, "ref": row["ref"] if self.ref(row["ref"]) else self.gap}
            row["title"] = self.title(row["ref"])
        elif {"candidate_id", "conclusion"} <= row.keys() and row["judgment_id"] and not all(
                self.open_portfolio if ref.startswith("commitment:") else self.ref(ref) and not self.past(ref.partition("#")[0]) for ref in [row["target"], *row["basis"]]):
            row = {**row, "judgment_id": self.gap, "conclusion": "", "basis": []}  # a draft may repeat what it was written from
        elif {"object_id", "target"} <= row.keys() and not self.ref(row["target"]):
            row = {**row, "object_id": self.gap}
        elif "judgment_id" in row and "change" in row and not self.judged(row["judgment_id"]):
            row = {**row, "judgment_id": self.gap, **{key: self.gap for key in ("path", "conclusion") if key in row}}
        return row

    def screen(self, value):
        """``value`` as this reader may have it: rows by their subject first, then every mention left in the words."""
        if self.whole:
            return value
        if isinstance(value, dict):
            return {self.scrub(key) if isinstance(key, str) else key: self.screen(each) for key, each in self._dict(value).items()}
        if isinstance(value, (list, tuple)):
            return [self.screen(each) for each in value]
        return self.scrub(value) if isinstance(value, str) else value

    def scrub(self, text: str) -> str:
        return text if self.whole else scrub(text, self.words, self.gap)

    # -- the basis re-check -------------------------------------------------------------------
    def judgment(self, judgment):
        """A judgment as a row may show it: one in a restricted card keeps its place, not its id, words or basis."""
        if self.whole or self.shown(f"judgment:{judgment.id}"):
            return judgment
        return dataclasses.replace(judgment, id=self.gap, fields={"conclusion": self.gap}, basis=())

    def _then(self, ref: str, history, full: str) -> tuple:
        """(whether the earlier text may be shown, the portfolio fields open then). ``full`` is the version it was read
        from; text kept without one is judged by every version of the source on record, the strictest deciding."""
        path = self.snapshot.portfolio_path if ref.startswith("commitment:") else ref.partition("#")[0]
        texts = [full] if full else [text for _, _, text in history.versions.get(path, [])]
        labels = {declared_sensitivity(text) for text in texts}
        reach = all(may_reach(recipients(text), self.agent) for text in texts)
        fields = set.intersection(*(set(declared_words(text)) for text in texts)) if texts else set()
        return bool(texts) and reach and labels <= DELIVERABLE and (bool(full) or not self.past(path)), fields if reach and labels <= {*DELIVERABLE, "private"} else set()

    def sources(self, rows, history):
        """The changed sources of a re-check: a diff is shown only when the source may be read now and could be then."""
        for ref, judged, groups in rows:
            if self.whole:
                yield ref, judged, groups
                continue
            named, commitment = self.ref(ref), ref.startswith("commitment:")
            for group in groups:
                before, fields = self._then(ref, history, group.get("full", ""))
                if commitment and not (self.open_portfolio and before):
                    now = lambda line: (key := re.match(r"[+-]\s*-\s*([\w-]+):", line)) and self.field(key[1]) and (before or key[1] in fields)
                    lines = [line for line in group["changed"] if now(line)]
                    group["changed"] = lines + [f"[{t(self.lang, 'withheld.diff')}]"] * (len(lines) < len(group["changed"]))
                elif group["source"] and not (named and before):
                    group["changed"] = [f"[{t(self.lang, 'withheld.diff')}]"]
                else:
                    group["changed"] = [self.scrub(line) for line in group["changed"]]
                group["blank_only"] = group["blank_only"] and named and before
                group["pins"] = group["pins"] if named else [self.gap]
                group["rows"] = [(self.judgment(j), self._refs(stale)) for j, stale in group["rows"]]
            yield (ref if named else self.gap), [(self.judgment(j), self._refs(stale)) for j, stale in judged], groups

    def _refs(self, refs) -> list:
        return list(dict.fromkeys(ref if self.ref(ref) else self.gap for ref in refs))


def hidden_words(snapshot, shown) -> tuple:
    """(paths and judgment ids that may not be named, with the conclusions of those judgments, longest first;
    the titles the kernel writes in front of such a path). Cards that are gone are known from the ledger."""
    paths = {path for path in snapshot.nodes if not shown(path)}
    gone = {path for path, row in snapshot.remembered.get("cards", {}).items() if path not in snapshot.nodes and path != snapshot.portfolio_path
            and not {row["level"], row.get("was") or row["level"]} <= DELIVERABLE}
    closed = [j for j in snapshot.judgments.values() if not shown(f"judgment:{j.id}")]
    open_words = {j.conclusion for j in snapshot.judgments.values() if j not in closed}
    words = paths | gone | {j.id for j in closed} | {j.conclusion for j in closed if len(j.conclusion) > 5} - open_words
    return sorted(words, key=len, reverse=True), [(snapshot.nodes[path].title, path) for path in paths]


# What a basis writes after a path or a judgment id: a section and the version pin, the pin also behind a closing quote,
# bracket or space. A pinned section may hold any mark; it never runs on into the next reference of the line.
PIN = r"@[0-9A-Fa-f]{7,64}"
PINNED_SECTION = rf"#(?:(?!\.md|judgment:|commitment:|\bj-)[^\n@])*?{PIN}"
LATER_PIN = rf"(?:([`\"”)\]）]*)[ \t]*{PIN})?"


def scrub(text: str, hidden: tuple, gap: str) -> str:
    words, titles = hidden
    for title, path in titles:
        if path in text:
            text = text.replace(f"{title}（{path}", path).replace(f"{title} ({path}", path)
    for word in words:
        if word in text:
            char = r"[\w-]" if "-" in word and "/" not in word else r"[A-Za-z0-9_]"
            section = rf"(?:{PINNED_SECTION}|#[^\s，,、·；;@）)\"`]*)?" if word.endswith(".md") else ""
            before, after = f"(?<!{char})" * word[0].isascii(), f"(?!{char})" * word[-1].isascii()
            text = re.sub(before + re.escape(word) + (section or after) + LATER_PIN, lambda found: gap + (found[1] or ""), text)
    return text
