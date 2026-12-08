from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication

import otj_gui
import otj_log


class QtGuiModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QCoreApplication.instance() or QCoreApplication([])

    def test_entry_model_exposes_qml_roles_and_rows(self) -> None:
        model = otj_gui.EntryListModel()
        model.replace(
            [
                {
                    "entryDate": "08/12/2026",
                    "duration": "1h 30m",
                    "evidenceType": "Online learning",
                    "evidenceName": "Accessibility course",
                    "description": "Completed a course.",
                    "status": "Pending",
                }
            ]
        )
        roles = {bytes(name): role for role, name in model.roleNames().items()}

        self.assertEqual(model.rowCount(), 1)
        self.assertEqual(
            model.data(model.index(0, 0), roles[b"evidenceName"]),
            "Accessibility course",
        )
        self.assertEqual(
            model.data(model.index(0, 0), roles[b"status"]), "Pending"
        )
        self.assertIsNone(model.data(model.index(1, 0), roles[b"status"]))

    def test_history_filters_update_the_qml_model(self) -> None:
        entry = otj_log.Entry(
            row_number=2,
            entry_date=date(2026, 12, 8),
            duration_minutes=90,
            evidence_type="Online learning",
            sub_type="N/A",
            evidence_name="Accessibility course",
            description="Completed a course.",
            description_hash="test-hash",
        )
        record = otj_log.SubmissionRecord(
            status="confirmed",
            submitted_at=datetime(2026, 12, 8, 12, 30, tzinfo=timezone.utc),
            batch_id="BATCH-123",
            entry_date=entry.entry_date,
            duration_minutes=entry.duration_minutes,
            evidence_type=entry.evidence_type,
            sub_type=entry.sub_type,
            evidence_name=entry.evidence_name,
            description=entry.description,
            description_hash=entry.description_hash,
        )
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(
                    otj_gui, "THEME_PATH", Path(directory) / "missing-theme"
                ),
                patch.object(otj_log, "read_entries", return_value=[entry]),
                patch.object(otj_log, "read_log", return_value={}),
                patch.object(
                    otj_log, "read_submission_history", return_value=[record]
                ),
            ):
                bridge = otj_gui.OtjBridge()

        alerts: list[tuple[str, str]] = []
        bridge.alertRaised.connect(
            lambda title, message: alerts.append((title, message))
        )
        bridge.uiReady()
        bridge.filterHistory(
            "08/12/2026",
            "08/12/2026",
            "BATCH-123",
            0,
            True,
        )
        history_roles = {
            bytes(name): role
            for role, name in bridge._history_model.roleNames().items()
        }

        self.assertEqual(bridge._history_model.rowCount(), 1)
        self.assertEqual(
            bridge._history_model.data(
                bridge._history_model.index(0, 0), history_roles[b"batch"]
            ),
            "BATCH-123",
        )

        bridge.filterHistory(
            "09/12/2026",
            "08/12/2026",
            "BATCH-123",
            0,
            True,
        )
        self.assertEqual(bridge._history_model.rowCount(), 1)
        self.assertEqual(alerts[-1][0], "Invalid date range")


if __name__ == "__main__":
    unittest.main()
