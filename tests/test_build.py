"""Tests for the member 5 build script."""

from pathlib import Path
import tempfile
import unittest

import build_team


class ImportCheckTests(unittest.TestCase):
    def test_standard_library_and_local_imports_pass(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.py"
            path.write_text(
                "from __future__ import annotations\n"
                "import argparse\n"
                "from tablut_bot.rules import legal_moves\n",
                encoding="utf-8",
            )

            self.assertEqual(build_team.third_party_imports(path), [])

    def test_third_party_import_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.py"
            path.write_text("import numpy\n", encoding="utf-8")

            self.assertEqual(build_team.third_party_imports(path), ["numpy"])


class BuildTests(unittest.TestCase):
    def test_build_copies_entry_and_package_without_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "Team05"

            result = build_team.build(output, make_zip=False, smoke=False)

            self.assertEqual(result, output)
            self.assertTrue((output / "Team05.py").is_file())
            self.assertTrue((output / "tablut_bot" / "player.py").is_file())
            self.assertFalse(any(output.rglob("__pycache__")))


if __name__ == "__main__":
    unittest.main()
