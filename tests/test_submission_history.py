from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import otj_log


class SubmissionHistoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.entry = otj_log.Entry(
            row_number=2,
            entry_date=date(2026, 3, 10),
            duration_minutes=90,
            evidence_type="Online learning",
            sub_type="I have not completed this task before",
            evidence_name="Course, part one",
            description="First line\nSecond line, with a comma",
            description_hash="test-description-hash",
        )

    def test_round_trip_preserves_submission_details_and_timezone(self) -> None:
        submitted_at = datetime(
            2026, 3, 11, 12, 30, tzinfo=timezone(timedelta(hours=-5))
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "submission_history.csv"

            otj_log.append_submission_history(
                path, self.entry, "BATCH-123", submitted_at
            )
            (record,) = otj_log.read_submission_history(path)

        self.assertEqual(record.status, "confirmed")
        self.assertEqual(record.submitted_at, submitted_at)
        self.assertEqual(record.batch_id, "BATCH-123")
        self.assertEqual(record.key, self.entry.key)
        self.assertEqual(record.evidence_name, self.entry.evidence_name)
        self.assertEqual(record.description, self.entry.description)

    def test_invalid_existing_history_is_not_appended_to(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "submission_history.csv"
            path.write_text("invalid history\n", encoding="utf-8")
            original = path.read_text(encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "unexpected submission history"):
                otj_log.append_submission_history(path, self.entry, "BATCH-123")

            self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_batch_id_and_timezone_are_required(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "submission_history.csv"

            with self.assertRaisesRegex(ValueError, "batch ID is required"):
                otj_log.append_submission_history(path, self.entry, "")
            with self.assertRaisesRegex(ValueError, "must include a timezone"):
                otj_log.append_submission_history(
                    path, self.entry, "BATCH-123", datetime(2026, 3, 11, 12, 30)
                )

            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
