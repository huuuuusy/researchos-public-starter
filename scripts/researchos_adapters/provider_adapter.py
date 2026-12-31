"""Legacy executor references and profile status."""
from researchos_adapters.provider_config import provider_status


class ProviderAdapterError(ValueError):
    """Stable adapter-boundary failure without raw provider diagnostics."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


# Who produced a result (plan v4 §v5.3). Records name one of these and nothing backend-specific:
# the session Agent inside a client, a background provider, a degraded copy packet, or a script.
EXECUTOR_KINDS = ("session_agent", "provider", "copy_packet", "script")


def executor_ref(kind: str, provider_id: str = "") -> str:
    """``session_agent`` / ``provider:<id>`` / ``copy_packet`` / ``script``."""
    if kind not in EXECUTOR_KINDS or (kind == "provider") != bool(provider_id):
        raise ProviderAdapterError("executor_ref_invalid")
    return f"provider:{provider_id}" if provider_id else kind


def parse_executor_ref(ref: str) -> tuple[str, str]:
    kind, _, provider_id = str(ref or "").partition(":")
    executor_ref(kind, provider_id)  # validates
    return kind, provider_id


def provider_adapter_status(provider: str, *, runtime_scope: str) -> dict:
    status = provider_status(provider, public_starter=runtime_scope == "public_starter")
    return {**status, "execution_available": False, "execution_scope": "none", "adapter_family": "copy_only"}
