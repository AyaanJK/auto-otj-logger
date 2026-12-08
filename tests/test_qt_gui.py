from __future__ import annotations

import os
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem, QQuickWindow
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

import otj_gui
import otj_log


class QtGuiModelTests(unittest.TestCase):
    application: QGuiApplication

    @classmethod
    def setUpClass(cls) -> None:
        application = QGuiApplication.instance()
        cls.application = (
            application
            if isinstance(application, QGuiApplication)
            else QGuiApplication([])
        )
        QQuickStyle.setStyle("FluentWinUI3")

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

    def test_fluent_theme_switch_changes_and_saves_theme(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            theme_path = Path(directory) / "gui_theme.txt"
            theme_path.write_text("dark\n", encoding="utf-8")
            with (
                patch.object(otj_gui, "THEME_PATH", theme_path),
                patch.object(otj_log, "read_entries", return_value=[]),
                patch.object(otj_log, "read_log", return_value={}),
                patch.object(otj_log, "read_submission_history", return_value=[]),
            ):
                bridge = otj_gui.OtjBridge()
                engine = QQmlApplicationEngine()
                engine.rootContext().setContextProperty("backend", bridge)
                engine.load(QUrl.fromLocalFile(str(otj_gui.QML_PATH)))
                root_objects = engine.rootObjects()
                self.assertTrue(root_objects)
                window_object = root_objects[0]
                if not isinstance(window_object, QQuickWindow):
                    self.fail("QML root object is not a Quick window")
                window = window_object
                window.show()
                self.application.processEvents()

                theme_switch = window.findChild(QQuickItem, "themeSwitch")
                scroll_view = window.findChild(QQuickItem, "loggerScroll")
                page_content = window.findChild(QQuickItem, "loggerScrollContent")
                if theme_switch is None:
                    self.fail("Theme switch is missing")
                if scroll_view is None:
                    self.fail("Logger scroll view is missing")
                if page_content is None:
                    self.fail("Logger scroll content is missing")
                self.assertGreater(scroll_view.width(), 700)
                self.assertGreaterEqual(
                    page_content.width(), scroll_view.width() - 24
                )
                self.assertEqual(QQuickStyle.name(), "FluentWinUI3")

                position = theme_switch.mapToScene(
                    theme_switch.boundingRect().center()
                ).toPoint()
                QTest.mouseClick(
                    window,
                    Qt.MouseButton.LeftButton,
                    Qt.KeyboardModifier.NoModifier,
                    position,
                )
                self.application.processEvents()

                self.assertEqual(bridge.theme, "light")
                self.assertFalse(theme_switch.property("checked"))
                self.assertEqual(theme_path.read_text(encoding="utf-8").strip(), "light")
                self.assertFalse(window.property("darkMode"))
                self.assertEqual(window.color(), QColor("#F3F3F3"))
                color_scheme = self.application.styleHints().colorScheme()
                if color_scheme != Qt.ColorScheme.Unknown:
                    self.assertEqual(color_scheme, Qt.ColorScheme.Light)
                window.close()
                engine.deleteLater()
                self.application.processEvents()


if __name__ == "__main__":
    unittest.main()
