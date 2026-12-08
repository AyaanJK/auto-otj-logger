"""Qt Quick desktop interface for preparing and submitting OTJ evidence."""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import subprocess
import sys
import threading
import traceback
import urllib.request
from datetime import date, datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    Property,
    Qt,
    Signal,
    Slot,
    QUrl,
)
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

import otj_log


BRAVE_DEFAULT = Path(
    r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
)
EDGE_CANDIDATES = tuple(
    Path(root) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
    for root in (
        os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
        os.environ.get("PROGRAMFILES", r"C:\Program Files"),
        os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")),
    )
)
EDGE_DEFAULT = next(
    (path for path in EDGE_CANDIDATES if path.is_file()), EDGE_CANDIDATES[0]
)
BROWSER_PROFILE_DIRS = {
    "brave": "browser_profile",
    "edge": "edge_browser_profile",
}
BROWSER_KEYS_BY_NAME = {
    name: key for key, name in otj_log.BROWSER_NAMES.items()
}
START_URL = "https://learn.filearn.co.uk/"
THEME_PATH = otj_log.APP_DATA_DIR / "gui_theme.txt"
ALL_BATCHES = "All batches"
ALL_DATES = "Any date"
LEGACY_BATCH = "Legacy / unknown"
DWMWA_SYSTEMBACKDROP_TYPE = 38
DWMSBT_MAINWINDOW = 2
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
QML_PATH = RESOURCE_DIR / "otj_ui.qml"


def apply_windows_mica_backdrop(window: QQuickWindow) -> bool:
    if sys.platform != "win32" or sys.getwindowsversion().build < 22000:
        return False
    backdrop_type = ctypes.c_int(DWMSBT_MAINWINDOW)
    result = ctypes.windll.dwmapi.DwmSetWindowAttribute(
        ctypes.c_void_p(int(window.winId())),
        ctypes.c_uint(DWMWA_SYSTEMBACKDROP_TYPE),
        ctypes.byref(backdrop_type),
        ctypes.sizeof(backdrop_type),
    )
    return result == 0


def read_theme_preference(path: Path) -> str:
    try:
        theme = path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return "light"
    except OSError as exc:
        raise ValueError(f"could not read theme preference {path}: {exc}") from exc
    if theme not in {"light", "dark"}:
        raise ValueError(f"invalid theme preference in {path}")
    return theme


def write_theme_preference(path: Path, theme: str) -> None:
    if theme not in {"light", "dark"}:
        raise ValueError(f"unsupported theme preference: {theme}")
    try:
        path.write_text(theme + "\n", encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"could not save theme preference {path}: {exc}") from exc


class RowListModel(QAbstractListModel):
    def __init__(self, roles: tuple[str, ...], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._role_ids = {
            int(Qt.ItemDataRole.UserRole) + index + 1: name
            for index, name in enumerate(roles)
        }
        self._role_names = {
            role: QByteArray(name.encode("utf-8"))
            for role, name in self._role_ids.items()
        }
        self._rows: list[dict[str, Any]] = []

    def rowCount(
        self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()
    ) -> int:
        if parent.isValid():
            return 0
        return len(self._rows)

    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = int(Qt.ItemDataRole.DisplayRole),
    ) -> Any:
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        role_name = self._role_ids.get(role)
        return self._rows[index.row()].get(role_name) if role_name else None

    def roleNames(self) -> dict[int, QByteArray]:
        return self._role_names

    def replace(self, rows: list[dict[str, Any]]) -> None:
        self.beginResetModel()
        self._rows = rows
        self.endResetModel()


class EntryListModel(RowListModel):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(
            (
                "entryDate",
                "duration",
                "evidenceType",
                "evidenceName",
                "description",
                "status",
            ),
            parent,
        )


class HistoryListModel(RowListModel):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(
            (
                "submittedAt",
                "batch",
                "status",
                "entryDate",
                "duration",
                "evidenceType",
                "evidenceName",
                "description",
            ),
            parent,
        )


class OtjBridge(QObject):
    themeChanged = Signal()
    micaChanged = Signal()
    entryFileChanged = Signal()
    browserNameChanged = Signal()
    browserExecutableChanged = Signal()
    limitChanged = Signal()
    entriesSummaryChanged = Signal()
    entryCountsChanged = Signal()
    activityChanged = Signal()
    runningChanged = Signal()
    historySummaryChanged = Signal()
    historyOptionsChanged = Signal()
    historyDetailChanged = Signal()
    confirmationRequested = Signal(str)
    reviewRequested = Signal(str)
    alertRaised = Signal(str, str)
    runFinished = Signal(int)

    _history_sort_columns = (
        "submitted_at",
        "batch",
        "status",
        "entry_date",
        "hours",
        "evidence_type",
        "name",
        "description",
    )

    def __init__(self) -> None:
        super().__init__()
        self._startup_alerts: list[tuple[str, str]] = []
        self._ui_ready = False
        try:
            self._theme = read_theme_preference(THEME_PATH)
        except ValueError as exc:
            self._theme = "light"
            self._startup_alerts.append(("Theme preference error", str(exc)))
        self._apply_color_scheme()

        self._entry_file = str(otj_log.EXAMPLE_XLSX_PATH)
        default_browser = "edge" if EDGE_DEFAULT.is_file() else "brave"
        self._browser_paths: dict[str, Path] = {
            "brave": BRAVE_DEFAULT,
            "edge": EDGE_DEFAULT,
        }
        self._browser_key = default_browser
        self._browser_executable = str(self._browser_paths[default_browser])
        self._active_browser = default_browser
        self._limit = ""
        self._entries_summary = "Loading entries..."
        self._total_entries = 0
        self._pending_entries = 0
        self._confirmed_entries = 0
        self._review_entries = 0
        self._activity_lines: list[str] = []
        self._activity_lock = threading.Lock()
        self._running = False
        self._mica_enabled = False

        self._entry_model = EntryListModel(self)
        self._history_model = HistoryListModel(self)
        self._history_records: list[otj_log.SubmissionRecord] = []
        self._visible_history: list[otj_log.SubmissionRecord] = []
        self._history_warning = ""
        self._history_summary = "No submissions recorded"
        self._history_dates: list[str] = [ALL_DATES]
        self._history_batches: list[str] = [ALL_BATCHES, LEGACY_BATCH]
        self._history_detail = ""
        self._history_from = ALL_DATES
        self._history_to = ALL_DATES
        self._history_batch = ALL_BATCHES
        self._history_sort_index = 0
        self._history_sort_reverse = True
        self._confirmation_event: threading.Event | None = None
        self._confirmation_result = False
        self._review_event: threading.Event | None = None

        self.runFinished.connect(self._finish_run)
        self.refreshEntries()
        self.refreshHistory()

    @Property(str, notify=themeChanged)
    def theme(self) -> str:
        return self._theme

    @Property(str, notify=entryFileChanged)
    def entryFile(self) -> str:
        return self._entry_file

    @Property(str, notify=browserNameChanged)
    def browserName(self) -> str:
        return otj_log.BROWSER_NAMES[self._browser_key]

    @Property(list, constant=True)
    def browserOptions(self) -> list[str]:
        return list(otj_log.BROWSER_NAMES.values())

    @Property(str, notify=browserExecutableChanged)
    def browserExecutable(self) -> str:
        return self._browser_executable

    @Property(str, notify=limitChanged)
    def limit(self) -> str:
        return self._limit

    @Property(str, notify=entriesSummaryChanged)
    def entriesSummary(self) -> str:
        return self._entries_summary

    @Property(int, notify=entryCountsChanged)
    def totalEntries(self) -> int:
        return self._total_entries

    @Property(int, notify=entryCountsChanged)
    def pendingEntries(self) -> int:
        return self._pending_entries

    @Property(int, notify=entryCountsChanged)
    def confirmedEntries(self) -> int:
        return self._confirmed_entries

    @Property(int, notify=entryCountsChanged)
    def reviewEntries(self) -> int:
        return self._review_entries

    @Property(str, notify=activityChanged)
    def activityLog(self) -> str:
        with self._activity_lock:
            return "\n".join(self._activity_lines)

    @Property(bool, notify=runningChanged)
    def running(self) -> bool:
        return self._running

    @Property(bool, notify=micaChanged)
    def micaEnabled(self) -> bool:
        return self._mica_enabled

    @Property(str, notify=historySummaryChanged)
    def historySummary(self) -> str:
        return self._history_summary

    @Property(list, notify=historyOptionsChanged)
    def historyDates(self) -> list[str]:
        return self._history_dates

    @Property(list, notify=historyOptionsChanged)
    def historyBatches(self) -> list[str]:
        return self._history_batches

    @Property(str, notify=historyDetailChanged)
    def historyDetail(self) -> str:
        return self._history_detail

    @Property(QObject, constant=True)
    def entriesModel(self) -> QObject:
        return self._entry_model

    @Property(QObject, constant=True)
    def historyModel(self) -> QObject:
        return self._history_model

    @Slot()
    def uiReady(self) -> None:
        self._ui_ready = True
        for title, message in self._startup_alerts:
            self.alertRaised.emit(title, message)
        self._startup_alerts.clear()

    @Slot(bool)
    def setMicaEnabled(self, enabled: bool) -> None:
        if enabled != self._mica_enabled:
            self._mica_enabled = enabled
            self.micaChanged.emit()

    @Slot(str)
    def setEntryFile(self, value: str) -> None:
        value = value.strip()
        if value and value != self._entry_file:
            self._entry_file = value
            self.entryFileChanged.emit()
            self.refreshAll()

    @Slot(str)
    def setBrowserName(self, value: str) -> None:
        try:
            selected = BROWSER_KEYS_BY_NAME[value]
        except KeyError:
            self._raise_alert(
                "Unsupported browser",
                f"Choose one of: {', '.join(otj_log.BROWSER_NAMES.values())}.",
            )
            return
        self._browser_paths[self._browser_key] = Path(self._browser_executable)
        if selected != self._browser_key:
            self._browser_key = selected
            self._browser_executable = str(self._browser_paths[selected])
            self.browserNameChanged.emit()
            self.browserExecutableChanged.emit()

    @Slot(str)
    def setBrowserExecutable(self, value: str) -> None:
        self._browser_executable = value
        self._browser_paths[self._browser_key] = Path(value)
        self.browserExecutableChanged.emit()

    @Slot(str)
    def setLimit(self, value: str) -> None:
        if value != self._limit:
            self._limit = value
            self.limitChanged.emit()

    @Slot(str)
    def setTheme(self, theme: str) -> None:
        if theme not in {"light", "dark"}:
            self._raise_alert("Unsupported theme", "Choose light or dark appearance.")
            return
        if theme == self._theme:
            return
        self._theme = theme
        self._apply_color_scheme()
        self.themeChanged.emit()
        try:
            write_theme_preference(THEME_PATH, self._theme)
        except ValueError as exc:
            self._raise_alert("Theme preference not saved", str(exc))

    @Slot()
    def toggleTheme(self) -> None:
        self.setTheme("dark" if self._theme == "light" else "light")

    def _apply_color_scheme(self) -> None:
        application = QGuiApplication.instance()
        if isinstance(application, QGuiApplication):
            color_scheme = (
                Qt.ColorScheme.Dark if self._theme == "dark" else Qt.ColorScheme.Light
            )
            application.styleHints().setColorScheme(color_scheme)

    @Slot()
    def browseEntryFile(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            None,
            "Choose OTJ entries file",
            str(Path(self._entry_file).expanduser().parent),
            "Entry files (*.csv *.xlsx);;CSV files (*.csv);;Excel files (*.xlsx);;All files (*)",
        )
        if selected:
            self.setEntryFile(selected)

    @Slot()
    def browseBrowserExecutable(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            None,
            f"Choose {self.browserName} executable",
            "",
            "Applications (*.exe);;All files (*)",
        )
        if selected:
            self.setBrowserExecutable(selected)

    @Slot()
    def refreshAll(self) -> None:
        self.refreshEntries()
        self.refreshHistory()

    @Slot()
    def refreshEntries(self) -> None:
        try:
            entries = otj_log.read_entries(Path(self._entry_file).expanduser())
            logged = otj_log.read_log(otj_log.LOG_PATH)
        except (OSError, ValueError) as exc:
            self._entries_summary = "Could not load entries"
            self.entriesSummaryChanged.emit()
            self._raise_alert("Entry file error", str(exc))
            return

        rows: list[dict[str, str]] = []
        seen: set[tuple[str, int, str]] = set()
        pending_count = confirmed_count = review_count = 0
        for entry in entries:
            if entry.key in logged:
                status = (
                    "Confirmed"
                    if logged[entry.key] == "confirmed"
                    else "Review required"
                )
                if status == "Confirmed":
                    confirmed_count += 1
                else:
                    review_count += 1
            elif entry.key in seen:
                status = "Duplicate"
            else:
                status = "Pending"
                pending_count += 1
                seen.add(entry.key)
            rows.append(
                {
                    "entryDate": entry.entry_date.strftime("%d/%m/%Y"),
                    "duration": f"{entry.hours}h {entry.minutes}m",
                    "evidenceType": entry.evidence_type,
                    "evidenceName": entry.evidence_name or "Untitled evidence",
                    "description": entry.description,
                    "status": status,
                }
            )
        self._entry_model.replace(rows)
        self._total_entries = len(entries)
        self._pending_entries = pending_count
        self._confirmed_entries = confirmed_count
        self._review_entries = review_count
        self._entries_summary = (
            f"{len(entries)} entries loaded · {pending_count} pending"
        )
        self.entriesSummaryChanged.emit()
        self.entryCountsChanged.emit()

    @Slot()
    def refreshHistory(self) -> None:
        try:
            logged = otj_log.read_log(otj_log.LOG_PATH)
            records = otj_log.read_submission_history(otj_log.HISTORY_PATH)
        except (OSError, ValueError) as exc:
            self._raise_alert("History error", str(exc))
            return

        self._history_warning = ""
        try:
            current_entries = {
                entry.key: entry
                for entry in otj_log.read_entries(
                    Path(self._entry_file).expanduser()
                )
            }
        except (OSError, ValueError) as exc:
            current_entries = {}
            self._history_warning = (
                f" Some details may be incomplete: {exc}"
            )

        history_keys = {record.key for record in records}
        for key, status in logged.items():
            if key in history_keys:
                continue
            entry = current_entries.get(key)
            records.append(
                otj_log.SubmissionRecord(
                    status=status,
                    submitted_at=None,
                    batch_id="",
                    entry_date=date.fromisoformat(key[0]),
                    duration_minutes=key[1],
                    evidence_type=entry.evidence_type if entry else "Not in CSV",
                    sub_type=entry.sub_type if entry else "Not in CSV",
                    evidence_name=entry.evidence_name if entry else "Not in CSV",
                    description=(
                        entry.description if entry else "Details not in current CSV"
                    ),
                    description_hash=key[2],
                )
            )

        self._history_records = records
        batch_ids = sorted({record.batch_id for record in records if record.batch_id})
        self._history_batches = [ALL_BATCHES, LEGACY_BATCH, *batch_ids]
        available_dates = sorted(
            {
                (
                    record.submitted_at.astimezone().date()
                    if record.submitted_at is not None
                    else record.entry_date
                )
                for record in records
            }
        )
        self._history_dates = [ALL_DATES] + [
            item.strftime("%d/%m/%Y") for item in available_dates
        ]
        if self._history_batch not in self._history_batches:
            self._history_batch = ALL_BATCHES
        if self._history_from not in self._history_dates:
            self._history_from = ALL_DATES
        if self._history_to not in self._history_dates:
            self._history_to = ALL_DATES
        self.historyOptionsChanged.emit()
        self._apply_history_filters()

    @Slot(str, str, str, int, bool)
    def filterHistory(
        self,
        start_text: str,
        end_text: str,
        batch_filter: str,
        sort_index: int,
        descending: bool,
    ) -> None:
        self._history_from = start_text or ALL_DATES
        self._history_to = end_text or ALL_DATES
        self._history_batch = batch_filter or ALL_BATCHES
        self._history_sort_index = max(
            0, min(sort_index, len(self._history_sort_columns) - 1)
        )
        self._history_sort_reverse = descending
        self._apply_history_filters()

    @Slot()
    def clearHistoryFilters(self) -> None:
        self._history_from = ALL_DATES
        self._history_to = ALL_DATES
        self._history_batch = ALL_BATCHES
        self._history_sort_index = 0
        self._history_sort_reverse = True
        self.historyOptionsChanged.emit()
        self._apply_history_filters()

    def _apply_history_filters(self) -> None:
        try:
            start_date = self._parse_history_date(self._history_from)
            end_date = self._parse_history_date(self._history_to)
        except ValueError:
            self._raise_alert(
                "Invalid date",
                "Choose a history date in DD/MM/YYYY format.",
            )
            return
        if start_date and end_date and start_date > end_date:
            self._raise_alert(
                "Invalid date range",
                "The start date must be on or before the end date.",
            )
            return

        records: list[otj_log.SubmissionRecord] = []
        for record in self._history_records:
            if self._history_batch == LEGACY_BATCH and record.batch_id:
                continue
            if self._history_batch not in (ALL_BATCHES, LEGACY_BATCH):
                if record.batch_id != self._history_batch:
                    continue
            if start_date or end_date:
                filter_date = (
                    record.submitted_at.astimezone().date()
                    if record.submitted_at is not None
                    else record.entry_date
                )
                if start_date and filter_date < start_date:
                    continue
                if end_date and filter_date > end_date:
                    continue
            records.append(record)

        column = self._history_sort_columns[self._history_sort_index]
        if column == "submitted_at":
            known = [record for record in records if record.submitted_at is not None]
            legacy = [record for record in records if record.submitted_at is None]
            known.sort(
                key=self._submission_timestamp,
                reverse=self._history_sort_reverse,
            )
            legacy.sort(
                key=lambda record: record.entry_date,
                reverse=self._history_sort_reverse,
            )
            records = known + legacy
        else:
            records.sort(
                key=lambda record: self._history_sort_value(record, column),
                reverse=self._history_sort_reverse,
            )

        self._visible_history = records
        rows = []
        for record in records:
            rows.append(
                {
                    "submittedAt": (
                        record.submitted_at.astimezone().strftime(
                            "%d/%m/%Y %H:%M:%S"
                        )
                        if record.submitted_at
                        else "Unknown (legacy)"
                    ),
                    "batch": record.batch_id or LEGACY_BATCH,
                    "status": self._history_status(record),
                    "entryDate": record.entry_date.strftime("%d/%m/%Y"),
                    "duration": (
                        f"{record.duration_minutes // 60}h "
                        f"{record.duration_minutes % 60}m"
                    ),
                    "evidenceType": record.evidence_type,
                    "evidenceName": record.evidence_name or "Untitled evidence",
                    "description": record.description,
                }
            )
        self._history_model.replace(rows)
        unknown_count = sum(record.submitted_at is None for record in records)
        self._history_summary = (
            f"Showing {len(records)} of {len(self._history_records)} records · "
            f"{unknown_count} with legacy timestamps"
            f"{self._history_warning}"
        )
        self.historySummaryChanged.emit()

    @staticmethod
    def _parse_history_date(value: str) -> date | None:
        if not value or value == ALL_DATES:
            return None
        return datetime.strptime(value, "%d/%m/%Y").date()

    @staticmethod
    def _history_status(record: otj_log.SubmissionRecord) -> str:
        if record.status == "confirmed":
            return "Confirmed" if record.submitted_at else "Confirmed · legacy"
        if record.status in {"attempting", "uncertain"}:
            return "Review required"
        return record.status.capitalize()

    def _history_sort_value(
        self, record: otj_log.SubmissionRecord, column: str
    ) -> str | int | date:
        values: dict[str, str | int | date] = {
            "batch": record.batch_id or LEGACY_BATCH,
            "status": self._history_status(record),
            "entry_date": record.entry_date,
            "hours": record.duration_minutes,
            "evidence_type": record.evidence_type,
            "name": record.evidence_name,
            "description": record.description,
        }
        return values[column]

    @staticmethod
    def _submission_timestamp(record: otj_log.SubmissionRecord) -> float:
        if record.submitted_at is None:
            return 0.0
        return record.submitted_at.timestamp()

    @Slot(int)
    def showHistoryDetail(self, index: int) -> None:
        if not 0 <= index < len(self._visible_history):
            return
        record = self._visible_history[index]
        self._history_detail = "\n".join(
            (
                f"Status: {self._history_status(record)}",
                (
                    "Submitted at: "
                    + record.submitted_at.astimezone().strftime(
                        "%d/%m/%Y %H:%M:%S"
                    )
                    if record.submitted_at
                    else "Submitted at: Unknown (legacy entry)"
                ),
                f"Batch: {record.batch_id or LEGACY_BATCH}",
                f"Evidence date: {record.entry_date:%d/%m/%Y}",
                (
                    f"Duration: {record.duration_minutes // 60}h "
                    f"{record.duration_minutes % 60}m"
                ),
                f"Evidence type: {record.evidence_type}",
                f"Sub-type: {record.sub_type}",
                f"Evidence name: {record.evidence_name or '(blank)'}",
                "",
                record.description,
            )
        )
        self.historyDetailChanged.emit()

    @Slot()
    def startBrowser(self) -> None:
        browser_key = self._browser_key
        browser_name = otj_log.BROWSER_NAMES[browser_key]
        executable = Path(self._browser_executable).expanduser()
        if not executable.is_file():
            self._raise_alert(
                f"{browser_name} not found",
                f"Choose the location of the {browser_name} executable.",
            )
            return

        cdp_url = otj_log.browser_cdp_url(browser_key)
        try:
            with urllib.request.urlopen(f"{cdp_url}/json/version", timeout=1) as response:
                browser_info = json.load(response)
                if not isinstance(browser_info, dict):
                    raise ValueError("browser details were not a JSON object")
                browser_product = str(browser_info.get("Browser", "")).lower()
                expected_products = {
                    "brave": ("brave",),
                    "edge": ("edge", "edg/"),
                }[browser_key]
                if not any(
                    product in browser_product for product in expected_products
                ):
                    self._raise_alert(
                        "Unexpected browser on debugging port",
                        f"Port {cdp_url.rsplit(':', 1)[-1]} is responding as "
                        f"{browser_info.get('Browser', 'an unknown browser')}, "
                        f"not {browser_name}. The app will not attach to it.",
                    )
                    return
                answer = QMessageBox.question(
                    None,
                    "Browser already running",
                    f"A {browser_name} session is already listening on its "
                    "local debugging port. Reuse it only if it is the dedicated "
                    "OTJ browser window.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return
                self._append_activity(
                    f"Using the existing local {browser_name} connection."
                )
                return
        except ValueError as exc:
            self._raise_alert(
                "Could not identify browser session",
                f"Could not read browser details from {cdp_url}: {exc}",
            )
            return
        except OSError:
            pass

        profile = otj_log.APP_DATA_DIR / BROWSER_PROFILE_DIRS[browser_key]
        port = otj_log.BROWSER_CDP_PORTS[browser_key]
        try:
            profile.mkdir(parents=True, exist_ok=True)
            subprocess.Popen(
                [
                    str(executable),
                    f"--remote-debugging-port={port}",
                    f"--user-data-dir={profile}",
                    "--no-first-run",
                    "--start-maximized",
                    START_URL,
                ],
                cwd=str(otj_log.APP_DATA_DIR),
            )
        except OSError as exc:
            self._raise_alert(f"Could not start {browser_name}", str(exc))
            return
        self._append_activity(
            f"Started a dedicated {browser_name} profile. Log in and open the "
            "OTJ evidence form."
        )

    @Slot()
    def startDryRun(self) -> None:
        self._start_run(submit=False)

    @Slot()
    def startSubmit(self) -> None:
        self._start_run(submit=True)

    def _start_run(self, submit: bool) -> None:
        if self._running:
            return
        try:
            limit = self._get_limit()
            otj_log.read_entries(Path(self._entry_file).expanduser())
        except (OSError, ValueError) as exc:
            self._raise_alert("Invalid input", str(exc))
            return

        self._set_running(True)
        args = argparse.Namespace(
            csv=Path(self._entry_file).expanduser(),
            submit=submit,
            attach=True,
            browser=self._browser_key,
            limit=limit,
        )
        self._active_browser = args.browser
        threading.Thread(
            target=self._run_worker, args=(args,), daemon=True
        ).start()

    def _get_limit(self) -> int | None:
        value = self._limit.strip()
        if not value:
            return None
        try:
            limit = int(value)
        except ValueError as exc:
            raise ValueError(
                "Maximum pending rows must be a positive whole number."
            ) from exc
        if limit < 1:
            raise ValueError("Maximum pending rows must be at least 1.")
        return limit

    def _run_worker(self, args: argparse.Namespace) -> None:
        try:
            result = otj_log.run(
                args,
                emit=self._append_activity,
                confirm_submit=self._confirm_submit,
                review_filled=self._review_filled,
            )
            self.runFinished.emit(result)
        except Exception as exc:
            details = (
                f"OTJ script failure at "
                f"{otj_log.datetime.now().astimezone().isoformat()}\n"
                f"{traceback.format_exc()}"
            )
            try:
                otj_log.ERROR_LOG_PATH.write_text(details, encoding="utf-8")
                self._append_activity(
                    f"Full error details saved to {otj_log.ERROR_LOG_PATH}"
                )
            except OSError as log_error:
                self._append_activity(f"Could not write error log: {log_error}")
            self._raise_alert("OTJ run failed", str(exc))
            self.runFinished.emit(1)

    def _confirm_submit(self, entries: list[otj_log.Entry]) -> bool:
        event = threading.Event()
        self._confirmation_event = event
        self._confirmation_result = False
        listing = "\n\n".join(
            (
                f"CSV row {entry.row_number} · "
                f"{entry.entry_date:%d/%m/%Y} · "
                f"{entry.hours}h {entry.minutes}m · "
                f"{entry.evidence_type} · "
                f"{entry.evidence_name or '(blank)'}\n{entry.description}"
            )
            for entry in entries
        )
        self.confirmationRequested.emit(
            f"{len(entries)} pending row(s) will be submitted. "
            "Review the list, then type YES to continue.\n\n"
            f"{listing}"
        )
        event.wait()
        self._confirmation_event = None
        return self._confirmation_result

    @Slot(bool)
    def completeConfirmation(self, confirmed: bool) -> None:
        self._confirmation_result = confirmed
        if self._confirmation_event is not None:
            self._confirmation_event.set()

    def _review_filled(self, row_number: int) -> None:
        event = threading.Event()
        self._review_event = event
        browser_name = otj_log.BROWSER_NAMES[self._active_browser]
        self.reviewRequested.emit(
            f"CSV row {row_number} has been filled in {browser_name}. "
            "Review it there; nothing has been saved. Select Continue to disconnect."
        )
        event.wait()
        self._review_event = None

    @Slot()
    def completeReview(self) -> None:
        if self._review_event is not None:
            self._review_event.set()

    @Slot()
    def warnCloseDuringRun(self) -> None:
        self._raise_alert(
            "Run in progress",
            "Wait for the current browser operation to finish before closing.",
        )

    def _set_running(self, value: bool) -> None:
        if value != self._running:
            self._running = value
            self.runningChanged.emit()

    @Slot(int)
    def _finish_run(self, code: int) -> None:
        self._set_running(False)
        self._append_activity("Run completed." if code == 0 else "Run failed.")
        self.refreshEntries()
        self.refreshHistory()

    def _append_activity(self, text: str) -> None:
        with self._activity_lock:
            self._activity_lines.extend(text.splitlines() or [text])
            self._activity_lines = self._activity_lines[-250:]
        self.activityChanged.emit()

    def _raise_alert(self, title: str, message: str) -> None:
        if self._ui_ready:
            self.alertRaised.emit(title, message)
        else:
            self._startup_alerts.append((title, message))


def main() -> int:
    application = QApplication(sys.argv)
    application.setApplicationName("Auto OTJ Logger")
    application.setFont(QFont("Segoe UI Variable", 10))
    QQuickStyle.setStyle("FluentWinUI3")
    try:
        otj_log.prepare_app_data()
    except OSError as exc:
        QMessageBox.critical(None, "Could not prepare app data", str(exc))
        return 1

    bridge = OtjBridge()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", bridge)
    engine.load(QUrl.fromLocalFile(str(QML_PATH)))
    if not engine.rootObjects():
        QMessageBox.critical(
            None,
            "Could not load interface",
            f"The Qt Quick interface could not be loaded from {QML_PATH}.",
        )
        return 1

    window = engine.rootObjects()[0]
    if not isinstance(window, QQuickWindow):
        QMessageBox.critical(None, "Could not load interface", "The QML root is not a window.")
        return 1
    bridge.uiReady()
    bridge.setMicaEnabled(apply_windows_mica_backdrop(window))
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
