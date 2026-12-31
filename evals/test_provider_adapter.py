import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from researchos_adapters.provider_config import provider_status
from researchos_adapters.provider_adapter import parse_executor_ref, provider_adapter_status


class ProviderAdapterTest(unittest.TestCase):
    def test_public_provider_status_never_loads_local_runtime_config(self) -> None:
        config = {
            "default_provider": "codex",
            "providers": {"codex": {"default_model": "auto"}},
            "public_starter": {"allow_local_codex": False, "allow_real_api": False},
        }
        with patch("researchos_adapters.provider_config.load_runtime_config", return_value=config) as loader:
            status = provider_status("codex", public_starter=True)
        loader.assert_called_once_with(include_local=False)
        self.assertFalse(status["ok"])
        self.assertEqual("public_starter_copy_only", status["error_type"])
        self.assertNotIn("api_key_env", status)
        self.assertNotIn("key_status", status)

    def test_status_and_legacy_refs(self):
        for name in ("codex", "claude_code", "unknown"):
            self.assertEqual(("provider", name), parse_executor_ref("provider:" + name))
            for scope in ("private", "public_starter", "personal_vault"):
                status = provider_adapter_status(name, runtime_scope=scope)
                self.assertFalse(status["execution_available"])
                self.assertEqual("none", status["execution_scope"])
                if scope == "public_starter":
                    self.assertEqual("public_starter_copy_only", status["error_type"])
