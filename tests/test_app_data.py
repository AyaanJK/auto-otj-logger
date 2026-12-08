from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import otj_log


class AppDataTests(unittest.TestCase):
    def test_prepare_app_data_copies_example_workbook(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            resources = root / "resources"
            data = root / "data"
            resources.mkdir()
            source = resources / "otj_entries_example.xlsx"
            source.write_bytes(b"example workbook")

            otj_log.prepare_app_data(data, resources)

            self.assertEqual(
                (data / "otj_entries_example.xlsx").read_bytes(),
                b"example workbook",
            )

    def test_prepare_app_data_preserves_existing_workbook(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            resources = root / "resources"
            data = root / "data"
            resources.mkdir()
            data.mkdir()
            source = resources / "otj_entries_example.xlsx"
            destination = data / "otj_entries_example.xlsx"
            source.write_bytes(b"new bundled workbook")
            destination.write_bytes(b"user workbook")

            otj_log.prepare_app_data(data, resources)

            self.assertEqual(destination.read_bytes(), b"user workbook")


if __name__ == "__main__":
    unittest.main()
