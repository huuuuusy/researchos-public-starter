from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from researchos_data.extension_lifecycle import (  # noqa: E402
    ExtensionLifecycleError,
    apply_action,
    catalog,
)


class ExtensionLifecycleTest(unittest.TestCase):
    def fixture(self) -> tempfile.TemporaryDirectory[str]:
        context = tempfile.TemporaryDirectory()
        root = Path(context.name)
        source = root / "config/extensions/method-comparison.example.json"
        source.parent.mkdir(parents=True)
        guide = root / "guide.md"
        guide.write_text("---\nsensitivity: public\n---\n# Guide\n", encoding="utf-8")
        manifest = {
            "schema_id": "researchos-task-extension-v1",
            "core_api_version": "1",
            "id": "method_comparison",
            "version": "1.0.0",
            "enabled": False,
            "available_in": ["private"],
            "public_safe": False,
            "sensitivity_default": "local_only",
            "authority": {
                "source": "Selected sources remain authoritative.",
                "candidate": "Results remain candidate-only.",
                "confirmation": "Human confirmation is required.",
                "save_target": "Use Review.",
                "requires_human_confirmation": True,
                "writeback_route": "review",
                "storage_owner": "researchos_core",
            },
            "task": {
                "aliases": ["compare_methods"],
                "workspace": "agent",
                "result_modes": ["answer"],
                "default_result_mode": "answer",
                "budget": "quick/standard/evidence",
                "read": {"quick": ["guide.md"], "standard": ["guide.md"], "evidence": ["guide.md"]},
                "locales": {
                    "en": {"name": "Compare methods", "goal": "Compare.", "user_input_hint": "Choose sources.", "output": "Comparison.", "next_steps": ["Choose sources."]},
                    "zh-CN": {"name": "研究方法对比", "goal": "比较。", "user_input_hint": "选择来源。", "output": "对比。", "next_steps": ["选择来源。"]},
                },
            },
        }
        source.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        return context

    def test_install_disable_enable_and_uninstall_are_reversible(self) -> None:
        with self.fixture() as directory:
            root = Path(directory)
            self.assertFalse(catalog(root)[0]["installed"])
            installed = apply_action(root, "method_comparison", "install")
            self.assertTrue(installed["enabled"])
            disabled = apply_action(root, "method_comparison", "disable")
            self.assertFalse(disabled["enabled"])
            enabled = apply_action(root, "method_comparison", "enable")
            self.assertTrue(enabled["enabled"])
            removed = apply_action(root, "method_comparison", "uninstall")
            self.assertFalse(removed["installed"])

    def test_local_customization_is_never_overwritten_or_deleted(self) -> None:
        with self.fixture() as directory:
            root = Path(directory)
            apply_action(root, "method_comparison", "install")
            local = root / "config/extensions.local/method-comparison.json"
            value = json.loads(local.read_text(encoding="utf-8"))
            value["version"] = "9.9.9"
            local.write_text(json.dumps(value), encoding="utf-8")
            with self.assertRaisesRegex(ExtensionLifecycleError, "differs from the bundled example"):
                apply_action(root, "method_comparison", "uninstall")
            self.assertTrue(local.is_file())

    def test_unknown_or_unsafe_extension_id_fails_closed(self) -> None:
        with self.fixture() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ExtensionLifecycleError, "lower_snake_case"):
                apply_action(root, "../method", "install")
            with self.assertRaisesRegex(ExtensionLifecycleError, "unknown bundled"):
                apply_action(root, "missing_extension", "install")

    def test_local_copy_that_spells_out_the_default_deployment_mode_stays_managed(self) -> None:
        # The two private installs (2026-08) carry governance.deployment_mode explicitly; examples leave it defaulted.
        with self.fixture() as directory:
            root = Path(directory)
            source = root / "config/extensions/method-comparison.example.json"
            data = json.loads(source.read_text())
            data["governance"] = {"archetype": "task_led"}
            source.write_text(json.dumps(data))
            local = root / "config/extensions.local/method-comparison.json"
            local.parent.mkdir(parents=True)
            spelled_out = {"archetype": "task_led", "deployment_mode": "local_installable"}
            local.write_text(json.dumps({**data, "governance": spelled_out, "enabled": True}))
            status = catalog(root)[0]
            self.assertTrue(status["installed"])
            self.assertTrue(status["managed"])
            self.assertFalse(status["upgrade_available"])

    def test_upgrade_preserves_disabled_state_and_old_version_can_be_removed(self) -> None:
        with self.fixture() as directory:
            root = Path(directory)
            apply_action(root, "method_comparison", "install")
            apply_action(root, "method_comparison", "disable")
            source = root / "config/extensions/method-comparison.example.json"
            data = json.loads(source.read_text()); data["version"] = "1.0.1"
            source.write_text(json.dumps(data))
            self.assertTrue(catalog(root)[0]["managed"])
            self.assertTrue(catalog(root)[0]["upgrade_available"])
            result = apply_action(root, "method_comparison", "upgrade")
            self.assertEqual(result["installed_version"], "1.0.1")
            self.assertFalse(result["enabled"])
            data["version"] = "1.0.2"; source.write_text(json.dumps(data))
            apply_action(root, "method_comparison", "enable")
            self.assertEqual(catalog(root)[0]["installed_version"], "1.0.1")
            apply_action(root, "method_comparison", "uninstall")
            baseline = root / "config/extensions.local/method-comparison.installed-baseline"
            self.assertFalse(baseline.exists())
            # An orphaned receipt must not poison a fresh install.
            baseline.write_text(json.dumps({"id": "old", "version": "0.0.0"}))
            self.assertTrue(apply_action(root, "method_comparison", "install")["managed"])

    def test_failed_upgrade_restores_manifest_and_baseline(self) -> None:
        with self.fixture() as directory:
            root = Path(directory)
            apply_action(root, "method_comparison", "install")
            local = root / "config/extensions.local/method-comparison.json"
            baseline = local.with_suffix(".installed-baseline")
            before = (local.read_bytes(), baseline.read_bytes())
            source = root / "config/extensions/method-comparison.example.json"
            data = json.loads(source.read_text()); data["version"] = "1.0.1"
            data["authority"]["requires_human_confirmation"] = False
            source.write_text(json.dumps(data))
            with self.assertRaises(ExtensionLifecycleError):
                apply_action(root, "method_comparison", "upgrade")
            self.assertEqual((local.read_bytes(), baseline.read_bytes()), before)

    def test_legacy_unknown_baseline_and_customized_install_stay_protected(self) -> None:
        with self.fixture() as directory:
            root = Path(directory)
            apply_action(root, "method_comparison", "install")
            local = root / "config/extensions.local/method-comparison.json"
            baseline = local.with_suffix(".installed-baseline")
            baseline.unlink()
            # Matching legacy install acquires a baseline without replacing content.
            apply_action(root, "method_comparison", "disable")
            self.assertTrue(baseline.exists())
            value = json.loads(local.read_text()); value["task"]["locales"]["en"]["goal"] = "My custom goal"
            local.write_text(json.dumps(value)); before = local.read_bytes()
            for action in ("install", "upgrade", "disable", "enable", "uninstall"):
                with self.assertRaises(ExtensionLifecycleError):
                    apply_action(root, "method_comparison", action)
                self.assertEqual(local.read_bytes(), before)
            baseline.unlink()
            with self.assertRaises(ExtensionLifecycleError):
                apply_action(root, "method_comparison", "upgrade")

    def test_headless_result_remove_resume_and_reinstall_chain(self) -> None:
        import contextlib
        import io
        import subprocess
        import plan_context

        def command(*args):
            stdout = io.StringIO()
            with mock.patch.object(sys, "argv", ["plan_context.py", *args]), contextlib.redirect_stdout(stdout):
                plan_context.main()
            return json.loads(stdout.getvalue())

        with self.fixture() as directory:
            root = Path(directory)
            # Real bundled descriptor and documentation; only research sources are synthetic.
            source = root / "config/extensions/method-comparison.example.json"
            descriptor = json.loads((ROOT / "config/extensions/method-comparison.example.json").read_text())
            # Keep the version-change fixture stable as the bundled example evolves.
            descriptor["version"] = "1.0.0"
            groups = [descriptor["task"]["read"], *descriptor["task"].get("read_locales", {}).values()]
            for relative in {p for group in groups for tier in group.values() for p in tier}:
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("---\nsensitivity: public\n---\n# Synthetic source\n")
            readme = descriptor["documentation"]["readme"]
            (root / readme).parent.mkdir(parents=True, exist_ok=True)
            (root / readme).write_bytes((ROOT / readme).read_bytes())
            source.write_text(json.dumps(descriptor))
            with mock.patch.object(plan_context, "ROOT", root):
                apply_action(root, "method_comparison", "install")
                packet = command("method_comparison", "--lang", "en", "--headless-json")
                self.assertEqual(packet["extension"]["version"], "1.0.0")
                self.assertIn("--expected-extension-version 1.0.0", packet["extension"]["resume_command"])
                # Fake answer is a test result, never a provider or research-value claim.
                answer = "Synthetic A supports X; B is unresolved. Next: verify B."
                apply_action(root, "method_comparison", "uninstall")
                with self.assertRaisesRegex(SystemExit, "cannot resume"):
                    command("method_comparison", "--expected-extension-version", "1.0.0", "--headless-json")
                # Headless result recovery uses the receipt CLI, never browser state.
                (root / "result.md").write_text(answer)
                (root / "task-plan.json").write_text(json.dumps(packet))
                def receipt_cli(*args, spec=None):
                    result = subprocess.run([sys.executable, str(ROOT / "scripts/receipt_cli.py"), "--root", str(root), *args], input=json.dumps(spec) if spec else None, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    return json.loads(result.stdout) if result.stdout.strip() else None
                context = receipt_cli("build-context", "--input", "-", "--output", "-", spec={
                    "task_id": "task:" + "a" * 64, "run_id": "synthetic-run", "runtime_scope": "public_starter",
                    "producer_kind": "cli", "producer_surface": "terminal",
                    "source_refs": [{"kind": "file", "ref": "result.md", "label": "Synthetic result"}],
                })
                receipt_cli("build-handoff", "--input", "-", "--output", "handoff.json", spec={
                    "context_receipt": context, "source": {"kind": "file", "ref": "result.md"}, "source_path": "result.md",
                    "last_judgment": {"state": "candidate", "text": answer},
                    "open_boundary": {"state": "recorded", "text": "Synthetic result, not research evidence"},
                    "next_safe_action": {"state": "recommended", "text": packet["extension"]["resume_command"]},
                    "forbidden_actions": {"state": "recorded", "items": ["No durable writeback"]},
                    "target_client": {"kind": "cli", "surface": "terminal"},
                })
                verified = receipt_cli("recheck-source", "--input", "handoff.json", "--source", "result.md")
                self.assertEqual(verified["source_freshness"], "matches_current_file")
                self.assertEqual((root / "result.md").read_text(), answer)
                self.assertEqual(json.loads((root / "task-plan.json").read_text())["extension"]["version"], "1.0.0")
                apply_action(root, "method_comparison", "install")
                self.assertEqual(command("method_comparison", "--expected-extension-version", "1.0.0", "--headless-json")["extension"]["version"], "1.0.0")
                descriptor["version"] = "1.0.1"; source.write_text(json.dumps(descriptor))
                apply_action(root, "method_comparison", "upgrade")
                with self.assertRaisesRegex(SystemExit, "version changed"):
                    command("method_comparison", "--expected-extension-version", "1.0.0", "--headless-json")
                self.assertEqual(command("method_comparison", "--headless-json")["extension"]["version"], "1.0.1")


class PreV18DescriptorUpgradeTest(unittest.TestCase):
    """Descriptors installed before v1.8 still carry docs/plugins/ paths and plugin-era ids (map removed in v1.9)."""

    PAIRS = ("codex-thread-handoff", "cross-domain-scientific-entry")  # bundled in both editions

    @staticmethod
    def legacy(value, key=""):
        from researchos_data.task_extensions import LEGACY_DOCS_PREFIX, LEGACY_VALUES
        if isinstance(value, dict):
            return {name: PreV18DescriptorUpgradeTest.legacy(item, name) for name, item in value.items()}
        if isinstance(value, list):
            return [PreV18DescriptorUpgradeTest.legacy(item, key) for item in value]
        if isinstance(value, str):
            old, new = LEGACY_DOCS_PREFIX
            if value.startswith(new):
                return old + value[len(new):]
            return {v: k for k, v in LEGACY_VALUES.get(key, {}).items()}.get(value, value)
        return value

    def fixture(self) -> tempfile.TemporaryDirectory[str]:
        import shutil
        context = tempfile.TemporaryDirectory()
        root = Path(context.name)
        shutil.copytree(ROOT / "config/extensions", root / "config/extensions",
                        ignore=shutil.ignore_patterns("rules"))
        shutil.copytree(ROOT / "docs/extensions", root / "docs/extensions")
        for source in (root / "config/extensions").glob("*.example.json"):
            task = json.loads(source.read_text(encoding="utf-8"))["task"]
            for group in [task["read"], *task.get("read_locales", {}).values()]:
                for relative in {p for tier in group.values() for p in tier}:
                    target = root / relative
                    if not target.exists():
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_text("---\nsensitivity: public\n---\n# Synthetic source\n", encoding="utf-8")
        local = root / "config/extensions.local"
        local.mkdir(parents=True)
        for name, enabled in zip(self.PAIRS, (True, False)):
            data = self.legacy(json.loads((root / f"config/extensions/{name}.example.json").read_text(encoding="utf-8")))
            data["enabled"] = enabled
            self.assertIn("docs/plugins/", json.dumps(data))
            (local / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return context

    def test_old_descriptors_load_and_count_as_managed_without_upgrade(self) -> None:
        from researchos_data.task_extensions import load_task_extensions, validate_extension_files
        with self.fixture() as directory:
            root = Path(directory)
            self.assertEqual(validate_extension_files(root), [])
            loaded = load_task_extensions(root, runtime_scope="private", language="en")
            self.assertIn("codex_thread_handoff", [item["id"] for item in loaded["loaded"]])
            status = {item["id"]: item for item in catalog(root)}
            for extension_id in ("codex_thread_handoff", "cross_domain_scientific_entry"):
                self.assertTrue(status[extension_id]["managed"])
                self.assertFalse(status[extension_id]["upgrade_available"])

    def test_upgrading_two_old_descriptors_one_by_one_both_succeed(self) -> None:
        with self.fixture() as directory:
            root = Path(directory)
            first = apply_action(root, "codex_thread_handoff", "upgrade")
            second = apply_action(root, "cross_domain_scientific_entry", "upgrade")
            self.assertTrue(first["enabled"])
            self.assertFalse(second["enabled"])
            for name in self.PAIRS:
                for suffix in (".json", ".installed-baseline"):
                    text = (root / f"config/extensions.local/{name}{suffix}").read_text(encoding="utf-8")
                    self.assertNotIn("docs/plugins/", text)
                    self.assertNotIn("researchos-plugin-governance-v1", text)

    def test_old_baseline_still_matches_and_customized_old_descriptor_is_not_overwritten(self) -> None:
        with self.fixture() as directory:
            root = Path(directory)
            local = root / "config/extensions.local/codex-thread-handoff.json"
            baseline = local.with_suffix(".installed-baseline")
            baseline.write_bytes(local.read_bytes())
            self.assertTrue(apply_action(root, "codex_thread_handoff", "disable")["managed"])
            other = root / "config/extensions.local/cross-domain-scientific-entry.json"
            value = json.loads(other.read_text(encoding="utf-8"))
            value["task"]["locales"]["en"]["goal"] = "My custom goal"
            other.write_text(json.dumps(value), encoding="utf-8")
            before = other.read_bytes()
            self.assertFalse({item["id"]: item for item in catalog(root)}["cross_domain_scientific_entry"]["managed"])
            with self.assertRaises(ExtensionLifecycleError):
                apply_action(root, "cross_domain_scientific_entry", "upgrade")
            self.assertEqual(other.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
