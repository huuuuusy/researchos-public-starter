"""What the two sides of a comparison really ran with, against what the comparison sheet says alone changes.

A sheet names, below its table, one saved settings file per run: ``Sides: A `runs/a.json`; B `runs/b.json```.
``ros recheck <card>#<sheet>`` reads those JSON files and lists every setting that differs. It does not judge
whether a difference matters or what counts as success, and a file it cannot read is never a pass. Read-only.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from researchos_kernel.messages import t

SIDES = re.compile(r"^[^\w\n]*(?:两边|Sides)[^\w\n]*?[：:](.*)$", re.MULTILINE)
CHANGES = re.compile(r"^\|[\s*]*(?:只换什么|What alone changes)[\s*]*\|(.*)$", re.MULTILINE)
PINNED = re.compile(r"^(.+?)(?:@([0-9a-f]{8,64}))?$")


def _flat(value: dict, prefix: str = "") -> dict:
    """Every setting under its dotted name, as canonical JSON text, so that 1 and 1.0 agree and true and 1 do not."""
    found = {}
    for key, each in value.items():
        if isinstance(each, dict) and each:
            found.update(_flat(each, f"{prefix}{key}."))
        else:
            found[prefix + key] = json.dumps(each, ensure_ascii=False, sort_keys=True)
    return found


def _number(text: str):
    value = float(text)
    return int(value) if value.is_integer() else value


def _read(root: Path, named: str, lang: str) -> tuple:
    """(settings or None, the name with its present version, what is wrong with it or "")."""
    path, pin = PINNED.match(named).groups()
    try:
        raw = (root / Path(path).expanduser()).read_bytes()
        value = json.loads(raw, parse_float=_number)
    except (OSError, ValueError, RuntimeError):  # a name with no such home, or nesting too deep, is unreadable too
        return None, named, t(lang, "compare.unreadable", path=path)
    if not isinstance(value, dict) or not value:
        return None, named, t(lang, "compare.unreadable", path=path)
    version = hashlib.sha256(raw).hexdigest()
    return _flat(value), f"{path}@{version[:8]}", t(lang, "compare.moved", path=path) if pin and not version.startswith(pin) else ""


def compare_sides(root: Path, reader, target: str, lang: str) -> tuple:
    """(data, text): the settings that differ, split into those the sheet names and those it does not."""
    ref = reader.snapshot.resolve(target)[0] if "#" in target else ""
    if not ref or ref.startswith("commitment:"):
        raise SystemExit(t(lang, "compare.no_sheet", target=target))
    if not reader.ref(ref):
        raise SystemExit(t(lang, "withheld.detail"))
    text = reader.snapshot.text_of(ref)
    sides = [(re.split("`", part)[0].strip(" *，,") or str(number), re.findall(r"`([^`]+)`", part))
             for line in SIDES.findall(text) for number, part in enumerate(re.split("[；;]", line), 1) if "`" in part]
    if len(sides) < 2:
        return {"sheet": ref, "status": "not_comparable"}, t(lang, "compare.no_sides")
    read = [(label, [_read(root, name.strip(), lang) for name in names]) for label, names in sides]
    if wrong := [why for _, runs in read for settings, _, why in runs if settings is None]:
        return {"sheet": ref, "status": "not_comparable", "problems": wrong}, "\n".join([t(lang, "compare.cannot"), *wrong])
    names = [name for row in CHANGES.findall(text) for name in re.findall(r"`([^`]+)`", row)]
    groups = {key: [] for key in ("named", "unnamed", "mixed", "unchanged")}
    found, absent = {}, t(lang, "compare.absent")
    for key in dict.fromkeys(key for _, runs in read for settings, _, _ in runs for key in settings):
        values = [list(dict.fromkeys(settings.get(key, absent) for settings, _, _ in runs)) for _, runs in read]
        if len({value for side in values for value in side}) == 1:
            continue
        found[key] = values
        on_sheet = any(key == name or key.startswith(name + ".") for name in names)
        # Runs of one side may differ in what the sheet names, but two sides must then hold the same values (repeated
        # seeds) or share none (one side cut into slices); a side that partly ran as the other did is always a fault.
        sets = [frozenset(side) for side in values]
        apart = all(one == two or not one & two for one in sets for two in sets)
        mixed = any(len(side) > 1 for side in sets) and not (on_sheet and apart)
        groups["mixed" if mixed else "named" if on_sheet else "unnamed"].append(key)
    groups["unchanged"] = [name for name in names if not any(key == name or key.startswith(name + ".") for key in found)]
    slash, plus = (" / ", "+") if lang == "en" else ("／", "+")
    short = lambda value: value if len(value) <= 40 else value[:18] + "…" + value[-18:]
    shown = {key: f"{key} ({slash.join(plus.join(map(short, side)) for side in values)})" for key, values in found.items()}
    lines = [t(lang, "compare.head", n=len(found), sides=slash.join(label for label, _ in read))]
    lines += [t(lang, f"compare.{kind}", names=("; " if lang == "en" else "；").join(shown.get(key, key) for key in keys))
              for kind, keys in groups.items() if keys]
    moved = [why for _, runs in read for _, _, why in runs if why]
    lines += moved
    if moved or any("@" not in name for _, given in sides for name in given):
        lines.append(t(lang, "compare.pin", sides=("; " if lang == "en" else "；").join(
            f"{label} " + " ".join(f"`{name}`" for _, name, _ in runs) for label, runs in read)))
    return {"sheet": ref, "status": "compared", "differences": found, **groups, "moved": moved}, "\n".join(lines)
