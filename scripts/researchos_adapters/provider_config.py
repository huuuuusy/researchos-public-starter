# ResearchOS maintenance header.
# English: Loads runtime provider configuration and keeps public execution local, read-only, and credential-free.
"""Runtime configuration loader for ResearchOS provider adapters."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict

from .provider_registry import get_provider_spec


REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLE_CONFIG = REPO_ROOT / "config" / "researchos.runtime.example.json"
LOCAL_CONFIG = REPO_ROOT / "config" / "researchos.runtime.local.json"


def _read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_runtime_config(include_local: bool = True) -> Dict[str, Any]:
    config = _read_json(EXAMPLE_CONFIG)
    if include_local and LOCAL_CONFIG.exists():
        config = _deep_merge(config, _read_json(LOCAL_CONFIG))
    return config


def provider_status(provider_name: str | None = None, public_starter: bool = False) -> Dict[str, Any]:
    config = load_runtime_config(include_local=not public_starter)
    selected = provider_name or config.get("default_provider", "codex")
    if public_starter:
        return {
            "ok": False,
            "error_type": "public_starter_copy_only",
            "provider": selected,
            "message_zh": "公开演示版只生成可复制任务包，不启动本机 Codex，也不调用远程 API。",
            "message_en": "The public starter produces copyable task packets only; it does not launch local Codex or remote APIs.",
            "public_starter_api": "copy_only",
            "execution_scope": "none",
        }

    try:
        spec = get_provider_spec(selected)
    except KeyError:
        return {
            "ok": False,
            "error_type": "unknown_provider",
            "provider": selected,
            "message_zh": f"provider `{selected}` 未在 ResearchOS registry 中登记。",
            "message_en": f"Provider `{selected}` is not registered in ResearchOS.",
            "public_starter_api": "disabled",
            "execution_available": False,
            "execution_scope": "none",
        }
    provider_config = config.get("providers", {}).get(selected, {})
    return {
        "ok": True,
        "provider": selected,
        "type": provider_config.get("type") or spec.type,
        "model": provider_config.get("default_model") or spec.default_model,
        "key_status": "not_required",  # no provider takes an API key; the field stays for its readers
        "runtime_mode": "private vault",
        "public_starter_api": "disabled",
        "execution_scope": "none",
        "execution_available": False,
    }
