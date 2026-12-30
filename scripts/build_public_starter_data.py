#!/usr/bin/env python3
# ResearchOS maintenance header.
# English: Builds public-safe demo records from fictional public starter materials and checks a personal vault.
"""
Build public-safe case/demo data from 08_exports/public_starter.

中文：默认读取 public starter 的虚构 case Markdown；用户可以在 config 中关闭 case，使文件保留但不进入 active demo data。
English: By default this reads fictional public starter case Markdown; users can disable cases in config so files remain as reference but no longer enter active demo data.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from researchos_adapters.sensitivity import declared_sensitivity, sensitivity_labels
from researchos_data.repository_layout import PERSONAL_VAULT_LAYER_DIRS
from researchos_data.vault_check_text import VAULT_CHECK_TEXT
from researchos_data.vault_reminders import vault_reminders


ROOT = Path(__file__).resolve().parents[1]
STARTER_DIR = ROOT / "08_exports" / "public_starter"
CONFIG = ROOT / "config" / "researchos.runtime.example.json"
OUTPUT = STARTER_DIR / "generated-public-starter-data.json"
PERSONAL_VAULT_ROOT = ROOT / "personal_vault"
PUBLIC_SAFE_SENSITIVITY = {"public"}
PERSONAL_LAYER_DIRS = PERSONAL_VAULT_LAYER_DIRS
BLOCKED_MARKERS = (
    "corpus/",
    "04_people/",
    "06_active_context/ui-",
)
BOUNDARY_DOC_TYPES = {"export_starter", "checklist", "markdown"}
STARTER_ASSET_TYPES = {
    "card_level_example",
    "demo_material",
    "demo_note",
    "demo_person",
    "demo_project",
    "example_active_context",
    "example_person_profile",
    "example_project_state",
}
AUTO_LOADED_ENTRY_FILES = {"AGENTS.md"}


def public_assistant_modes_for_language(language: str) -> list[dict[str, str]]:
    if language == "zh-CN":
        return [
            {"mode": "新用户向导", "use": "先解释入口、读取顺序和确认边界。"},
            {"mode": "研究整理助手", "use": "把材料整理成卡片、证据和下一步。"},
            {"mode": "系统审计员", "use": "检查公开边界、链接、路径和可复现性。"},
        ]
    return [
        {"mode": "New-user guide", "use": "Explain entry points, reading order, and confirmation boundaries first."},
        {"mode": "Research organizer", "use": "Turn material into cards, evidence, and next actions."},
        {"mode": "System auditor", "use": "Check public boundaries, links, paths, and reproducibility."},
    ]


def has_frontmatter(text: str) -> bool:
    return text.startswith("---\n") and "\n---\n" in text[4:]


def has_displaced_frontmatter(text: str) -> bool:
    lines = text.splitlines()
    return not has_frontmatter(text) and "---" in lines[:10]


def parse_frontmatter(text: str) -> dict[str, Any]:
    if not has_frontmatter(text):
        return {}
    block = text.split("\n---\n", 1)[0].removeprefix("---\n")
    data: dict[str, Any] = {}
    current_list_key: str | None = None
    for raw_line in block.splitlines():
        line = raw_line.rstrip()
        if not line:
            continue
        if current_list_key and line.strip().startswith("- "):
            value = line.strip()[2:].strip().strip('"').strip("'")
            current = data.setdefault(current_list_key, [])
            if isinstance(current, list):
                current.append(value)
            continue
        current_list_key = None
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if value == "":
            data[key] = []
            current_list_key = key
        elif value == "[]":
            data[key] = []
        elif value.startswith("[") and value.endswith("]"):
            inline = value[1:-1].strip()
            data[key] = [part.strip().strip('"').strip("'") for part in inline.split(",") if part.strip()]
        else:
            data[key] = value.strip('"').strip("'")
    return data


def normalize_content_language(value: Any = "en") -> str:
    return "zh-CN" if str(value or "en") in {"zh", "zh-CN", "zh_CN"} else "en"


def normalize_available_content_languages(values: Any = None) -> list[str]:
    raw_values = values if isinstance(values, list) else ["en", "zh-CN"]
    languages = list(dict.fromkeys(normalize_content_language(value) for value in raw_values))
    return languages or ["en", "zh-CN"]


def language_freeze_state(content_language: str, available_languages: Any = None) -> dict[str, Any]:
    active_language = normalize_content_language(content_language)
    languages = normalize_available_content_languages(available_languages)
    if active_language not in languages:
        languages.insert(0, active_language)
    return {
        "active_language": active_language,
        "frozen_languages": [language for language in languages if language != active_language],
        "template_policy": "active_language_only",
        "inactive_language_behavior": "reference_only_do_not_read_by_agent",
        "token_policy": "exclude_frozen_language_templates_from_prompt_context",
        "sync_trigger": "switch_content_language_and_rebuild_generated_data",
    }

def load_case_materials_config() -> dict[str, Any]:
    if not CONFIG.exists():
        return {
            "enabled": True,
            "source": "08_exports/public_starter",
            "disabled_behavior": "keep_files_as_reference_only",
            "content_language": "en",
            "available_content_languages": ["en", "zh-CN"],
            "alternate_language_files": "reference_only_do_not_read_by_agent",
            "agent_language_routing": "selected_language_only",
        }
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    public_config = config.get("public_starter", {})
    case_config = config.get("public_starter", {}).get("case_materials", {})
    return {
        "enabled": bool(case_config.get("enabled", True)),
        "source": str(case_config.get("source", "08_exports/public_starter")),
        "disabled_behavior": str(case_config.get("disabled_behavior", "keep_files_as_reference_only")),
        "content_language": str(public_config.get("content_language", "en")),
        "available_content_languages": list(public_config.get("available_content_languages", ["en", "zh-CN"])),
        "alternate_language_files": str(public_config.get("alternate_language_files", "reference_only_do_not_read_by_agent")),
        "agent_language_routing": str(public_config.get("agent_language_routing", "selected_language_only")),
    }


def agent_summary(text: str) -> str:
    marker = "## Agent Summary"
    if marker not in text:
        return ""
    after = text.split(marker, 1)[1].strip()
    return after.split("\n## ", 1)[0].strip()


def list_value(metadata: dict[str, Any], key: str) -> list[str]:
    value = metadata.get(key, [])
    if isinstance(value, list):
        return [str(item) for item in value]
    if isinstance(value, str):
        return [value]
    return []


def first_heading(text: str) -> str:
    match = re.search(r"^#\s+(.+?)\s*$", text, flags=re.MULTILINE)
    return match.group(1).strip() if match else ""


def record_title(metadata: dict[str, Any], path: Path, text: str) -> str:
    """Resolve the display title used by all public templates.

    Official cards intentionally use type-specific fields such as ``name`` and
    ``project_name``. Falling back through those fields keeps a filled template
    from appearing under its filename in the generated data.
    """
    for key in ("title", "name", "project_name", "display_name"):
        value = str(metadata.get(key, "")).strip()
        if value:
            return value
    return first_heading(text) or path.stem


def record_aliases(metadata: dict[str, Any], path: Path, title: str) -> list[str]:
    values = [
        title,
        str(metadata.get("title", "")),
        str(metadata.get("name", "")),
        str(metadata.get("project_name", "")),
        path.stem,
        path.as_posix(),
    ]
    return list(dict.fromkeys(value.strip() for value in values if value and value.strip()))


def starter_files() -> list[Path]:
    return sorted(path for path in STARTER_DIR.glob("*.md") if path.is_file())


def personal_files(root: Path = ROOT) -> list[Path]:
    """Return agent-readable Markdown in a user's local vault layers.

    The public demo and generated data are intentionally excluded.
    A personal vault may contain internal or local-only cards because the
    resulting projection is written to a git-ignored local data file.
    """
    paths: list[Path] = []
    for layer in PERSONAL_LAYER_DIRS:
        base = root / layer
        if not base.exists():
            continue
        paths.extend(path for path in base.rglob("*.md") if path.is_file())
    # Runtime state (ros ledgers, task packets, runner logs) is never a card; ros excludes it from its graph too.
    return sorted(path for path in paths if not path.relative_to(root).as_posix().startswith("06_active_context/work_state/"))


def language_for_path(path: Path) -> str:
    if path.name.endswith(".zh.md"):
        return "zh-CN"
    counterpart = path.with_name(f"{path.stem}.zh.md")
    if counterpart.exists():
        return "en"
    return "neutral"


def selected_language_files(paths: list[Path], content_language: str) -> list[Path]:
    selected: list[Path] = []
    normalized = normalize_content_language(content_language)
    for path in paths:
        if path.name in {"onboarding-step-by-step.md", "onboarding-step-by-step.zh.md"}:
            selected.append(path)
            continue
        language = language_for_path(path)
        if language == "neutral" or language == normalized:
            selected.append(path)
    return selected


def public_label(text: str) -> str:
    """The declared label. A page without frontmatter is a plain public document; frontmatter that names none is not,
    nor is a page with a label line anywhere else (a header pushed down, or one that is not YAML)."""
    stray = re.search(r"""(?im)^[\s\ufeff]*["']?sensitivity["']?\s*[:=\uff1a]""", text)
    return declared_sensitivity(text) or ("missing" if has_frontmatter(text) or stray else "public")


def validate_public_file(path: Path, text: str, metadata: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    rel = path.relative_to(ROOT)
    if has_displaced_frontmatter(text):
        failures.append(f"{rel}: frontmatter must be the first block before language switches or HTML")
    sensitivity = public_label(text)
    if sensitivity not in PUBLIC_SAFE_SENSITIVITY:
        failures.append(f"{rel}: sensitivity must be public")
    exportable_to = list_value(metadata, "exportable_to") or ["public_template"]
    if "public_template" not in exportable_to:
        failures.append(f"{rel}: must be exportable_to public_template")
    if str(metadata.get("type", "markdown")).strip() not in BOUNDARY_DOC_TYPES:
        for marker in BLOCKED_MARKERS:
            if marker in text:
                failures.append(f"{rel}: contains blocked marker {marker}")
    return failures


def build_public_starter_data(force_cases: bool | None = None, content_language: str | None = None) -> tuple[dict[str, Any], list[str]]:
    case_config = load_case_materials_config()
    if force_cases is not None:
        case_config["enabled"] = force_cases
    if content_language:
        case_config["content_language"] = content_language
    normalized_language = normalize_content_language(case_config.get("content_language", "en"))
    case_config["content_language"] = normalized_language
    case_config["available_content_languages"] = normalize_available_content_languages(
        case_config.get("available_content_languages")
    )
    case_config["language_freeze"] = language_freeze_state(
        normalized_language,
        case_config["available_content_languages"],
    )
    records: list[dict[str, Any]] = []
    failures: list[str] = []
    if case_config["enabled"]:
        all_paths = starter_files()
        for path in all_paths:
            text = path.read_text(encoding="utf-8")
            metadata = parse_frontmatter(text)
            failures.extend(validate_public_file(path, text, metadata))
        for path in selected_language_files(all_paths, normalized_language):
            text = path.read_text(encoding="utf-8")
            metadata = parse_frontmatter(text)
            records.append(
                {
                    "path": str(path.relative_to(ROOT)),
                    "title": record_title(metadata, path, text),
                    "type": str(metadata.get("type", "markdown")),
                    "status": str(metadata.get("status", "reference")),
                    "card_maturity_level": str(metadata.get("card_maturity_level", "")),
                    "project_maturity": str(metadata.get("project_maturity", metadata.get("incubation_maturity", ""))),
                    "relationship_maturity": str(metadata.get("relationship_maturity", "")),
                    "group_level": str(metadata.get("group_level", "")),
                    "sensitivity": public_label(text),
                    "tags": list_value(metadata, "tags"),
                    "exportable_to": list_value(metadata, "exportable_to") or ["public_template"],
                    "agent_summary": agent_summary(text),
                    "case_mode": "active_demo_case",
                    "content_language": language_for_path(path),
                }
            )
    data = {
        "generated_at": date.today().isoformat(),
        "schema_id": "researchos-public-starter-data-v2",
        "source": "08_exports/public_starter",
        "boundary": "fictional_public_demo_only",
        "case_materials": case_config,
        "records": records,
        "record_count": len(records),
    }
    return data, failures


def personal_asset_kind(metadata: dict[str, Any], path: Path) -> str:
    type_value = str(metadata.get("type", "")).lower().replace("_", "-")
    if "reading-note" in type_value or "paper" in type_value:
        return "paper"
    if "person" in type_value or "collaborator" in type_value:
        return "person"
    if "talk" in type_value or "presentation" in type_value:
        return "talk"
    if "project" in type_value or "plan-card" in type_value:
        return "project"
    if type_value in {"", "markdown", "card"}:
        path_value = path.stem.lower().replace("_", "-")
        if "paper" in path_value or "reading-note" in path_value:
            return "paper"
        if "person" in path_value or "collaborator" in path_value:
            return "person"
        if "talk" in path_value:
            return "talk"
        if "project" in path_value:
            return "project"
    return ""


def read_vault_text(path: Path, relative: str, failures: list[str]) -> str | None:
    """A user's own note that is not UTF-8 (a GBK or Latin-1 file, say) is named and skipped, not a traceback."""
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        failures.append(f"{relative}: not UTF-8 text; save it as UTF-8 to include it")
        return None


VAULT_SENSITIVITY = {"public", "internal", "sensitive", "private"}
VAULT_LINK = re.compile(r"\]\(([^)#\s]+\.md)\)")
VAULT_LIST_KEYS = ("related_people", "related_papers", "related_projects", "source_files", "capsule_of", "source_path")



def vault_check(vault: Path, language: str = "en") -> list[str]:
    """Problems a hand-written vault commonly has: broken links, unknown sensitivity labels, empty Agent
    Summaries, trailing comments in frontmatter, direction summaries older than their cards, missing originals.
    It reads only the vault and changes nothing."""
    say = VAULT_CHECK_TEXT["zh-CN" if language == "zh-CN" else "en"]
    problems: list[str] = []
    updated: dict[str, str] = {}
    cards: list[tuple[Path, str, dict[str, Any], str]] = []
    for path in personal_files(vault):
        text = path.read_text(encoding="utf-8", errors="replace")
        if not has_frontmatter(text):
            continue
        relative = path.relative_to(vault).as_posix()
        meta = parse_frontmatter(text)
        cards.append((path, relative, meta, text))
        updated[relative] = str(meta.get("updated", "")).strip()
    for path, relative, meta, text in cards:
        if relative == "06_active_context/research-portfolio.md":
            continue  # the commitment list is checked by ros itself
        for line in text.split("\n---\n", 1)[0].splitlines()[1:]:
            if re.search(r":\s*\S.*\s#\s", line):
                problems.append(say["comment"].format(card=relative, line=line.strip()))
        sensitivity = str(meta.get("sensitivity", "")).strip()
        labels = [label for group in sensitivity_labels(text) for label in group]
        if sensitivity not in VAULT_SENSITIVITY or len(labels) != 1:  # written twice, it is read as the stricter one
            problems.append(say["sensitivity"].format(card=relative, value=sensitivity if len(labels) < 2 else ", ".join(labels)))
        if not agent_summary(text):
            problems.append(say["summary"].format(card=relative))
        for key in VAULT_LIST_KEYS:  # `[a, b]` on one line is the same list as `- a` / `- b` lines
            raw = str(meta.get(key, "")).strip()
            meta[key] = [item.strip(" '\"") for item in raw[1:-1].split(",") if item.strip()] if raw.startswith("[") else meta.get(key)
        targets = [item for key in VAULT_LIST_KEYS for item in (meta[key] if isinstance(meta[key], list) else [meta[key]] if meta[key] else [])]
        for target in targets:
            target = str(target).strip()
            if target.endswith(".md") and not (vault / target).is_file():
                problems.append(say["link"].format(card=relative, target=target))
        for target in VAULT_LINK.findall(text):
            local = unquote(target)  # `with%20space/b.md` names the folder `with space`
            if "://" not in target and not (path.parent / local).resolve().is_file() and not (ROOT / local).is_file():
                problems.append(say["link"].format(card=relative, target=target))
        checked = str(meta.get("last_verified", "")).strip()
        if str(meta.get("type", "")).strip() == "capsule" and checked:
            for source in meta["source_files"] if isinstance(meta["source_files"], list) else []:
                changed = updated.get(str(source).strip(), "")
                if changed and changed > checked:
                    problems.append(say["stale"].format(card=relative, checked=checked, source=source, updated=changed))
        original = re.split(r"[\s（(]", str(meta.get("source", "")).strip(), maxsplit=1)[0]
        if original.startswith(("~/", "/")) and not Path(original).expanduser().exists():
            problems.append(say["original"].format(card=relative, path=original))
        for key, values in vault_reminders(text, str(meta.get("type", "")).strip(), date.today()):
            problems.append(say[key].format(card=relative, **values))
    return problems


def validate_personal_onboarding_outputs(source_root: Path) -> list[str]:
    """Fail visibly when a started onboarding run cannot become indexed assets."""
    intake = source_root / "06_active_context" / "onboarding-intake.md"
    if not intake.exists():
        return []
    failures: list[str] = []
    required = {
        "00_identity/user-card.md": "person",
        "01_knowledge/papers/publication-index.md": "publication_index",
        "01_knowledge/projects/research-profile-synthesis.md": "project",
        "06_active_context/onboarding-intake.md": "onboarding_intake",
        "06_active_context/onboarding-report.md": "onboarding_report",
    }
    for relative, expected_type in required.items():
        path = source_root / relative
        if not path.is_file():
            failures.append(f"personal onboarding output missing: {relative}")
            continue
        text = read_vault_text(path, relative, failures)
        if text is None:
            continue
        if not has_frontmatter(text):
            failures.append(f"personal onboarding output lacks YAML frontmatter: {relative}")
            continue
        metadata = parse_frontmatter(text)
        if str(metadata.get("type", "")).strip() != expected_type:
            failures.append(f"personal onboarding output type must be {expected_type}: {relative}")
        if not agent_summary(text):
            failures.append(f"personal onboarding output lacks a non-empty Agent Summary: {relative}")

    paper_root = source_root / "01_knowledge" / "papers" / "own_papers" / "reading_notes"
    for path in sorted(paper_root.glob("*.md")) if paper_root.is_dir() else []:
        relative = path.relative_to(source_root).as_posix()
        text = read_vault_text(path, relative, failures)
        if text is None or not has_frontmatter(text):
            continue
        metadata = parse_frontmatter(text)
        if str(metadata.get("onboarding_origin", "")).strip() != "researchos_onboarding_v1":
            continue
        if str(metadata.get("type", "")).strip() != "paper":
            failures.append(f"personal onboarding paper type must be paper: {relative}")
        if not agent_summary(text):
            failures.append(f"personal onboarding paper lacks a non-empty Agent Summary: {relative}")
    return failures


def build_personal_vault_data(
    root: Path = ROOT,
    content_language: str | None = None,
    vault_root: Path | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Build a local-only card index from the user's own ResearchOS layers."""
    config = load_case_materials_config()
    normalized_language = normalize_content_language(content_language or config.get("content_language", "en"))
    available_languages = normalize_available_content_languages(config.get("available_content_languages"))
    records: list[dict[str, Any]] = []
    failures: list[str] = []
    source_root = vault_root or root
    for path in selected_language_files(personal_files(source_root), normalized_language):
        text = read_vault_text(path, path.relative_to(source_root).as_posix(), failures)
        if text is None or not has_frontmatter(text):
            continue
        metadata = parse_frontmatter(text)
        asset_kind = personal_asset_kind(metadata, path)
        title = record_title(metadata, path, text)
        records.append(
            {
                "path": str(path.relative_to(root)),
                "title": title,
                "aliases": record_aliases(metadata, path.relative_to(root), title),
                "type": str(metadata.get("type", "markdown")),
                "asset_kind": asset_kind,
                "status": str(metadata.get("status", "reference")),
                "card_maturity_level": str(metadata.get("card_maturity_level", "")),
                "project_maturity": str(metadata.get("project_maturity", metadata.get("incubation_maturity", ""))),
                "relationship_maturity": str(metadata.get("relationship_maturity", "")),
                "group_level": str(metadata.get("group_level", "")),
                "sensitivity": declared_sensitivity(text) or "unlabeled",
                "analysis_state": str(metadata.get("analysis_state", "M1_registered")),
                "tags": list_value(metadata, "tags"),
                "related_people": list_value(metadata, "related_people"),
                "related_projects": list_value(metadata, "related_projects"),
                "agent_summary": agent_summary(text),
                "case_mode": "personal_local_material",
                "content_language": language_for_path(path),
            }
        )
    data = {
        "generated_at": date.today().isoformat(),
        "schema_id": "researchos-personal-vault-data-v1",
        "source": f"{source_root.relative_to(root).as_posix() + '/' if source_root != root else ''}00_identity..06_active_context",
        "vault_root": source_root.relative_to(root).as_posix() if source_root != root else ".",
        "boundary": "local_private_material",
        "case_materials": {
            "enabled": False,
            "source": "08_exports/public_starter",
            "content_language": normalized_language,
            "available_content_languages": available_languages,
            "alternate_language_files": config.get("alternate_language_files", "reference_only_do_not_read_by_agent"),
            "agent_language_routing": config.get("agent_language_routing", "selected_language_only"),
            "language_freeze": language_freeze_state(normalized_language, available_languages),
            "disabled_behavior": "reference_only_in_personal_vault_mode",
        },
        "records": records,
        "record_count": len(records),
    }
    failures.extend(validate_personal_onboarding_outputs(source_root))
    return data, failures


def is_starter_asset(record: dict[str, Any]) -> bool:
    if str(record.get("asset_kind", "")) in {"paper", "person", "project", "talk"}:
        return True
    record_type = str(record.get("type", ""))
    return record_type in STARTER_ASSET_TYPES


def ensure_personal_vault_scaffold(root: Path = PERSONAL_VAULT_ROOT) -> None:
    for relative in (
        "00_identity",
        "01_knowledge/papers/own_papers/reading_notes",
        "01_knowledge/papers/source_files",
        "01_knowledge/projects",
        "04_people/collaborators",
        "06_active_context",
    ):
        (root / relative).mkdir(parents=True, exist_ok=True)


def semantic_payload(data: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in data.items() if key != "generated_at"}


def retain_source_timestamp(data: dict[str, Any], output: Path) -> dict[str, Any]:
    """Keep an unchanged demo source stable across calendar days."""
    try:
        previous = json.loads(output.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return data
    if isinstance(previous, dict) and semantic_payload(previous) == semantic_payload(data):
        timestamp = previous.get("generated_at")
        try:
            date.fromisoformat(timestamp)
        except (TypeError, ValueError):
            return data
        return {**data, "generated_at": timestamp}
    return data


def projection_freshness_failures(data: dict[str, Any], root: Path = ROOT) -> list[str]:
    """Compare the committed generated starter data with what the current source builds."""
    expected = {"08_exports/public_starter/generated-public-starter-data.json": data}
    failures: list[str] = []
    for relative, fresh in expected.items():
        try:
            stored = json.loads((root / relative).read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            failures.append(f"{relative}: unreadable generated artifact ({error})")
            continue
        if not isinstance(stored, dict) or semantic_payload(stored) != semantic_payload(fresh):
            failures.append(f"{relative}: generated artifact is stale against current source")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="Write generated public starter data JSON.")
    mode.add_argument("--check", action="store_true", help="Fail if checked-in public projections differ from source; write nothing.")
    parser.add_argument("--disable-cases", action="store_true", help="Preview/write with case materials disabled, without editing the config file.")
    parser.add_argument("--personal-vault", action="store_true", help="Build a git-ignored local projection from the user's own 00-06 Markdown layers.")
    parser.add_argument("--language", choices=["en", "zh-CN"], help="Select active demo/case language for generated data.")
    args = parser.parse_args()
    if args.check and args.personal_vault:
        parser.error("--check applies to public artifacts, not personal-vault scaffolding")
    if args.personal_vault:
        config = PERSONAL_VAULT_ROOT / "config" / "ros.json"  # the vault's own language, unless --language says otherwise
        language = args.language or (json.loads(config.read_text(encoding="utf-8")).get("language", "en") if config.is_file() else "en")
        if args.write:
            ensure_personal_vault_scaffold()
        data, failures = build_personal_vault_data(root=ROOT, content_language=language, vault_root=PERSONAL_VAULT_ROOT)
        problems, say = vault_check(PERSONAL_VAULT_ROOT, language), VAULT_CHECK_TEXT["zh-CN" if language == "zh-CN" else "en"]
        print(say["counts"].format(records=data["record_count"], assets=sum(1 for record in data["records"] if is_starter_asset(record))))
        print(say["found"].format(n=len(problems)) if problems else say["clean"], *(f"- {item}" for item in problems), sep="\n")
        if failures:
            print(*(f"- {failure}" for failure in failures), sep="\n")
            return 1
        print(say["wrote" if args.write else "dry"])
        return 0
    data, failures = build_public_starter_data(force_cases=False if args.disable_cases else None, content_language=args.language)
    data = retain_source_timestamp(data, OUTPUT)
    starter_asset_count = sum(1 for record in data["records"] if is_starter_asset(record))
    if data["case_materials"]["enabled"] and data["record_count"] and starter_asset_count == 0:
        failures.append("active case materials produced zero starter assets; check frontmatter type metadata")
    print(f"Source: {data['source']}")
    print(f"Cases enabled: {data['case_materials']['enabled']}")
    print(f"Content language: {data['case_materials']['content_language']}")
    print(f"Records: {data['record_count']}")
    print(f"Starter assets: {starter_asset_count}")
    print(f"Output: {OUTPUT.relative_to(ROOT)}")
    if failures:
        print("Public starter data validation failed:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    if args.check:
        failures = projection_freshness_failures(data)
        if failures:
            print("\n".join(failures))
            return 1
        print("Public generated artifacts match current source.")
        return 0
    if args.write:
        OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Wrote public starter data.")
    else:
        print("Dry run only. Pass --write to write the public demo data file.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
