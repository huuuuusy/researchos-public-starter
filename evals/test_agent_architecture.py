from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location(
    "validate_agent_architecture",
    ROOT / "scripts" / "validate_agent_architecture.py",
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class AgentArchitectureTest(unittest.TestCase):
    def test_public_code_routes_match_agent_map(self) -> None:
        failures, counts = MODULE.validate(ROOT)
        self.assertEqual(failures, [])
        self.assertGreater(counts["reachable_kernel_modules"], 0)
        self.assertGreater(counts["reachable_adapter_modules"], 0)
        self.assertGreater(counts["reachable_server_modules"], 0)
        self.assertEqual(counts["removed_python_reintroduced"], 0)
        self.assertEqual(counts["legacy_cases_reintroduced"], 0)

    def test_dependency_direction_rejects_inward_violations(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            scripts = Path(directory) / "scripts"
            for package in ("researchos_kernel", "researchos_adapters", "researchos_server"):
                (scripts / package).mkdir(parents=True)
                (scripts / package / "__init__.py").write_text("", encoding="utf-8")
            (scripts / "ros.py").write_text("", encoding="utf-8")
            (scripts / "researchos_kernel" / "rules.py").write_text(
                "def late():\n    from researchos_adapters import dispatch\n    import ros\n", encoding="utf-8")
            (scripts / "researchos_adapters" / "dispatch.py").write_text(
                "from researchos_kernel import rules\nfrom researchos_server.codex_runner import CodexRunner\n",
                encoding="utf-8")
            failures = MODULE.validate_dependency_direction(Path(directory))
        self.assertEqual(3, len(failures), failures)
        self.assertTrue(any("researchos_kernel/rules.py: imports researchos_adapters" in item for item in failures))
        self.assertTrue(any("researchos_kernel/rules.py: imports ros;" in item for item in failures))
        self.assertTrue(any("researchos_adapters/dispatch.py: imports researchos_server.codex_runner" in item
                            for item in failures))


if __name__ == "__main__":
    unittest.main()
