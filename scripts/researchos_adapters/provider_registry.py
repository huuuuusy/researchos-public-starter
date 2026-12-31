"""Provider metadata for local profiles. No launch hooks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    type: str  # the adapter family recorded in runtime profiles
    label: str  # how messages name the CLI, e.g. "the local Codex CLI"
    default_model: str
    cli_missing_error: str  # the pre-launch error when the CLI cannot be found
    endpoint_ref: str  # the only endpoint a runtime profile of this provider may name
    public_starter_allowed: bool
    description_zh: str
    description_en: str


PROVIDERS: Dict[str, ProviderSpec] = {
    "codex": ProviderSpec(
        name="codex",
        type="local_codex",
        label="Codex",
        default_model="auto",
        cli_missing_error="codex_cli_missing",
        endpoint_ref="local:codex-cli",
        public_starter_allowed=False,
        description_zh="本地配置标识。ros run 只生成任务包。",
        description_en="Local profile identifier. ros run only creates task packets.",
    ),
    "claude_code": ProviderSpec(
        name="claude_code",
        type="local_claude_code",
        label="Claude Code",
        default_model="auto",
        cli_missing_error="claude_code_cli_missing",
        endpoint_ref="local:claude-code-cli",
        public_starter_allowed=False,
        description_zh="本地配置标识。ros run 只生成任务包。",
        description_en="Local profile identifier. ros run only creates task packets.",
    ),
}


def get_provider_spec(name: str) -> ProviderSpec:
    try:
        return PROVIDERS[name]
    except KeyError as exc:
        valid = ", ".join(sorted(PROVIDERS))
        raise KeyError(f"Unknown provider '{name}'. Valid providers: {valid}") from exc
