from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from researchos_kernel.atomic_files import atomic_write_text  # noqa: E402


class RuntimeStateAtomicityTest(unittest.TestCase):
    def test_atomic_write_replaces_complete_file_without_temp_residue(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir) / "state.json"
            atomic_write_text(target, '{"version": 1}\n')
            atomic_write_text(target, '{"version": 2}\n')
            self.assertEqual({"version": 2}, json.loads(target.read_text(encoding="utf-8")))
            self.assertEqual([], list(target.parent.glob(f".{target.name}.*.tmp")))


if __name__ == "__main__":
    unittest.main()
