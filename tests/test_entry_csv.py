from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path

from openpyxl import Workbook

import otj_log


class EntryFileTests(unittest.TestCase):
    def test_reads_csv_entries(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "entries.csv"
            path.write_text(
                "date,hours,evidence_type,sub_type,evidence_name,description\n"
                "28/11/2026,1.5,Online learning,N/A,Course,Learned Python\n",
                encoding="utf-8",
            )

            (entry,) = otj_log.read_entries(path)

        self.assertEqual(entry.entry_date, date(2026, 11, 28))
        self.assertEqual(entry.duration_minutes, 90)
        self.assertEqual(entry.evidence_name, "Course")

    def test_reads_xlsx_entries(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "entries.xlsx"
            workbook = Workbook()
            worksheet = workbook.active
            worksheet.title = "Entries"
            worksheet.append(
                [
                    "date",
                    "hours",
                    "evidence_type",
                    "sub_type",
                    "evidence_name",
                    "description",
                ]
            )
            worksheet.append(
                [
                    date(2026, 11, 28),
                    1.5,
                    "Online learning",
                    "N/A",
                    "Course",
                    "Learned Python",
                ]
            )
            workbook.save(path)
            workbook.close()

            (entry,) = otj_log.read_entries(path)

        self.assertEqual(entry.entry_date, date(2026, 11, 28))
        self.assertEqual(entry.duration_minutes, 90)
        self.assertEqual(entry.evidence_name, "Course")

    def test_reads_empty_xlsx_template(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "empty.xlsx"
            workbook = Workbook()
            worksheet = workbook.active
            worksheet.append(
                [
                    "date",
                    "hours",
                    "evidence_type",
                    "sub_type",
                    "evidence_name",
                    "description",
                ]
            )
            workbook.save(path)
            workbook.close()

            self.assertEqual(otj_log.read_entries(path), [])

    def test_rejects_unsupported_entry_file_types(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "entries.xls"
            with self.assertRaisesRegex(ValueError, "unsupported entry file type"):
                otj_log.read_entries(path)


if __name__ == "__main__":
    unittest.main()