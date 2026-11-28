"""Desktop interface for preparing and submitting OTJ evidence entries."""

from __future__ import annotations

import argparse
import queue
import subprocess
import threading
import traceback
import urllib.request
from pathlib import Path
from tkinter import (
    END,
    StringVar,
    Tk,
    Toplevel,
    filedialog,
    messagebox,
    scrolledtext,
    ttk,
)
from typing import Callable

import otj_log


BRAVE_DEFAULT = Path(
    r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
)
START_URL = "https://learn.filearn.co.uk/"


class OtjLoggerApp:
    def __init__(self, root: Tk) -> None:
        self.root = root
        self.root.title("Auto OTJ Logger")
        self.root.geometry("1100x760")
        self.root.minsize(850, 600)
        self.events: queue.Queue[Callable[[], None]] = queue.Queue()
        self.running = False
        self.csv_path = StringVar(value=str(otj_log.CSV_PATH))
        self.brave_path = StringVar(value=str(BRAVE_DEFAULT))
        self.limit = StringVar()

        self._build_ui()
        self.refresh_entries()
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self.root.after(100, self._drain_events)

    def _build_ui(self) -> None:
        container = ttk.Frame(self.root, padding=14)
        container.pack(fill="both", expand=True)
        container.columnconfigure(1, weight=1)
        container.rowconfigure(5, weight=1)
        container.rowconfigure(8, weight=1)

        ttk.Label(
            container, text="Auto OTJ Logger", font=("Segoe UI", 18, "bold")
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))

        ttk.Label(container, text="Entries CSV").grid(
            row=1, column=0, sticky="w", padx=(0, 8), pady=4
        )
        ttk.Entry(container, textvariable=self.csv_path).grid(
            row=1, column=1, sticky="ew", pady=4
        )
        ttk.Button(container, text="Browse...", command=self._browse_csv).grid(
            row=1, column=2, padx=(8, 0), pady=4
        )

        ttk.Label(container, text="Brave executable").grid(
            row=2, column=0, sticky="w", padx=(0, 8), pady=4
        )
        ttk.Entry(container, textvariable=self.brave_path).grid(
            row=2, column=1, sticky="ew", pady=4
        )
        ttk.Button(container, text="Browse...", command=self._browse_brave).grid(
            row=2, column=2, padx=(8, 0), pady=4
        )

        setup = ttk.Frame(container)
        setup.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(6, 8))
        ttk.Button(
            setup, text="Start dedicated Brave window", command=self.start_brave
        ).pack(side="left")
        ttk.Label(
            setup,
            text="Log in, complete any CAPTCHA, and open the New Learning Log form.",
            wraplength=760,
        ).pack(side="left", padx=12)

        actions = ttk.Frame(container)
        actions.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        ttk.Label(actions, text="Max pending rows (blank = all):").pack(side="left")
        ttk.Entry(actions, textvariable=self.limit, width=8).pack(
            side="left", padx=(6, 12)
        )
        self.refresh_button = ttk.Button(
            actions, text="Refresh CSV", command=self.refresh_entries
        )
        self.refresh_button.pack(side="left")
        self.dry_run_button = ttk.Button(
            actions, text="Dry run: fill one row", command=self.start_dry_run
        )
        self.dry_run_button.pack(side="right", padx=(8, 0))
        self.submit_button = ttk.Button(
            actions, text="Submit pending rows...", command=self.start_submit
        )
        self.submit_button.pack(side="right")

        columns = ("date", "hours", "type", "name", "status", "description")
        self.entries = ttk.Treeview(
            container, columns=columns, show="headings", selectmode="browse"
        )
        headings = {
            "date": ("Date", 95),
            "hours": ("Hours", 65),
            "type": ("Evidence type", 190),
            "name": ("Evidence name", 180),
            "status": ("Status", 125),
            "description": ("Description", 380),
        }
        for column, (heading, width) in headings.items():
            self.entries.heading(column, text=heading)
            self.entries.column(column, width=width, minwidth=55, stretch=True)
        self.entries.grid(row=5, column=0, columnspan=3, sticky="nsew")
        vertical = ttk.Scrollbar(
            container, orient="vertical", command=self.entries.yview
        )
        vertical.grid(row=5, column=3, sticky="ns")
        horizontal = ttk.Scrollbar(
            container, orient="horizontal", command=self.entries.xview
        )
        horizontal.grid(row=6, column=0, columnspan=3, sticky="ew")
        self.entries.configure(
            yscrollcommand=vertical.set, xscrollcommand=horizontal.set
        )

        self.summary = ttk.Label(container, text="No entries loaded")
        self.summary.grid(row=7, column=0, columnspan=3, sticky="w", pady=(6, 4))

        ttk.Label(container, text="Activity").grid(
            row=8, column=0, columnspan=3, sticky="nw", pady=(4, 2)
        )
        self.activity = scrolledtext.ScrolledText(
            container, height=7, wrap="word", state="disabled"
        )
        self.activity.grid(row=9, column=0, columnspan=3, sticky="nsew")
        container.rowconfigure(9, weight=1)

        ttk.Label(
            container,
            text=(
                "Dry run never saves. Submission requires typing YES. "
                "The automation only connects to the dedicated local Brave window."
            ),
            wraplength=1000,
        ).grid(row=10, column=0, columnspan=3, sticky="w", pady=(8, 0))

    def _browse_csv(self) -> None:
        selected = filedialog.askopenfilename(
            title="Choose OTJ entries CSV",
            filetypes=(("CSV files", "*.csv"), ("All files", "*.*")),
            initialdir=str(Path(self.csv_path.get()).parent),
        )
        if selected:
            self.csv_path.set(selected)
            self.refresh_entries()

    def _browse_brave(self) -> None:
        selected = filedialog.askopenfilename(
            title="Choose Brave executable",
            filetypes=(("Applications", "*.exe"), ("All files", "*.*")),
        )
        if selected:
            self.brave_path.set(selected)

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
            messagebox.showerror("CSV error", str(exc), parent=self.root)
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
                values=(
                    entry.entry_date.isoformat(),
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

    def start_brave(self) -> None:
        executable = Path(self.brave_path.get()).expanduser()
        if not executable.is_file():
            messagebox.showerror(
                "Brave not found",
                "Choose the location of brave.exe before starting the browser.",
                parent=self.root,
            )
            return
        try:
            with urllib.request.urlopen(f"{otj_log.CDP_URL}/json/version", timeout=1):
                if not messagebox.askyesno(
                    "Browser already running",
                    "A browser is already listening on the local debugging port. "
                    "Reuse it only if it is your dedicated OTJ Brave window.",
                    parent=self.root,
                ):
                    return
                self._append_activity("Using the existing local Brave connection.")
                return
        except OSError:
            pass

        profile = Path(__file__).resolve().parent / "browser_profile"
        try:
            subprocess.Popen(
                [
                    str(executable),
                    "--remote-debugging-port=9222",
                    f"--user-data-dir={profile}",
                    "--no-first-run",
                    "--start-maximized",
                    START_URL,
                ],
                cwd=str(Path(__file__).resolve().parent),
            )
        except OSError as exc:
            messagebox.showerror("Could not start Brave", str(exc), parent=self.root)
            return
        self._append_activity(
            "Started a dedicated Brave profile. Log in and open the OTJ evidence form."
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
            limit=limit,
        )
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
        for entry in entries:
            listing.insert(
                END,
                f"CSV row {entry.row_number}: {entry.entry_date.isoformat()}, "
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

        def show_review() -> None:
            messagebox.showinfo(
                "Review dry run",
                f"CSV row {row_number} has been filled in Brave. Review it there; "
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
        else:
            self._append_activity("Run failed.")

    def _set_running_state(self, running: bool) -> None:
        state = "disabled" if running else "normal"
        self.refresh_button.configure(state=state)
        self.dry_run_button.configure(state=state)
        self.submit_button.configure(state=state)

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
    OtjLoggerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
