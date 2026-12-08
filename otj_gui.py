"""Desktop interface for preparing and submitting OTJ evidence entries."""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import queue
import subprocess
import sys
import threading
import traceback
import urllib.request
from datetime import date, datetime
from pathlib import Path
from tkinter import (
    END,
    StringVar,
    Tk,
    Text,
    Toplevel,
    filedialog,
    messagebox,
    scrolledtext,
    ttk,
)
from typing import Callable

import otj_log
import sv_ttk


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


def apply_windows_mica_backdrop(root: Tk) -> bool:
    if sys.platform != "win32" or sys.getwindowsversion().build < 22000:
        return False
    root.update_idletasks()
    backdrop_type = ctypes.c_int(DWMSBT_MAINWINDOW)
    result = ctypes.windll.dwmapi.DwmSetWindowAttribute(
        ctypes.c_void_p(root.winfo_id()),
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


class OtjLoggerApp:
    def __init__(self, root: Tk) -> None:
        self.root = root
        self.root.title("Auto OTJ Logger")
        self.root.geometry("1180x800")
        self.root.minsize(900, 640)
        self.root.state("zoomed")
        try:
            self.theme_name = read_theme_preference(THEME_PATH)
        except ValueError as exc:
            self.theme_name = "light"
            messagebox.showerror("Theme preference error", str(exc), parent=self.root)
        sv_ttk.set_theme(self.theme_name)
        self._configure_styles()
        self.events: queue.Queue[Callable[[], None]] = queue.Queue()
        self.running = False
        self.csv_path = StringVar(value=str(otj_log.EXAMPLE_XLSX_PATH))
        default_browser = "edge" if EDGE_DEFAULT.is_file() else "brave"
        self.browser_choice = StringVar(
            value=otj_log.BROWSER_NAMES[default_browser]
        )
        self.browser_paths: dict[str, Path] = {
            "brave": BRAVE_DEFAULT,
            "edge": EDGE_DEFAULT,
        }
        self.browser_path = StringVar(
            value=str(self.browser_paths[default_browser])
        )
        self.active_browser = default_browser
        self.limit = StringVar()
        self.history_from = StringVar(value=ALL_DATES)
        self.history_to = StringVar(value=ALL_DATES)
        self.history_batch = StringVar(value=ALL_BATCHES)
        self.history_records: list[otj_log.SubmissionRecord] = []
        self.visible_history: list[otj_log.SubmissionRecord] = []
        self.history_sort_column = "submitted_at"
        self.history_sort_reverse = True

        self._build_ui()
        self._apply_theme()
        apply_windows_mica_backdrop(self.root)
        self.refresh_entries()
        self.refresh_history()
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self.root.after(100, self._drain_events)

    def _build_ui(self) -> None:
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True)
        logger_tab = ttk.Frame(notebook)
        history_tab = ttk.Frame(notebook, padding=(22, 18))
        notebook.add(logger_tab, text="Logger")
        notebook.add(history_tab, text="Submission history")

        container = ttk.Frame(logger_tab, padding=(22, 18))
        container.pack(fill="both", expand=True)
        container.columnconfigure(1, weight=1)
        container.rowconfigure(4, weight=3)
        container.rowconfigure(7, weight=1)

        header = ttk.Frame(container)
        header.grid(row=0, column=0, columnspan=4, sticky="ew", pady=(0, 16))
        header.columnconfigure(0, weight=1)
        ttk.Label(
            header, text="Auto OTJ Logger", style="Title.TLabel"
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            header,
            text="Review your learning evidence, then safely fill or submit it.",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))
        self.theme_button = ttk.Button(
            header, text="Switch to dark", command=self._toggle_theme
        )
        self.theme_button.grid(row=0, column=1, rowspan=2, sticky="e", padx=(12, 0))

        settings = ttk.LabelFrame(
            container, text="Configuration", padding=(14, 10)
        )
        settings.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(0, 12))
        settings.columnconfigure(1, weight=1)

        ttk.Label(settings, text="Entries file").grid(
            row=0, column=0, sticky="w", padx=(0, 10), pady=5
        )
        ttk.Entry(settings, textvariable=self.csv_path).grid(
            row=0, column=1, sticky="ew", pady=5
        )
        ttk.Button(settings, text="Browse...", command=self._browse_csv).grid(
            row=0, column=2, padx=(10, 0), pady=5
        )

        ttk.Label(settings, text="Browser").grid(
            row=1, column=0, sticky="w", padx=(0, 10), pady=5
        )
        self.browser_combo = ttk.Combobox(
            settings,
            textvariable=self.browser_choice,
            values=tuple(otj_log.BROWSER_NAMES.values()),
            state="readonly",
            width=20,
        )
        self.browser_combo.grid(row=1, column=1, sticky="w", pady=5)
        self.browser_combo.bind(
            "<<ComboboxSelected>>", self._on_browser_changed
        )

        ttk.Label(settings, text="Browser executable").grid(
            row=2, column=0, sticky="w", padx=(0, 10), pady=5
        )
        self.browser_executable_entry = ttk.Entry(
            settings, textvariable=self.browser_path
        )
        self.browser_executable_entry.grid(
            row=2, column=1, sticky="ew", pady=5
        )
        self.browser_browse_button = ttk.Button(
            settings, text="Browse...", command=self._browse_browser
        )
        self.browser_browse_button.grid(
            row=2, column=2, padx=(10, 0), pady=5
        )

        setup = ttk.Frame(settings)
        setup.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(8, 2))
        self.start_browser_button = ttk.Button(
            setup,
            text="Start dedicated browser window",
            command=self.start_browser,
        )
        self.start_browser_button.pack(side="left")
        ttk.Label(
            setup,
            text="Sign in, complete any CAPTCHA, then open the New Learning Log form.",
            style="Subtitle.TLabel",
            wraplength=760,
        ).pack(side="left", padx=14)

        actions = ttk.Frame(container)
        actions.grid(row=2, column=0, columnspan=4, sticky="ew", pady=(0, 10))
        ttk.Label(actions, text="Max pending rows (blank = all):").pack(side="left")
        ttk.Entry(actions, textvariable=self.limit, width=8).pack(
            side="left", padx=(8, 12)
        )
        self.refresh_button = ttk.Button(
            actions, text="Refresh entries", command=self.refresh_all
        )
        self.refresh_button.pack(side="left", padx=(0, 8))
        self.dry_run_button = ttk.Button(
            actions,
            text="Dry run: fill one row",
            command=self.start_dry_run,
            style="Accent.TButton",
        )
        self.dry_run_button.pack(side="right")
        self.submit_button = ttk.Button(
            actions,
            text="Submit pending rows...",
            command=self.start_submit,
            style="Submit.TButton",
        )
        self.submit_button.pack(side="right", padx=(0, 8))

        columns = ("date", "hours", "type", "name", "status", "description")
        self.entries = ttk.Treeview(
            container, columns=columns, show="headings", selectmode="browse"
        )
        headings = {
            "date": ("Date", 95),
            "hours": ("Hours", 75),
            "type": ("Evidence type", 205),
            "name": ("Evidence name", 190),
            "status": ("Status", 130),
            "description": ("Description", 420),
        }
        for column, (heading, width) in headings.items():
            self.entries.heading(column, text=heading)
            self.entries.column(column, width=width, minwidth=55, stretch=True)
        self.entries.grid(row=4, column=0, columnspan=3, sticky="nsew")
        vertical = ttk.Scrollbar(
            container, orient="vertical", command=self.entries.yview
        )
        vertical.grid(row=4, column=3, sticky="ns")
        horizontal = ttk.Scrollbar(
            container, orient="horizontal", command=self.entries.xview
        )
        horizontal.grid(row=5, column=0, columnspan=3, sticky="ew")
        self.entries.configure(
            yscrollcommand=vertical.set, xscrollcommand=horizontal.set
        )

        self.summary = ttk.Label(container, text="No entries loaded")
        self.summary.grid(row=3, column=0, columnspan=4, sticky="w", pady=(0, 8))

        ttk.Label(container, text="Activity").grid(
            row=6, column=0, columnspan=3, sticky="nw", pady=(12, 4)
        )
        self.activity = scrolledtext.ScrolledText(
            container,
            height=6,
            wrap="word",
            state="disabled",
            relief="flat",
            borderwidth=0,
            padx=10,
            pady=8,
        )
        self.activity.grid(row=7, column=0, columnspan=4, sticky="nsew")

        ttk.Label(
            container,
            text=(
                "Dry run never saves  |  Submission requires typing YES  |  "
                "Login and CAPTCHA are always handled by you"
            ),
            style="Subtitle.TLabel",
        ).grid(row=8, column=0, columnspan=4, sticky="w", pady=(10, 0))
        self._build_history_ui(history_tab)

    def _build_history_ui(self, container: ttk.Frame) -> None:
        container.columnconfigure(0, weight=1)
        container.rowconfigure(4, weight=1)

        ttk.Label(
            container, text="Submission history", style="Title.TLabel"
        ).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(
            container,
            text=(
                "Confirmed submissions are timestamped and grouped by submit "
                "batch. Dates use DD/MM/YYYY. For older entries, the evidence "
                "date is used because submission times were not recorded."
            ),
            style="Subtitle.TLabel",
            wraplength=1000,
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 14))

        filters = ttk.LabelFrame(container, text="Filter history", padding=12)
        filters.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(0, 12))
        ttk.Label(filters, text="Date from").grid(
            row=0, column=0, sticky="w", padx=(0, 6)
        )
        self.history_from_box = ttk.Combobox(
            filters,
            textvariable=self.history_from,
            state="readonly",
            width=12,
            values=(ALL_DATES,),
        )
        self.history_from_box.grid(
            row=0, column=1, padx=(0, 14)
        )
        ttk.Label(filters, text="to").grid(row=0, column=2, padx=(0, 6))
        self.history_to_box = ttk.Combobox(
            filters,
            textvariable=self.history_to,
            state="readonly",
            width=12,
            values=(ALL_DATES,),
        )
        self.history_to_box.grid(
            row=0, column=3, padx=(0, 14)
        )
        ttk.Label(filters, text="Batch").grid(row=0, column=4, padx=(0, 6))
        self.history_batch_box = ttk.Combobox(
            filters,
            textvariable=self.history_batch,
            state="readonly",
            width=20,
        )
        self.history_batch_box.grid(row=0, column=5, padx=(0, 10))
        self.history_batch_box.bind(
            "<<ComboboxSelected>>", self._on_history_batch_selected
        )
        ttk.Button(
            filters, text="Apply", command=self._populate_history
        ).grid(row=0, column=6, padx=(0, 6))
        ttk.Button(
            filters, text="Clear", command=self._clear_history_filters
        ).grid(row=0, column=7, padx=(0, 6))
        ttk.Button(
            filters, text="Refresh", command=self.refresh_history
        ).grid(row=0, column=8)
        for column in (1, 3, 5):
            filters.columnconfigure(column, weight=1)

        self.history_summary = ttk.Label(container, text="No submissions recorded")
        self.history_summary.grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(0, 6)
        )

        columns = (
            "submitted_at",
            "batch",
            "status",
            "entry_date",
            "hours",
            "evidence_type",
            "name",
            "description",
        )
        self.history_tree = ttk.Treeview(
            container, columns=columns, show="headings", selectmode="browse"
        )
        headings = {
            "submitted_at": ("Submitted at", 170),
            "batch": ("Batch", 115),
            "status": ("Status", 125),
            "entry_date": ("Evidence date", 110),
            "hours": ("Hours", 75),
            "evidence_type": ("Evidence type", 190),
            "name": ("Evidence name", 180),
            "description": ("Description", 360),
        }
        for column, (heading, width) in headings.items():
            self.history_tree.heading(
                column,
                text=heading,
                command=lambda key=column: self._sort_history(key),
            )
            self.history_tree.column(
                column, width=width, minwidth=55, stretch=True
            )
        self.history_tree.grid(row=4, column=0, columnspan=2, sticky="nsew")
        vertical = ttk.Scrollbar(
            container, orient="vertical", command=self.history_tree.yview
        )
        vertical.grid(row=4, column=2, sticky="ns")
        horizontal = ttk.Scrollbar(
            container, orient="horizontal", command=self.history_tree.xview
        )
        horizontal.grid(row=5, column=0, columnspan=2, sticky="ew")
        self.history_tree.configure(
            yscrollcommand=vertical.set, xscrollcommand=horizontal.set
        )
        self.history_tree.bind(
            "<Double-1>",
            lambda event: self._show_history_detail(
                self.history_tree.identify_row(event.y)
            ),
        )
        ttk.Label(
            container,
            text="Select a column heading to sort. Double-click a row for full details.",
            style="Subtitle.TLabel",
        ).grid(row=6, column=0, columnspan=3, sticky="w", pady=(10, 0))

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        dark = self.theme_name == "dark"
        style.configure("Title.TLabel", font=("Segoe UI", 24, "bold"))
        style.configure("Subtitle.TLabel", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 9), padding=(14, 9))
        style.configure("TEntry", padding=(8, 6))
        style.configure(
            "Treeview", font=("Segoe UI", 9), rowheight=36, borderwidth=0
        )
        style.configure(
            "Treeview.Heading",
            font=("Segoe UI", 9, "bold"),
            padding=(10, 10),
        )
        style.configure(
            "Accent.TButton",
            background="#0078d4",
            foreground="#ffffff",
            borderwidth=0,
        )
        style.map(
            "Accent.TButton",
            background=[("active", "#106ebe"), ("disabled", "#7a9fbd")],
            foreground=[("disabled", "#f2f2f2")],
        )
        style.configure(
            "Submit.TButton",
            background="#a4262c" if dark else "#c43135",
            foreground="#ffffff",
            borderwidth=0,
        )
        style.map(
            "Submit.TButton",
            background=[("active", "#8e1f24"), ("disabled", "#8b6869")],
            foreground=[("disabled", "#f2f2f2")],
        )

    def _apply_theme(self) -> None:
        dark = self.theme_name == "dark"
        status_colors = (
            {
                "pending": ("#1e3a5f", "#bfdbfe"),
                "confirmed": ("#1f452b", "#bbf7d0"),
                "review": ("#573619", "#fed7aa"),
                "duplicate": ("#3f3f46", "#e4e4e7"),
            }
            if dark
            else {
                "pending": ("#edf5ff", "#174b7f"),
                "confirmed": ("#edf8ef", "#206437"),
                "review": ("#fff4e5", "#7a4b00"),
                "duplicate": ("#f4f4f5", "#52525b"),
            }
        )
        for tag, (background, foreground) in status_colors.items():
            self.entries.tag_configure(
                tag, background=background, foreground=foreground
            )
        self._style_text_widget(self.activity)

    def _style_text_widget(self, widget: Text) -> None:
        dark = self.theme_name == "dark"
        background = "#1c1c1c" if dark else "#fafafa"
        foreground = "#f2f2f2" if dark else "#1c1c1c"
        widget.configure(
            background=background,
            foreground=foreground,
            insertbackground=foreground,
            selectbackground="#0078d4",
            selectforeground="#ffffff",
            highlightthickness=1,
            highlightbackground="#333333" if dark else "#e5e5e5",
            highlightcolor="#0078d4",
        )

    def _toggle_theme(self) -> None:
        self.theme_name = "dark" if self.theme_name == "light" else "light"
        sv_ttk.set_theme(self.theme_name)
        self._configure_styles()
        self.theme_button.configure(
            text="Switch to light" if self.theme_name == "dark" else "Switch to dark"
        )
        self._apply_theme()
        try:
            write_theme_preference(THEME_PATH, self.theme_name)
        except ValueError as exc:
            messagebox.showerror(
                "Theme preference not saved", str(exc), parent=self.root
            )

    def _browse_csv(self) -> None:
        selected = filedialog.askopenfilename(
            title="Choose OTJ entries file",
            filetypes=(
                ("Entry files", "*.csv *.xlsx"),
                ("CSV files", "*.csv"),
                ("Excel files", "*.xlsx"),
                ("All files", "*.*"),
            ),
            initialdir=str(Path(self.csv_path.get()).parent),
        )
        if selected:
            self.csv_path.set(selected)
            self.refresh_all()

    def _selected_browser_key(self) -> str:
        try:
            return BROWSER_KEYS_BY_NAME[self.browser_choice.get()]
        except KeyError as exc:
            raise ValueError(
                f"unsupported browser selection: {self.browser_choice.get()!r}"
            ) from exc

    def _on_browser_changed(self, _event: object) -> None:
        if getattr(_event, "widget", None) is not self.browser_combo:
            return
        self.browser_paths[self.active_browser] = Path(self.browser_path.get())
        selected_browser = self._selected_browser_key()
        self.active_browser = selected_browser
        self.browser_path.set(str(self.browser_paths[selected_browser]))

    def _browse_browser(self) -> None:
        browser_name = self.browser_choice.get()
        selected = filedialog.askopenfilename(
            title=f"Choose {browser_name} executable",
            filetypes=(("Applications", "*.exe"), ("All files", "*.*")),
        )
        if selected:
            self.browser_path.set(selected)
            self.browser_paths[self._selected_browser_key()] = Path(selected)

    def _append_activity(self, text: str) -> None:
        self.activity.configure(state="normal")
        self.activity.insert(END, text + "\n")
        self.activity.see(END)
        self.activity.configure(state="disabled")

    def _drain_events(self) -> None:
        while True:
            try:
                callback = self.events.get_nowait()
            except queue.Empty:
                break
            callback()
        self.root.after(100, self._drain_events)

    def refresh_entries(self) -> None:
        try:
            entries = otj_log.read_entries(Path(self.csv_path.get()).expanduser())
            logged = otj_log.read_log(otj_log.LOG_PATH)
        except (OSError, ValueError) as exc:
            self.summary.configure(text="Could not load entries")
            messagebox.showerror("Entry file error", str(exc), parent=self.root)
            return

        for item in self.entries.get_children():
            self.entries.delete(item)
        seen: set[tuple[str, int, str]] = set()
        pending_count = 0
        for entry in entries:
            if entry.key in logged:
                status = (
                    "Confirmed"
                    if logged[entry.key] == "confirmed"
                    else "Review required"
                )
            elif entry.key in seen:
                status = "Duplicate"
            else:
                status = "Pending"
                pending_count += 1
                seen.add(entry.key)
            self.entries.insert(
                "",
                END,
                tags=(
                    {
                        "Pending": "pending",
                        "Confirmed": "confirmed",
                        "Review required": "review",
                        "Duplicate": "duplicate",
                    }[status],
                ),
                values=(
                    entry.entry_date.strftime("%d/%m/%Y"),
                    f"{entry.hours}h {entry.minutes}m",
                    entry.evidence_type,
                    entry.evidence_name,
                    status,
                    entry.description,
                ),
            )
        self.summary.configure(
            text=f"{len(entries)} entries loaded | {pending_count} pending"
        )

    def refresh_all(self) -> None:
        self.refresh_entries()
        self.refresh_history()

    def refresh_history(self) -> None:
        try:
            logged = otj_log.read_log(otj_log.LOG_PATH)
            records = otj_log.read_submission_history(otj_log.HISTORY_PATH)
        except (OSError, ValueError) as exc:
            messagebox.showerror("History error", str(exc), parent=self.root)
            return

        current_entries: dict[tuple[str, int, str], otj_log.Entry] = {}
        self.history_warning = ""
        try:
            current_entries = {
                entry.key: entry
                for entry in otj_log.read_entries(
                    Path(self.csv_path.get()).expanduser()
                )
            }
        except ValueError as exc:
            self.history_warning = (
                f" Older submission details may be incomplete: {exc}"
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

        self.history_records = records
        batches = sorted({record.batch_id for record in records if record.batch_id})
        values = (ALL_BATCHES, LEGACY_BATCH, *batches)
        self.history_batch_box.configure(values=values)
        if self.history_batch.get() not in values:
            self.history_batch.set(ALL_BATCHES)

        dates = sorted(
            {
                (
                    record.submitted_at.astimezone().date()
                    if record.submitted_at is not None
                    else record.entry_date
                )
                for record in records
            }
        )
        date_values = (ALL_DATES,) + tuple(
            available_date.strftime("%d/%m/%Y") for available_date in dates
        )
        for date_box, date_filter in (
            (self.history_from_box, self.history_from),
            (self.history_to_box, self.history_to),
        ):
            date_box.configure(values=date_values)
            if date_filter.get() not in date_values:
                date_filter.set(ALL_DATES)
        self._populate_history()

    @staticmethod
    def _parse_history_date(value: str) -> date | None:
        if not value or value == ALL_DATES:
            return None
        return datetime.strptime(value, "%d/%m/%Y").date()

    def _on_history_batch_selected(self, event) -> None:
        if event.widget is self.history_batch_box:
            self._populate_history()

    def _populate_history(self) -> None:
        start_text = self.history_from.get().strip()
        end_text = self.history_to.get().strip()
        try:
            start_date = self._parse_history_date(start_text)
            end_date = self._parse_history_date(end_text)
        except ValueError:
            messagebox.showerror(
                "Invalid date",
                "Choose a submission date in DD/MM/YYYY format.",
                parent=self.root,
            )
            return
        if start_date and end_date and start_date > end_date:
            messagebox.showerror(
                "Invalid date range",
                "The start date must be on or before the end date.",
                parent=self.root,
            )
            return

        batch_filter = self.history_batch.get()
        records: list[otj_log.SubmissionRecord] = []
        for record in self.history_records:
            if batch_filter == LEGACY_BATCH and record.batch_id:
                continue
            if batch_filter not in (ALL_BATCHES, LEGACY_BATCH):
                if record.batch_id != batch_filter:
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

        sort_column = self.history_sort_column
        if sort_column == "submitted_at":
            known = [record for record in records if record.submitted_at is not None]
            legacy = [record for record in records if record.submitted_at is None]
            known.sort(
                key=lambda record: (
                    record.submitted_at.timestamp()
                    if record.submitted_at is not None
                    else 0.0
                ),
                reverse=self.history_sort_reverse,
            )
            legacy.sort(
                key=lambda record: record.entry_date,
                reverse=self.history_sort_reverse,
            )
            records = known + legacy
        else:
            records.sort(
                key=lambda record: self._history_sort_value(record, sort_column),
                reverse=self.history_sort_reverse,
            )

        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        self.visible_history = records
        for index, record in enumerate(records):
            submitted_at = (
                record.submitted_at.astimezone().strftime("%d/%m/%Y %H:%M:%S")
                if record.submitted_at
                else "Unknown (legacy)"
            )
            self.history_tree.insert(
                "",
                END,
                iid=str(index),
                values=(
                    submitted_at,
                    record.batch_id or LEGACY_BATCH,
                    self._history_status(record),
                    record.entry_date.strftime("%d/%m/%Y"),
                    f"{record.duration_minutes // 60}h "
                    f"{record.duration_minutes % 60}m",
                    record.evidence_type,
                    record.evidence_name,
                    record.description,
                ),
            )

        unknown_count = sum(record.submitted_at is None for record in records)
        self.history_summary.configure(
            text=(
                f"Showing {len(records)} of {len(self.history_records)} records"
                f" | {unknown_count} with unknown submission time/batch"
                f"{self.history_warning}"
            )
        )

    def _history_sort_value(
        self, record: otj_log.SubmissionRecord, column: str
    ) -> str | int | date:
        values = {
            "batch": record.batch_id or LEGACY_BATCH,
            "status": self._history_status(record),
            "entry_date": record.entry_date,
            "hours": record.duration_minutes,
            "evidence_type": record.evidence_type,
            "name": record.evidence_name,
            "description": record.description,
        }
        return values[column]

    def _history_status(self, record: otj_log.SubmissionRecord) -> str:
        if record.status == "confirmed":
            return "Confirmed" if record.submitted_at else "Confirmed (legacy)"
        if record.status in {"attempting", "uncertain"}:
            return "Review required"
        return record.status.capitalize()

    def _sort_history(self, column: str) -> None:
        if self.history_sort_column == column:
            self.history_sort_reverse = not self.history_sort_reverse
        else:
            self.history_sort_column = column
            self.history_sort_reverse = False
        self._populate_history()

    def _clear_history_filters(self) -> None:
        self.history_from.set(ALL_DATES)
        self.history_to.set(ALL_DATES)
        self.history_batch.set(ALL_BATCHES)
        self._populate_history()

    def _show_history_detail(self, row: str) -> None:
        if not row:
            return
        self.history_tree.selection_set(row)
        record = self.visible_history[int(row)]

        dialog = Toplevel(self.root)
        dialog.title("Submission details")
        dialog.transient(self.root)
        dialog.geometry("720x560")
        details = (
            ("Status", self._history_status(record)),
            (
                "Submitted at",
                record.submitted_at.astimezone().strftime("%d/%m/%Y %H:%M:%S")
                if record.submitted_at
                else "Unknown (legacy entry)",
            ),
            ("Batch", record.batch_id or LEGACY_BATCH),
            ("Evidence date", record.entry_date.strftime("%d/%m/%Y")),
            (
                "Duration",
                f"{record.duration_minutes // 60}h "
                f"{record.duration_minutes % 60}m",
            ),
            ("Evidence type", record.evidence_type),
            ("Sub-type", record.sub_type),
            ("Evidence name", record.evidence_name),
        )
        for label, value in details:
            ttk.Label(
                dialog, text=f"{label}: {value}", wraplength=680
            ).pack(anchor="w", padx=16, pady=(8, 0))
        description = scrolledtext.ScrolledText(
            dialog, height=10, wrap="word", relief="flat", borderwidth=0
        )
        self._style_text_widget(description)
        description.insert("1.0", record.description)
        description.configure(state="disabled")
        description.pack(fill="both", expand=True, padx=16, pady=14)

    def start_browser(self) -> None:
        browser_choice = self._selected_browser_key()
        browser_name = otj_log.BROWSER_NAMES[browser_choice]
        executable = Path(self.browser_path.get()).expanduser()
        if not executable.is_file():
            messagebox.showerror(
                f"{browser_name} not found",
                f"Choose the location of the {browser_name} executable.",
                parent=self.root,
            )
            return
        cdp_url = otj_log.browser_cdp_url(browser_choice)
        try:
            with urllib.request.urlopen(f"{cdp_url}/json/version", timeout=1) as response:
                browser_info = json.load(response)
                if not isinstance(browser_info, dict):
                    raise ValueError("browser details were not a JSON object")
                browser_product = str(browser_info.get("Browser", "")).lower()
                expected_products = {
                    "brave": ("brave",),
                    "edge": ("edge", "edg/"),
                }[browser_choice]
                if not any(
                    product in browser_product for product in expected_products
                ):
                    messagebox.showerror(
                        "Unexpected browser on debugging port",
                        f"Port {cdp_url.rsplit(':', 1)[-1]} is responding as "
                        f"{browser_info.get('Browser', 'an unknown browser')}, "
                        f"not {browser_name}. The app will not attach to it.",
                        parent=self.root,
                    )
                    return
                if not messagebox.askyesno(
                    "Browser already running",
                    f"A {browser_name} session is already listening on its "
                    "local debugging port. Reuse it only if it is the dedicated "
                    "OTJ browser window.",
                    parent=self.root,
                ):
                    return
                self._append_activity(
                    f"Using the existing local {browser_name} connection."
                )
                return
        except ValueError as exc:
            messagebox.showerror(
                "Could not identify browser session",
                f"Could not read browser details from {cdp_url}: {exc}",
                parent=self.root,
            )
            return
        except OSError:
            pass

        profile = (
            otj_log.APP_DATA_DIR
            / BROWSER_PROFILE_DIRS[browser_choice]
        )
        port = otj_log.BROWSER_CDP_PORTS[browser_choice]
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
            messagebox.showerror(
                f"Could not start {browser_name}", str(exc), parent=self.root
            )
            return
        self._append_activity(
            f"Started a dedicated {browser_name} profile. Log in and open the "
            "OTJ evidence form."
        )

    def _get_limit(self) -> int | None:
        value = self.limit.get().strip()
        if not value:
            return None
        try:
            limit = int(value)
        except ValueError:
            raise ValueError("Maximum pending rows must be a positive whole number.")
        if limit < 1:
            raise ValueError("Maximum pending rows must be at least 1.")
        return limit

    def start_dry_run(self) -> None:
        self._start_run(submit=False)

    def start_submit(self) -> None:
        self._start_run(submit=True)

    def _start_run(self, submit: bool) -> None:
        if self.running:
            return
        try:
            limit = self._get_limit()
            otj_log.read_entries(Path(self.csv_path.get()).expanduser())
        except ValueError as exc:
            messagebox.showerror("Invalid input", str(exc), parent=self.root)
            return

        self.running = True
        self._set_running_state(True)
        args = argparse.Namespace(
            csv=Path(self.csv_path.get()).expanduser(),
            submit=submit,
            attach=True,
            browser=self._selected_browser_key(),
            limit=limit,
        )
        self.active_browser = args.browser
        threading.Thread(
            target=self._run_worker, args=(args,), daemon=True
        ).start()

    def _run_worker(self, args: argparse.Namespace) -> None:
        try:
            result = otj_log.run(
                args,
                emit=lambda text: self.events.put(
                    lambda message=text: self._append_activity(message)
                ),
                confirm_submit=self._confirm_submit,
                review_filled=self._review_filled,
            )
            self.events.put(lambda code=result: self._finish_run(code))
        except Exception as exc:
            details = (
                f"OTJ script failure at "
                f"{otj_log.datetime.now().astimezone().isoformat()}\n"
                f"{traceback.format_exc()}"
            )
            try:
                otj_log.ERROR_LOG_PATH.write_text(details, encoding="utf-8")
                self.events.put(
                    lambda: self._append_activity(
                        f"Full error details saved to {otj_log.ERROR_LOG_PATH}"
                    )
                )
            except OSError as log_error:
                self.events.put(
                    lambda error=log_error: self._append_activity(
                        f"Could not write error log: {error}"
                    )
                )
            self.events.put(
                lambda error=exc: self._show_run_error(error)
            )
            self.events.put(lambda: self._finish_run(1))

    def _confirm_submit(self, entries: list[otj_log.Entry]) -> bool:
        completed = threading.Event()
        result = {"confirmed": False}
        self.events.put(
            lambda: self._show_confirmation(entries, result, completed)
        )
        completed.wait()
        return result["confirmed"]

    def _show_confirmation(
        self,
        entries: list[otj_log.Entry],
        result: dict[str, bool],
        completed: threading.Event,
    ) -> None:
        dialog = Toplevel(self.root)
        dialog.title("Confirm OTJ submission")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.geometry("720x420")
        ttk.Label(
            dialog,
            text=(
                f"{len(entries)} pending row(s) will be submitted to the portal. "
                "Review the list, then type YES to continue."
            ),
            wraplength=680,
        ).pack(fill="x", padx=12, pady=10)
        listing = scrolledtext.ScrolledText(dialog, height=12, wrap="word")
        self._style_text_widget(listing)
        listing.configure(relief="flat", borderwidth=0, padx=10, pady=8)
        for entry in entries:
            listing.insert(
                END,
                f"CSV row {entry.row_number}: "
                f"{entry.entry_date.strftime('%d/%m/%Y')}, "
                f"{entry.hours}h {entry.minutes}m, {entry.evidence_type}, "
                f"{entry.evidence_name or '(blank)'}\n{entry.description}\n\n",
            )
        listing.configure(state="disabled")
        listing.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        confirmation_value = StringVar()
        confirmation = ttk.Entry(dialog, textvariable=confirmation_value)
        confirmation.pack(fill="x", padx=12, pady=4)
        confirmation.focus_set()

        buttons = ttk.Frame(dialog)
        buttons.pack(fill="x", padx=12, pady=(4, 12))
        confirm_button = ttk.Button(buttons, text="Submit", state="disabled")
        confirm_button.pack(side="right", padx=(8, 0))

        def finish(confirmed: bool) -> None:
            result["confirmed"] = confirmed
            dialog.grab_release()
            dialog.destroy()
            completed.set()

        def update_button() -> None:
            confirm_button.configure(
                state=(
                    "normal"
                    if confirmation_value.get().strip() == "YES"
                    else "disabled"
                )
            )

        confirmation_value.trace_add("write", lambda *_: update_button())
        confirm_button.configure(command=lambda: finish(True))
        ttk.Button(
            buttons, text="Cancel", command=lambda: finish(False)
        ).pack(side="right")
        dialog.protocol("WM_DELETE_WINDOW", lambda: finish(False))

    def _review_filled(self, row_number: int) -> None:
        completed = threading.Event()
        browser_name = otj_log.BROWSER_NAMES[self.active_browser]

        def show_review() -> None:
            messagebox.showinfo(
                "Review dry run",
                f"CSV row {row_number} has been filled in {browser_name}. "
                "Review it there; "
                "nothing has been saved. Select OK to disconnect.",
                parent=self.root,
            )
            completed.set()

        self.events.put(show_review)
        completed.wait()

    def _show_run_error(self, error: Exception) -> None:
        messagebox.showerror("OTJ run failed", str(error), parent=self.root)

    def _finish_run(self, code: int) -> None:
        self.running = False
        self._set_running_state(False)
        if code == 0:
            self._append_activity("Run completed.")
            self.refresh_entries()
            self.refresh_history()
        else:
            self._append_activity("Run failed.")
            self.refresh_history()

    def _set_running_state(self, running: bool) -> None:
        state = "disabled" if running else "normal"
        self.refresh_button.configure(state=state)
        self.dry_run_button.configure(state=state)
        self.submit_button.configure(state=state)
        self.browser_combo.configure(state="disabled" if running else "readonly")
        self.browser_executable_entry.configure(state=state)
        self.browser_browse_button.configure(state=state)
        self.start_browser_button.configure(state=state)

    def _close(self) -> None:
        if self.running:
            messagebox.showinfo(
                "Run in progress",
                "Wait for the current browser operation to finish before closing.",
                parent=self.root,
            )
            return
        self.root.destroy()


def main() -> None:
    root = Tk()
    try:
        otj_log.prepare_app_data()
    except OSError as exc:
        messagebox.showerror("Could not prepare app data", str(exc), parent=root)
        root.destroy()
        return
    OtjLoggerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
