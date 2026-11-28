"""Read-only reminders of the vault check for the habits the workflows describe (see build_public_starter_data.vault_check)."""

from __future__ import annotations

import re
from datetime import date
from typing import Any


def section(text: str, *titles: str) -> str:
    """The body of the first `## <title>` section of a card, or ''."""
    for title in titles:
        match = re.search(rf"^## {re.escape(title)}[^\n]*\n(.*?)(?=^## |\Z)", text, flags=re.M | re.S)
        if match:
            return match.group(1)
    return ""


def vault_reminders(text: str, kind: str, today: date) -> list[tuple[str, dict[str, Any]]]:
    """Read-only reminders for the habits the workflows describe: a correction seen twice can move up as a rule,
    a card keeps one current state, a carry-over does not stay proposed or adopted for more than two weeks."""
    found: list[tuple[str, dict[str, Any]]] = []
    if kind == "style":
        for entry in re.split(r"^- ", section(text, "Corrections seen once", "出现过一次的纠正"), flags=re.M)[1:]:
            seen = " ".join(line for line in entry.splitlines() if re.match(r"\s*- (Seen|出现)[:：]", line))
            days = set(re.findall(r"\d{4}-\d{2}-\d{2}", seen))
            if len(days) > 1:
                found.append(("promote", {"entry": entry.splitlines()[0].strip()[:60], "n": len(days)}))
    states = re.findall(r"^##+ (?:Current state|当前状态)", text, flags=re.M)
    if len(states) > 1 or re.search(r"^##+ [^\n]*(?:[Ss]tate|状态)[^\n]*\d{4}-\d{2}-\d{2}", text, flags=re.M):
        found.append(("state", {}))
    if kind == "weekly_review":
        for row in re.findall(r"^\| (CR-(\d{4}-\d{2}-\d{2})-\d+) \|.*\| ([^|]+?) \|\s*$", section(text, "Carry-overs", "带出"), flags=re.M):
            cid, day, status = row
            if status.strip().lower() in {"proposed", "adopted", "提出", "采纳"} and (today - date.fromisoformat(day)).days > 14:
                found.append(("carry", {"cid": cid, "day": day, "status": status.strip()}))
    return found
