import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from researchos_adapters import provider_registry
from researchos_adapters.provider_registry import PROVIDERS


class ProviderRegistryTest(unittest.TestCase):
    def test_local_profiles_have_no_launch_hook(self):
        self.assertEqual({"codex", "claude_code"}, set(PROVIDERS))
        for name, spec in PROVIDERS.items():
            with self.subTest(provider=name):
                self.assertEqual(name, spec.name)
                self.assertEqual(f"{name}_cli_missing", spec.cli_missing_error)
                self.assertTrue(spec.endpoint_ref.startswith("local:"))
                self.assertFalse(spec.public_starter_allowed, "the public starter launches no provider")
                self.assertFalse(hasattr(spec, "adapter"))
        with self.assertRaises(KeyError):
            provider_registry.get_provider_spec("not-registered")
