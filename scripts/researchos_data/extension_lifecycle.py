# ResearchOS maintenance header.
# 中文：ResearchOS 本地扩展生命周期；只把仓库内随附的扩展示例装进 Git 忽略的 config/extensions.local，不安装任意远程代码。
# English: Local ResearchOS extension lifecycle; installs bundled extension examples into the Git-ignored config/extensions.local and never installs arbitrary remote code.

"""Safe install, enable, disable, and uninstall operations for bundled task-extension examples."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from researchos_data.extension_governance import DEPLOYMENT_MODE
from researchos_data.task_extensions import (
    TaskExtensionError, _descriptor_data, upgrade_legacy_strings, validate_extension_files,
)
from researchos_kernel.atomic_files import atomic_write_bytes, atomic_write_json


EXTENSION_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")
EXAMPLE_DIR = Path("config/extensions")
LOCAL_DIR = Path("config/extensions.local")


class ExtensionLifecycleError(ValueError):
    """Raised when a local extension lifecycle action would be unsafe or ambiguous."""


@dataclass(frozen=True)
class BundledExtension:
    extension_id: str
    source: Path
    target: Path
    manifest: dict[str, Any]


def _read_json(path: Path) -> dict[str, Any]:
    # Installed copies and baselines may still carry pre-v1.8 strings; compare them in v1.8 form.
    value = upgrade_legacy_strings(json.loads(path.read_text(encoding="utf-8")))
    if not isinstance(value, dict):
        raise ExtensionLifecycleError(f"{path}: descriptor root must be an object")
    return value


def _normalized_without_enabled(manifest: dict[str, Any]) -> dict[str, Any]:
    normalized = {key: value for key, value in manifest.items() if key != "enabled"}
    governance = normalized.get("governance")
    # deployment_mode is defaulted by the validator; a copy that spells it out is still the same descriptor.
    if isinstance(governance, dict) and governance.get("deployment_mode") == DEPLOYMENT_MODE:
        normalized["governance"] = {key: value for key, value in governance.items() if key != "deployment_mode"}
    return normalized


def _baseline_path(extension: BundledExtension) -> Path:
    # Non-descriptor suffix keeps installation metadata out of extension discovery.
    return extension.target.with_suffix(".installed-baseline")


def _managed(extension: BundledExtension, current: dict[str, Any]) -> bool:
    baseline = _baseline_path(extension)
    expected = _read_json(baseline) if baseline.is_file() else extension.manifest
    return _normalized_without_enabled(current) == _normalized_without_enabled(expected)


def _local_name(source: Path) -> str:
    suffix = ".example.json"
    return f"{source.name[:-len(suffix)]}.json" if source.name.endswith(suffix) else source.name


def bundled_extensions(root: Path) -> list[BundledExtension]:
    root = root.resolve()
    bundled: list[BundledExtension] = []
    seen: set[str] = set()
    for source in sorted((root / EXAMPLE_DIR).glob("*.example.json")):
        try:
            manifest = _descriptor_data(root, source)
        except TaskExtensionError as error:
            raise ExtensionLifecycleError(str(error)) from error
        if not isinstance(manifest, dict):
            raise ExtensionLifecycleError(f"{source}: descriptor root must be an object")
        extension_id = str(manifest.get("id") or "").strip()
        if not EXTENSION_ID_PATTERN.fullmatch(extension_id):
            raise ExtensionLifecycleError(f"{source}: example id must use lower_snake_case")
        if extension_id in seen:
            raise ExtensionLifecycleError(f"bundled example id is ambiguous: {extension_id}")
        seen.add(extension_id)
        bundled.append(BundledExtension(
            extension_id=extension_id,
            source=source,
            target=root / LOCAL_DIR / _local_name(source),
            manifest=manifest,
        ))
    return bundled


def bundled_extension(root: Path, extension_id: str) -> BundledExtension:
    normalized = str(extension_id or "").strip()
    if not EXTENSION_ID_PATTERN.fullmatch(normalized):
        raise ExtensionLifecycleError("extension id must use lower_snake_case")
    matches = [item for item in bundled_extensions(root) if item.extension_id == normalized]
    if not matches:
        raise ExtensionLifecycleError(f"unknown bundled extension example: {normalized}")
    return matches[0]


def extension_title(extension: BundledExtension, language: str = "zh-CN") -> str:
    locales = extension.manifest.get("task", {}).get("locales", {})
    locale = locales.get(language) or locales.get("en") or {}
    return str(locale.get("name") or locale.get("title") or extension.extension_id).strip()


def extension_status(extension: BundledExtension, language: str = "zh-CN") -> dict[str, Any]:
    installed = extension.target.is_file()
    local_manifest = _read_json(extension.target) if installed else {}
    managed = not installed or _managed(extension, local_manifest)
    return {
        "id": extension.extension_id,
        "title": extension_title(extension, language),
        "kind": "task_extension",
        "installed": installed,
        "enabled": bool(local_manifest.get("enabled")) if installed else False,
        "managed": managed,
        "installed_version": local_manifest.get("version") if installed else None,
        "bundled_version": extension.manifest.get("version"),
        "upgrade_available": installed
        and _normalized_without_enabled(local_manifest) != _normalized_without_enabled(extension.manifest),
        "network_access": False,
        "canonical_write": False,
    }


def catalog(root: Path, language: str = "zh-CN") -> list[dict[str, Any]]:
    return [extension_status(item, language) for item in bundled_extensions(root)]


def _validate(root: Path) -> None:
    failures = validate_extension_files(root)
    if failures:
        raise ExtensionLifecycleError("extension validation failed:\n- " + "\n- ".join(failures))


def _restore(path: Path, previous: bytes | None) -> None:
    if previous is None:
        path.unlink(missing_ok=True)
        return
    atomic_write_bytes(path, previous)


def apply_action(root: Path, extension_id: str, action: str) -> dict[str, Any]:
    root = root.resolve()
    extension = bundled_extension(root, extension_id)
    action = str(action or "").strip().lower()
    if action not in {"install", "enable", "disable", "uninstall", "upgrade"}:
        raise ExtensionLifecycleError("action must be install, enable, disable, uninstall, or upgrade")
    baseline = _baseline_path(extension)
    for path in (extension.target, baseline):
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ExtensionLifecycleError("local extension management paths must stay inside the repository")
    previous_baseline = baseline.read_bytes() if baseline.is_file() else None
    previous = extension.target.read_bytes() if extension.target.is_file() else None
    current = _read_json(extension.target) if previous is not None else None
    if current is not None and not _managed(extension, current):
        raise ExtensionLifecycleError(
            "local extension differs from the bundled example; preserve it and review manually instead of overwriting"
        )
    if action == "upgrade" and current is None:
        raise ExtensionLifecycleError("extension is not installed; use install first")
    try:
        if action in {"install", "enable", "disable", "upgrade"}:
            manifest = dict(extension.manifest if action == "upgrade" else current or extension.manifest)
            manifest["enabled"] = bool(current.get("enabled")) if action == "upgrade" else action != "disable"
            # Install is idempotent; only explicit upgrade replaces an installed version.
            if current is None or previous_baseline is None or action == "upgrade":
                atomic_write_json(baseline, manifest)
            atomic_write_json(extension.target, manifest)
        else:
            extension.target.unlink(missing_ok=True)
            baseline.unlink(missing_ok=True)
        _validate(root)
    except Exception:
        _restore(extension.target, previous)
        _restore(baseline, previous_baseline)
        raise
    return {"action": action, **extension_status(extension)}
