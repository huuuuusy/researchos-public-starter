#!/usr/bin/env python3
# ResearchOS maintenance header.
# English: Provides the CLI entrypoint for the CLI and GUI companions and public-starter runtime checks.
"""Unified startup entrypoint for ResearchOS."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from researchos_adapters.command_runner import CommandRunner
from researchos_adapters.provider_adapter import provider_adapter_status
from researchos_adapters.provider_config import load_runtime_config, provider_status
from researchos_adapters.provider_registry import PROVIDERS


REPO_ROOT = Path(__file__).resolve().parents[1]


def _print_status(title: str, rows: list[tuple[str, object]]) -> None:
    print(title)
    for key, value in rows:
        print(f"- {key}: {value}")


def check_runtime(provider: str, public_starter: bool = True) -> int:
    if public_starter or provider not in PROVIDERS:
        status = provider_status(provider, public_starter=public_starter)
    else:  # nothing is dispatched for a personal vault either; only report whether the CLI is installed and logged in
        status = provider_adapter_status(provider, root=REPO_ROOT, command_runner=CommandRunner(REPO_ROOT),
                                         runtime_scope="personal_vault")
    copy_only = public_starter and status.get("error_type") == "public_starter_copy_only"
    _print_status(
        "ReSearchOS runtime check",
        [
            ("provider", status.get("provider")),
            ("ok", bool(status.get("ok") or copy_only)),
            ("model", status.get("model", "n/a")),
            ("runtime_mode", "public starter" if public_starter else "personal vault"),  # this edition has no private mode
        ],
    )
    if not status.get("ok") and not copy_only:
        print(status.get("message_en"))
        print(status.get("message_zh"))
        return 1
    return 0


def mode_personal_vault(provider: str) -> int:
    """Check a user's own local Markdown layers; nothing is served and demo data is untouched."""
    build_script = REPO_ROOT / "scripts" / "build_public_starter_data.py"
    build_result = subprocess.call([sys.executable, str(build_script), "--personal-vault", "--write"])
    if build_result:
        return build_result
    status = provider_status(provider, public_starter=False)
    _print_status(
        "ReSearchOS personal vault check",
        [
            ("mode", "personal-vault"),
            ("vault", "user-provided local Markdown"),
            ("provider", status.get("provider", "demo_only")),
            ("authority", "local Markdown + human confirmation"),
            ("privacy", "do not push personal cards to a public repository"),
        ],
    )
    return 0


def mode_cli(provider: str) -> int:
    _print_status(
        "You are in ReSearchOS Public Starter CLI companion mode.",
        [
            ("project", REPO_ROOT),
            ("provider", f"{provider} (copy-only: nothing is run)"),
            ("work_surface", "your private agent task or terminal"),
            ("runtime", "copy_only"),
            ("cancel", "unsupported"),
            ("rebuild demo projection (after editing demo sources)", "python3 scripts/build_public_starter_data.py --write"),
            ("validation", "python3 scripts/check_all_links.py"),
            ("architecture check", "python3 scripts/validate_agent_architecture.py"),
            ("provider check", f"python3 scripts/start_researchos.py --mode public-starter --check --provider {provider}"),
        ],
    )
    return 0


def mode_gui(provider: str) -> int:
    _print_status(
        "ReSearchOS Codex GUI companion mode",
        [
            ("work_surface", "your private Codex GUI task"),
            ("provider", f"{provider} (copy-only: nothing is run)"),
            ("runtime", "copy_only"),
            ("cancel", "unsupported"),
            ("gui role", "copy the task packet into a private agent task (Claude Code, Codex or another file-aware client)"),
        ],
    )
    return 0


def mode_public_starter(provider: str) -> int:
    status = provider_status(provider, public_starter=True)
    _print_status(
        "ReSearchOS public starter mode",
        [
            ("mode", "public-starter"),
            ("vault", "fake/sanitized demo"),
            ("provider", provider),
            ("provider_mode", "copy_only"),
            ("execution_scope", "none"),
            ("allow_local_codex", "false"),
            ("allow_real_api", "false"),
            ("status", "ok" if status.get("ok") else status.get("error_type")),
            ("note", "status-only mode; nothing is started"),
        ],
    )
    return 0 if status.get("ok") or status.get("error_type") == "public_starter_copy_only" else 1


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Start or inspect ReSearchOS runtime modes.")
    parser.add_argument("--mode", choices=["personal-vault", "cli", "gui", "public-starter"], default="cli")
    parser.add_argument("--provider", default=None, help="codex or claude_code")
    parser.add_argument("--check", action="store_true", help="Run configuration check instead of starting a mode.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config = load_runtime_config()
    provider = args.provider or config.get("default_provider", "codex")
    if args.check:
        return check_runtime(provider, public_starter=args.mode != "personal-vault")
    if args.mode == "personal-vault":
        return mode_personal_vault(provider)
    if args.mode == "cli":
        return mode_cli(provider)
    if args.mode == "gui":
        return mode_gui(provider)
    if args.mode == "public-starter":
        return mode_public_starter(provider)
    raise AssertionError(args.mode)


if __name__ == "__main__":
    raise SystemExit(main())
