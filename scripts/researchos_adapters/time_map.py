"""The time map behind ``ros map``: one local page drawn from the records as they stand now.

Read-only: it reads the snapshot, the ledger and Git and returns the page; nothing is stored, and no model is called.
A thing is a node (a card, a section, a judgment, a commitment), a step is a version or a decision on its day, and a
relation is only what a card says, kept with the line that says it. Whether a basis is out of date today is decided here, as in the basis recheck; the
page only works out earlier days.

``levels`` holds the sensitivity labels that may be shown (the rule of ``ros context``, Soul §4). A relation to
anything else is counted and never named. This module writes codes; the words, in both languages, are in the page."""

from __future__ import annotations

import json
import os
import re
import sys
import webbrowser
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import date, datetime, timezone
from itertools import zip_longest
from pathlib import Path

from researchos_kernel.atomic_files import atomic_write_text
from researchos_kernel.judgments import _basis_rows, parse_judgments, strip_judgments, without_judgments
from researchos_kernel.ledger import Ledger
from researchos_kernel.messages import t

from .change_view import History, edit_size, local_time
from .context_pack import AGENT_MARKERS, DELIVERABLE, aim, portfolio_sensitivity, terminal_channel, terminal_confirms
from .markdown_repo import (Snapshot, _strip_relations, build_snapshot, card_rows, commitment_basis_text, parse_portfolio,
                            section_text, sha256_text, split_frontmatter)
from .reader_view import declared_words, whole_view
from .sensitivity import declared_sensitivity, header_lists, may_reach, recipients

PAGE = Path(__file__).with_name("time_map.html")
PLACE = "/*DATA*/null"
COMMITMENT_FIELDS = ("question", "next_step", "current_stage")
SOURCE_FIELDS = ("source_files", "source", "source_basis", "source_materials")
DAY = re.compile(r"(\d{4}-)?(?<!\d)[01]\d-[0-3]\d(?!\d)|(\d{4} ?年 ?)?\d{1,2} ?月 ?\d{1,2} ?日")
DECISIONS = {"admit_candidate": "accept", "reconfirm_basis": "keep", "reconfirm_confirmed": "keep",
             "confirm_existing_block": "confirm", "mark_history": "history", "mark_history_confirmed": "history"}


class _Graph:
    """What may be shown now: nodes, relations, and per node how many relations are not drawn."""

    def __init__(self, root: Path, snapshot: Snapshot, levels: set):
        self.root, self.snapshot, self.levels = root, snapshot, levels
        self.nodes, self.edges, self.hidden, self.unmatched = {}, {}, Counter(), Counter()
        label, declared = portfolio_sensitivity(root, snapshot)
        self.portfolio_shown = label in levels
        self.fields = COMMITMENT_FIELDS if self.portfolio_shown else \
            tuple(name for name in COMMITMENT_FIELDS if name in declared) if label == "private" else ()
        self.by_id = defaultdict(list)
        for node in snapshot.nodes.values():
            self.by_id[node.id].append(node.path)
        self._judgments()
        self._cards()

    def shown(self, path: str) -> bool:
        node = self.snapshot.nodes.get(path)
        return node.sensitivity in self.levels and path not in self.snapshot.closed if node else path == self.snapshot.portfolio_path and self.portfolio_shown

    def visible(self, ref: str) -> bool:
        if ref.startswith("judgment:"):
            return self.shown(self.snapshot.judgments[ref[9:]].path)
        if ref.startswith("commitment:"):
            return bool(self.fields)
        return self.shown(ref.partition("#")[0])

    def add(self, ref: str) -> str:
        """The node for a visible ``ref``; a section brings the card it is in."""
        if ref in self.nodes or ref.startswith("judgment:"):
            return ref
        if ref.startswith("commitment:"):
            commitment = self.snapshot.commitments[ref[11:]]
            self.nodes[ref] = {"k": "commitment", "s": commitment.title if self.portfolio_shown else commitment.id, "f": ref,
                               "q": {name: commitment.get(name) for name in self.fields if commitment.get(name)}}
            return ref
        path, _, key = ref.partition("#")
        node = self.snapshot.nodes[path]
        self.nodes[ref] = {"k": "section" if key else node.kind, "s": key or node.title, "f": ref}
        if key:
            self.join(ref, self.add(path), "in")
        return ref

    def join(self, source: str, target: str, relation: str, said: str = "") -> None:
        """``said`` is the line that states the relation; a basis is stated by its judgment."""
        self.edges[(source, target, relation)] = self.edges.get((source, target, relation)) or said

    def _judgments(self) -> None:
        snapshot = self.snapshot
        for judgment in snapshot.judgments.values():
            if not self.shown(judgment.path):
                continue
            me = f"judgment:{judgment.id}"
            node = self.nodes[me] = {"k": "judgment", "s": judgment.conclusion, "f": f"{judgment.path}:{judgment.line}"}
            home = judgment.path
            if home == snapshot.portfolio_path:
                home = f"commitment:{snapshot.commitment_for_judgment(judgment)}"
            if home in snapshot.nodes or home[11:] in snapshot.commitments:
                self.join(me, self.add(home), "in")
            for _, ref, _, state in _basis_rows(snapshot, judgment):  # today's verdict, as in the basis recheck
                if ref and self.visible(ref):
                    self.join(me, self.add(ref), "basis")
                    if state != "current":
                        node.setdefault("m", {})[ref] = state
                    continue
                self.hidden[me] += 1  # not named, but counted, and today's verdict on it is kept
                node["x"] = node.get("x", 0) + 1
                if state != "current":
                    node["y"] = node.get("y", 0) + 1

    def _find(self, value: str, path: str) -> str:
        """The card a frontmatter value names, by path or by a unique id; "" when none does. Nothing is guessed."""
        for candidate in (os.path.normpath(os.path.join(os.path.dirname(path), value)), value):
            if candidate in self.snapshot.nodes:
                return candidate
        hits = self.by_id.get(value.split(":")[-1], [])
        return hits[0] if len(hits) == 1 else ""

    def _lines_that_link(self, path: str, text: str) -> dict:
        """The first line of the body that says something about each card it links to, as it reads, cut around the link.
        A line of links alone says nothing: the line that introduces the list goes with it, or it is left empty."""
        found, lead = {}, ""
        for line in split_frontmatter(text)[2].splitlines():
            bare = not re.search(r"[^\W\d_]", re.sub(r"\[[^\]]*\]\([^)]*\)", "", line))
            if re.search(r"[：:]\s*$", line) or line.startswith("#"):
                lead = "" if line.startswith("#") else plain(line)
            for link in re.finditer(r"\[([^\]]*)\]\(([^)#\s]+\.md)[^)]*\)", line):
                target = os.path.normpath(os.path.join(os.path.dirname(path), link[2]))
                if target != path and target in self.snapshot.nodes and not found.get(target):
                    if bare:
                        found[target] = lead + link[1] if lead else ""
                        continue
                    said, at = plain(line), max(0, len(plain(line[:link.start()])) - 60)
                    found[target] = ("…" if at else "") + said[at:at + 160] + ("…" if at + 160 < len(said) else "")
        return found

    def _body_relation(self, path: str, text: str, target: str) -> str:
        """The two kinds of link in a body that are relations: a talk to a paper it uses, and a record of outside
        citations to the paper cited. Other links are mostly directories, and would only make the map denser."""
        here, there = self.snapshot.nodes[path], self.snapshot.nodes[target]
        if there.kind != "paper":
            return ""
        if here.kind == "talk":
            return "uses"
        number = split_frontmatter(text)[0].get("paper_id", "")
        return "cited" if number and here.kind == "paper" and os.path.basename(target).startswith(f"{number}_") else ""

    def _cards(self) -> None:
        paths = [path for path in self.snapshot.nodes if self.shown(path)]
        for path in paths:
            text = (self.root / path).read_text(encoding="utf-8")
            lines = self._lines_that_link(path, text)
            for name, values in header_lists(text).items():
                relation = "source" if name in SOURCE_FIELDS else \
                    "related" if name.startswith("related") or name == "canonical_project" else ""
                for value in values if relation else ():
                    target = self._find(value, path)
                    if not target:
                        self.unmatched[path] += 1
                    elif target != path and self.shown(target):
                        self.join(self.add(path), self.add(target), relation, lines.get(target, ""))
                    elif target != path:
                        self.hidden[path] += 1
            for target, line in lines.items():
                relation = self._body_relation(path, text, target)
                if relation and not any((path, target, each) in self.edges for each in ("source", "related")):
                    if self.shown(target):
                        self.join(self.add(path), self.add(target), relation, line if relation == "uses" else "")
                    else:
                        self.hidden[path] += 1
        for row in card_rows(self.snapshot, paths) if self.fields else ():
            for commitment in row["commitments"]:
                self.join(self.add(row["path"]), self.add(f"commitment:{commitment}"), "part")


def edit_words(before: str, after: str, most: int = 3) -> list:
    """The first few changed sentences as [was, is], each cut to where they differ; "" when one was only added or taken
    away. A changed title or heading comes first. A sentence in which only a date moved is left out."""
    lines = before.splitlines(), after.splitlines()
    same = set(lines[0]) & set(lines[1])  # only a line that changed is taken apart into sentences
    old, new = ([each for line in side for each in ([line] if line in same else re.split(r"(?<=[。；])|(?<=[.;])\s+", line))
                 if each.strip()] for side in lines)
    plus, minus = Counter(new) - Counter(old), Counter(old) - Counter(new)
    hunks, sides = {}, ((old, minus, 0), (new, plus, 1))
    for lines, moved, side in sides:
        place = 0  # how many unchanged lines stand before this one: the same place holds what was and what is
        for line in lines:
            if line in moved:  # as in edit_size, one that only changed its place does not count
                hunks.setdefault(place, ([], []))[side].append(line)
            else:
                place += 1
    rows = [(was, now) for _, hunk in sorted(hunks.items()) for was, now in zip_longest(*hunk, fillvalue="")]
    rows.sort(key=lambda row: not re.match(r"^(title:|#{1,6}\s)", row[1] or row[0]))
    return [pair for row in rows if (pair := _where_they_differ(*map(plain, row)))][:most]


def plain(line: str) -> str:
    """A line of Markdown as it reads: links by their words, no marks."""
    line = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", line)
    return re.sub(r"^\s*(#{1,6}|[-*>]|\d+\.)\s+|\*+|`", "", line).strip()


def _where_they_differ(was: str, now: str, around: int = 18, most: int = 90) -> list:
    if DAY.sub("", was) == DAY.sub("", now):
        return []
    head = len(os.path.commonprefix([was, now]))
    tail = len(os.path.commonprefix([was[head:][::-1], now[head:][::-1]]))
    start = max(0, head - around)
    def cut(text: str) -> str:
        end = min(len(text) - tail + around, start + most) if was and now else most
        return ("…" if start and text else "") + text[start:end] + ("…" if end < len(text) else "")
    return [cut(was), cut(now)]


def _past_allowed(text: str) -> bool:
    """Today's permission cannot widen the audience of an earlier revision."""
    return whole_view() or may_reach(recipients(text), AGENT_MARKERS.get(terminal_channel()[2], ""), declared_sensitivity(text))


def _card_steps(ref: str, versions: list, levels: set) -> list:
    """One step per version a basis could have pinned. ``h`` holds its digests under today's rule and the one before.
    ``s`` holds the changed words, only when both versions were themselves labelled as what may be shown."""
    key, steps, last, before_shown = ref.partition("#")[2], [], None, False
    for when, revision, text in versions:
        now, before = (section_text(text, key, strip) if key else _strip_relations(strip(text))
                       for strip in (without_judgments, strip_judgments))
        if now is None:
            continue
        marks = {sha256_text(each)[:16] for each in (now, before)}
        if now == last:
            before_shown = before_shown and _past_allowed(text) and declared_sensitivity(text) in levels  # only blank lines differ: the same version, under either digest
            steps[-1]["h"] = sorted(marks.union(steps[-1]["h"]))
            continue
        shown = declared_sensitivity(text) in levels and _past_allowed(text)
        steps.append({"t": when, "n": ref, "k": "version", "w": "first" if last is None else "edit", "who": "card",
                      "rev": revision, "h": sorted(marks), **({} if last is None or not (shown and before_shown) else {"a": edit_size(last, now)}),
                      **({"s": edit_words(last, now)} if last is not None and shown and before_shown else {})})
        last, before_shown = now, shown
    return steps


def _commitment_steps(refs: list, fields: tuple, versions: list) -> list:
    """The declared fields of each commitment as they changed. A change of any other field is a step without its content."""
    steps, last, parsed = [], {}, {}
    wanted = {ref[11:] for ref in refs}
    for when, revision, text in versions:
        blocks = {}  # words from before a field was declared stay out of a page an agent draws
        label = declared_sensitivity(text)
        then = fields if whole_view() else ()
        if not whole_view() and _past_allowed(text):
            then = fields if label in DELIVERABLE else declared_words(text) if label == "private" else ()
        for block in re.split(r"^(?=### )", text, flags=re.MULTILINE):
            if block not in parsed:  # most blocks are the same in most versions
                parsed[block] = [(cid, sha256_text(commitment_basis_text(block))[:16],
                                  {name: each.get(name) for name in fields if each.get(name)})
                                 for cid, each in parse_portfolio(block).items() if cid in wanted]
            for cid, mark, said in parsed[block]:
                blocks[cid] = (mark, {name: value for name, value in said.items() if name in then})
        for cid, now in blocks.items():
            before = last.get(cid)
            if now != before:
                said = {name: value for name, value in now[1].items() if not before or before[1].get(name) != value}
                steps.append({"t": when, "n": f"commitment:{cid}", "k": "version", "w": "said" if said else "unsaid",
                              "who": "portfolio", "rev": revision, "h": [now[0]], "a": said})
                last[cid] = now
    return steps


def _judgment_steps(graph: _Graph, history: History, ledger: Ledger) -> list:
    """The decisions the ledger holds, and the changes of a block that no decision explains."""
    snapshot, rows = graph.snapshot, ledger.trajectory()
    requirements = ledger.requirements(rows)
    decided, stopped, steps = defaultdict(list), defaultdict(set), []
    for row in rows:
        payload = row["payload"]
        detail, need = payload.get("detail") or {}, requirements.get(payload.get("issue_id", ""), {})
        if row["kind"] == "decision" and detail.get("how") in DECISIONS and not detail.get("action"):
            decided[detail.get("object_id")].append((local_time(row["at"]), DECISIONS[detail["how"]], payload["permission_state"]))
        if row["kind"] == "issue_transition" and payload["to"] == "cancelled" and need.get("rule_id") == "basis_recheck":
            stopped[need["binding"].partition(":")[2]].add(local_time(row["at"]))
    for me in [ref for ref in graph.nodes if ref.startswith("judgment:")]:
        jid = me[9:]
        path = snapshot.judgments[jid].path
        since, last = datetime.min.replace(tzinfo=timezone.utc), None

        def step(when, word, who, revision="", pins=None):
            steps.append({"t": when, "n": me, "k": "decision", "w": word, "who": who, "rev": revision,
                          "c": last[1], "off": last[2], "p": pins})

        for when, revision, text in history.versions[path]:
            block = next((each for each in parse_judgments(text, path)[0] if each.id == jid), None)
            if not block:
                continue
            pins = {snapshot.resolve(basis.ref)[0]: basis.version for basis in block.basis}
            if not whole_view() and (declared_sensitivity(text) not in graph.levels or not _past_allowed(text)):
                since, last = when, None
                continue
            before, last = last, ({ref: pin for ref, pin in pins.items() if ref in graph.nodes},
                                  block.conclusion, block.historical)
            here = [row for row in decided[jid] if since < row[0] <= when]
            for index, (moment, word, who) in enumerate(here):
                # Several decisions before one commit: the card kept only the versions of the last one.
                step(moment, word, who, pins=last[0] if index == len(here) - 1 or before == last else None)
            if not here and last != before:
                step(when, "write" if before is None else "conclusion" if before[1] != last[1] else "pins", "direct",
                     revision, last[0])
            since = when
        if last:
            for moment, word, who in [row for row in decided[jid] if row[0] > since]:
                step(moment, word, who, pins=last[0])
        steps += [{"t": moment, "n": me, "k": "stop", "w": "stop", "who": "researcher_decision"} for moment in sorted(stopped[jid])]
    return steps


def _area(ref: str, node: dict, areas: dict) -> str:
    """The configured area whose longest path prefix matches, else the kind of the thing."""
    source = node["f"]
    hits = [(len(prefix), name) for name, prefixes in areas.items() for prefix in prefixes if source.startswith(prefix)]
    return max(hits)[1] if hits else "" if areas else node["k"]


def build_map(root: Path, config: dict, snapshot: Snapshot, ledger: Ledger, target: str = "", *,
              levels=frozenset(DELIVERABLE), today: date | None = None) -> dict | None:
    """Everything the page draws, or None when nothing may be shown, or not ``target``."""
    graph = _Graph(root, snapshot, set(levels))
    start = ""
    if target:
        start = target if target in graph.nodes else f"judgment:{target}" if f"judgment:{target}" in graph.nodes else \
            snapshot.resolve(target)[0]
        if start not in graph.nodes:
            if not start or not graph.visible(start):
                return None
            graph.add(start)  # nothing is related to it yet; its own history can still be opened
    if not graph.nodes:
        return None
    commitments = [ref for ref in graph.nodes if ref.startswith("commitment:")]
    cards = [ref for ref in graph.nodes if not ref.startswith(("commitment:", "judgment:"))]
    paths = {ref.partition("#")[0] for ref in cards} | {snapshot.judgments[ref[9:]].path for ref in graph.nodes if ref.startswith("judgment:")}
    history = History(root, sorted(paths | ({snapshot.portfolio_path} if commitments else set())))
    steps = _judgment_steps(graph, history, ledger)
    for ref in cards:
        steps += _card_steps(ref, history.versions[ref.partition("#")[0]], graph.levels)
    if commitments:
        steps += _commitment_steps(commitments, graph.fields, history.versions[snapshot.portfolio_path])
    steps.sort(key=lambda step: (step["t"], step["k"] == "decision"))
    for step in steps:
        step["d"] = step.pop("t").date().isoformat()
    areas = config.get("map_areas") or {}
    for ref, node in graph.nodes.items():
        node["a"] = _area(ref, node, areas)
    order = [*areas, ""] if areas else dict.fromkeys(node["a"] for node in graph.nodes.values())
    return {"nodes": graph.nodes, "edges": [[*edge, said] for edge, said in graph.edges.items()], "steps": steps, "start": start,
            "hidden": graph.hidden, "unmatched": graph.unmatched.total(),
            "apart": len(snapshot.commitments) - len(commitments), "areas": [name for name in order if any(
                node["a"] == name for node in graph.nodes.values())],
            "today": (today or date.today()).isoformat(), "at": datetime.now().strftime("%Y-%m-%d %H:%M")}


def map_page(data: dict, lang: str) -> str:
    """The self-contained page: the template with the data in place; no address is loaded from it."""
    text = json.dumps({**data, "lang": lang}, ensure_ascii=False).replace("<", "\\u003c")
    return PAGE.read_text(encoding="utf-8").replace(PLACE, text)


@contextmanager
def drawn_map(root: Path, config: dict, ledger: Ledger, target: str, *, today: date, show: bool):
    """Draw the page, open it, and yield (data, text) for the terminal.

    Sensitive content is drawn only after the researcher's own answer in this terminal. Such a page is deleted once
    they have looked at it, because an agent could read a file left in the repository."""
    lang, page = config["language"], root / config["runtime_dir"] / "map.html"
    page.unlink(missing_ok=True)  # an earlier one may hold sensitive content, if its terminal was closed on it
    snapshot = build_snapshot(root, config)[0]
    if not whole_view():
        aim(snapshot, AGENT_MARKERS.get(terminal_channel()[2], ""))
    labels = Counter(node.sensitivity for node in snapshot.nodes.values())
    held, withheld = labels["sensitive"], sum(n for label, n in labels.items() if label not in DELIVERABLE | {"sensitive"})
    whole = bool(held) and terminal_confirms("", "", "", lang, ask=t(lang, "map.ask", n=held))
    data = build_map(root, config, snapshot, ledger, target, levels=DELIVERABLE | ({"sensitive"} if whole else set()), today=today)
    rest = (t(lang, "map.held", n=held) if held and not whole else "") + ("\n" + t(lang, "cards.withheld", n=withheld) if withheld else "")
    if data is None:
        raise SystemExit(t(lang, "map.nothing", target=f" ({target})" if target else "") + rest)
    try:
        atomic_write_text(page, map_page(data, lang))
        opened = show and webbrowser.open(page.resolve().as_uri())
        counts = {"nodes": len(data["nodes"]), "relations": len(data["edges"]), "steps": len(data["steps"]),
                  "not_drawn": data["hidden"].total()}
        yield {"page": str(page), "opened": opened, "sensitive_shown": whole, "sensitive_cards_not_shown": 0 if whole else held,
               "withheld_cards": withheld, **counts}, \
            t(lang, "map.drawn", page=page, **counts) + rest
        if whole:
            sys.stderr.write(t(lang, "map.close"))
            sys.stderr.flush()
            sys.stdin.readline()
    finally:
        if whole:
            page.unlink(missing_ok=True)
