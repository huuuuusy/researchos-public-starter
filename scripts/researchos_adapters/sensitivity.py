"""The one reading of a card's ``sensitivity`` label (Soul §4).

Everything that decides whether text may leave — ros context, safe export, the chat pack, the public-release
checks — reads the label here, so the same card never has two answers. A label written twice, nested, commented
or broken over lines can make a card stricter; it never makes it more open.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict

LEVELS = ("public", "internal", "sensitive", "private")  # from the most open to the strictest
OLDER = ("public_safe", "local_only", "local-only", "not_exportable", "no-export", "no_export")  # still read, not ordered
CONFLICT = "unrecognized"  # two readings that no order settles, or a label that does not read: no reader delivers it
_KEY = re.compile(r"""^(["']?)(sensitivity)\1(\s*):\s*(.*)$""", re.IGNORECASE)
_WORDS = "|".join(re.escape(word) for word in LEVELS + OLDER)
# The word where a key may stand: at the start of a line or an item, or after a bracket or comma. "=" and a missing colon count.
_ANYWHERE = re.compile(rf"""(?:^|[{{\[,?]|^(?:-\s+)+|[!&]\S*\s)\s*["']?sensitivity["']?\s*(?:[:=]|$|\s(?=(?:{_WORDS})\b))""", re.IGNORECASE)
_KNOWN = re.compile(rf"""(?:^|[,\[\]{{}}:=]|-\s)\s*(?:[&!|>]\S*\s+)*["'(]*({_WORDS})(?![\w-])""", re.IGNORECASE)


def _label(value: str) -> str:
    value = re.split(r"(?:^|\s)#", value, maxsplit=1)[0].strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1].strip()
    return value.lower() or CONFLICT


def _plain(line: str) -> str:
    """The line with full-width signs as ASCII and characters that do not show removed; a full-width # stays text."""
    line = unicodedata.normalize("NFKC", line.replace("\uff03", "\0"))
    return "".join(char for char in line if unicodedata.category(char) != "Cf")


def _known(value: str) -> list:
    """Every known label where a value may start; an alias or an explicit key cannot be read here."""
    return [found.lower() for found in _KNOWN.findall(value)] + [CONFLICT] * value.lstrip(" [\"'").startswith("*")


def sensitivity_labels(text: str) -> tuple:
    """(top-level labels, labels directly under a top-level ``metadata:``, labels nested anywhere else).
    Elsewhere ``sensitivity`` may be a word of the research itself, so only a known label counts there. This is no
    YAML parser: what is written in an unusual way is read as strictly as its words allow, or as a conflict."""
    lines = text.removeprefix("\ufeff").splitlines()
    top, skill, nested = [], [], []
    if not lines or not lines[0].startswith("---"):
        return top, skill, nested
    parent, child_indent, held, held_indent, closed = "", None, None, 0, False
    for written in lines[1:]:
        if written.rstrip() == "---":
            closed = True
            break
        line = _plain(written)
        body = line.strip()
        if not body or body.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        match, places = _KEY.match(body), list(_ANYWHERE.finditer(body))
        if held is not None and not places:
            if indent > held_indent or (held is nested and body.startswith("- ") and indent == held_indent):
                held += _known(body) if held is nested else [CONFLICT]  # the label goes on over the next line
            else:
                held = None
        if places:
            clean = bool(match) and len(places) == 1
            if indent == 0 and places[0].start() == 0 and body[0] in "sS\"'":
                held = top
                top.append(_label(written.partition(":")[2]) if clean and written.startswith("sensitivity:") else CONFLICT)
            elif clean and parent == "metadata" and indent == (indent if child_indent is None else child_indent):
                held = skill
                skill.append(_label(match.group(4)))
            else:
                held = nested
                for place in places:
                    nested += [CONFLICT] if "?" in place.group() else _known(body[place.end():])
            held_indent = indent
        if indent == 0:
            parent, child_indent = body[:-1] if body.endswith(":") else "", None
        elif child_indent is None:
            child_indent = indent
    if (top or skill or nested) and (not closed or lines[0].rstrip() != "---"):
        top.append(CONFLICT)
    return top, skill, nested


def declared_sensitivity(text: str, skill_metadata: bool = False) -> str:
    """The label ``text`` declares, lower case, or "" when it declares none. The top level decides; a label anywhere
    else only tightens it. ``skill_metadata``: a card without one may declare it under ``metadata:``, as Agent Skills do."""
    top, skill, nested = sensitivity_labels(text)
    if not top and not (skill_metadata and skill):
        return CONFLICT if any(label not in LEVELS[:2] for label in skill + nested) else ""
    found = set(top + skill + nested)
    if len(found) == 1:
        return found.pop()
    return max(found, key=LEVELS.index) if found <= set(LEVELS) else CONFLICT


def header_lists(text: str) -> dict:
    """Top-level frontmatter fields as lists of values, whether written on one line or as bullets."""
    found, key = defaultdict(list), None
    if text.startswith("---"):
        for line in text[3:text.find("\n---", 3)].splitlines():
            pair, item = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", line), re.match(r"^\s*-\s+(.*)", line)
            if pair:
                key, value = pair[1], pair[2].strip()
                found[key] += value.strip("[]").split(",") if value.startswith("[") else [value]
            elif item and key:
                found[key].append(item[1])
    return {name: [value.split(" #")[0].strip().strip("\"'") for value in values if value.strip()]
            for name, values in found.items()}


# The exact names a service goes by, and the name a card uses for it in ``exportable_to``.
SERVICES = {"claude": "claude", "claude_code": "claude", "codex": "codex", "chatgpt": "chatgpt", "gemini": "gemini", "gemini_cli": "gemini"}
CLOSED_POLICIES = {"no_export", "local_only", "internal_only"}


_LIMIT = re.compile(r"""(?:^|[{,?-])\s*["']?(exportable[_-]to|export[_-]policy)["']?\s*[:=]""", re.IGNORECASE)


def named_recipients(text: str) -> list | None:
    """The names in ``exportable_to``, None when the card has no such line. Written twice, only what every one of them
    names counts; written in a way that does not read, nobody."""
    if not text.startswith("---"):
        return None
    header = text[3:text.find("\n---", 3)]
    if any(_LIMIT.search(line) and not re.match(r"(?:exportable_to|export_policy):", written) for written in header.splitlines()
           if not (line := _plain(written).strip()).startswith("#")):
        return []
    written = [{value.strip("[]\"' ").lower() for value in header_lists(f"---\n{part}\n---\n").get("exportable_to", [])}
               for part in re.split(r"(?m)^(?=exportable_to:)", header)[1:]]
    return sorted(set.intersection(*written)) if written else None


def recipients(text: str) -> list | None:
    """Who a card may go to: None when it writes no limit, [] when it goes nowhere (an ``export_policy`` can close it).
    ``public_template`` lets a card into the public templates; only a card that is public already is for anyone by it."""
    if any(value.lower().replace("-", "_") in CLOSED_POLICIES for value in header_lists(text).get("export_policy", [])):
        return []
    names = named_recipients(text)
    return None if names and "public_template" in names and declared_sensitivity(text) == LEVELS[0] else names


def may_reach(to: list | None, service: str, label: str = "") -> bool:
    """Whether a card with this limit and label may go to ``service``. A written limit is the whole list: a card for a
    collaborator, for nobody, or for another service goes to no assistant, and a service that is unknown or only looks
    like a listed one is not listed. Without a limit, the session on this machine (no name, or a known assistant's) and a
    confirmed provider read on as before; anyone else who is named gets what is public."""
    named = service.removeprefix("session_agent:")
    if to is None:
        return named in {"", *SERVICES} or named.startswith("provider:") or label == LEVELS[0]
    return SERVICES.get(named.removeprefix("provider:"), "") in to
