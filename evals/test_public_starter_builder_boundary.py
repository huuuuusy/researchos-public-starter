from __future__ import annotations

import json
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location(
    "build_public_starter_data",
    ROOT / "scripts" / "build_public_starter_data.py",
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class PublicStarterBuilderBoundaryTest(unittest.TestCase):
    def test_freshness_rejects_stale_and_missing_starter_data(self) -> None:
        data, failures = MODULE.build_public_starter_data()
        self.assertEqual(failures, [])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "08_exports/public_starter/generated-public-starter-data.json"
            self.assertEqual(len(MODULE.projection_freshness_failures(data, root)), 1)
            source.parent.mkdir(parents=True)
            source.write_text(json.dumps(data))
            self.assertEqual([], MODULE.projection_freshness_failures(data, root))
            source.write_text(json.dumps({**data, "record_count": -1}))
            self.assertTrue(MODULE.projection_freshness_failures(data, root))

    def test_unchanged_source_keeps_timestamp_and_check_writes_nothing(self) -> None:
        data, _ = MODULE.build_public_starter_data()
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.json"
            old = {**data, "generated_at": "2026-08-25"}
            source.write_text(json.dumps(old))
            before = source.read_bytes()
            retained = MODULE.retain_source_timestamp(data, source)
            self.assertEqual(retained["generated_at"], "2026-08-25")
            self.assertEqual(source.read_bytes(), before)
            changed = {**data, "record_count": -1}
            self.assertEqual(MODULE.retain_source_timestamp(changed, source), changed)


if __name__ == "__main__":
    unittest.main()
