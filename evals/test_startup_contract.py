import importlib.util
import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("start_researchos", ROOT / "scripts" / "start_researchos.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
sys.path.insert(0, str(ROOT / "scripts"))
SPEC.loader.exec_module(MODULE)


class StartupContractTest(unittest.TestCase):
    def test_personal_vault_check_reports_a_missing_cli(self) -> None:
        missing = {"ok": False, "provider": "codex", "model": "auto", "message_en": "CLI unavailable", "message_zh": "不可用"}
        with mock.patch.object(MODULE, "provider_adapter_status", return_value=missing) as probe, redirect_stdout(io.StringIO()) as output:
            self.assertEqual(MODULE.check_runtime("codex", public_starter=False), 1)
        self.assertEqual("personal_vault", probe.call_args.kwargs["runtime_scope"])
        self.assertIn("runtime_mode: personal vault", output.getvalue())
        with mock.patch.object(MODULE, "provider_adapter_status") as probe, redirect_stdout(io.StringIO()):
            self.assertEqual(MODULE.check_runtime("codex", public_starter=True), 0)  # the demo stays copy-only
        probe.assert_not_called()

    def test_cli_and_gui_are_copy_only_companions(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(MODULE.mode_cli("codex"), 0)
            self.assertEqual(MODULE.mode_gui("codex"), 0)
        rendered = output.getvalue()
        self.assertNotIn("dashboard", rendered.lower())
        self.assertIn("runtime: copy_only", rendered)
        self.assertEqual(rendered.count("provider: codex (copy-only: nothing is run)"), 2)
        self.assertIn("cancel: unsupported", rendered)


if __name__ == "__main__":
    unittest.main()
