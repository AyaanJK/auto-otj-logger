"""Fill First Intuition OTJ evidence forms from a CSV in an attached browser tab."""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import os
import re
import shutil
import sys
import time
import traceback
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, Iterable
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import (
    Browser,
    Locator,
    Page,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)


# Public-safe URL pattern; open the account-specific form manually in a browser.
FORM_URL = "https://learn.filearn.co.uk/totara/evidence/create.php?typeid=11"
CDP_URL = "http://127.0.0.1:9222"
SUPPORTED_BROWSERS = ("brave", "edge")
BROWSER_NAMES = {"brave": "Brave", "edge": "Microsoft Edge"}
BROWSER_CDP_PORTS = {"brave": 9222, "edge": 9223}
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
LOCAL_APP_DATA = Path(
    os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
)
APP_DATA_DIR = (
    LOCAL_APP_DATA / "Auto OTJ Logger"
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
CSV_PATH = APP_DATA_DIR / "otj_entries.csv"
EXAMPLE_XLSX_PATH = APP_DATA_DIR / "otj_entries_example.xlsx"
LOG_PATH = APP_DATA_DIR / "submitted.log"
HISTORY_PATH = APP_DATA_DIR / "submission_history.csv"
FAILURE_SCREENSHOT = APP_DATA_DIR / "otj_failure.png"
ERROR_LOG_PATH = APP_DATA_DIR / "otj_error.log"

EVIDENCE_TYPES = (
    "Attending courses and associated learning",
    "Online learning",
    "Practical training",
    "Writing assignments",
    "Shadowing",
    "Mentoring",
    "Industry visits",
    "Competitions",
    "Learning support",
)
SUB_TYPES = (
    "I have not completed this task before",
    "I took more ownership of the task than I have before",
    "I was leading/supervising this task for the first time",
    "N/A",
)
REQUIRED_COLUMNS = ("date", "hours", "evidence_type", "sub_type", "description")
ALLOWED_COLUMNS = set(REQUIRED_COLUMNS) | {"evidence_name"}
FORM_HEADING = "New Learning Log evidence item"
EDITOR_HELP = (
    "If the browser blocked the editor, allow JavaScript for learn.filearn.co.uk "
    "in that site's settings and reload. If the editor still cannot initialize, "
    "allow cookies/site data for this site only; do not disable Shields globally."
)


def prepare_app_data(
    data_dir: Path = APP_DATA_DIR, resource_dir: Path = RESOURCE_DIR
) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    example_workbook = data_dir / "otj_entries_example.xlsx"
    if not example_workbook.exists():
        shutil.copy2(resource_dir / "otj_entries_example.xlsx", example_workbook)


def browser_cdp_url(browser: str) -> str:
    try:
        port = BROWSER_CDP_PORTS[browser]
    except KeyError as exc:
        raise ValueError(
            f"unsupported browser {browser!r}; choose from "
            f"{', '.join(SUPPORTED_BROWSERS)}"
        ) from exc
    return f"http://127.0.0.1:{port}"


@dataclass(frozen=True)
class Entry:
    row_number: int
    entry_date: date
    duration_minutes: int
    evidence_type: str
    sub_type: str
    evidence_name: str
    description: str
    description_hash: str

    @property
    def key(self) -> tuple[str, int, str]:
        return (
            self.entry_date.isoformat(),
            self.duration_minutes,
            self.description_hash,
        )

    @property
    def hours(self) -> int:
        return self.duration_minutes // 60

    @property
    def minutes(self) -> int:
        return self.duration_minutes % 60


@dataclass(frozen=True)
class SubmissionRecord:
    status: str
    submitted_at: datetime | None
    batch_id: str
    entry_date: date
    duration_minutes: int
    evidence_type: str
    sub_type: str
    evidence_name: str
    description: str
    description_hash: str

    @property
    def key(self) -> tuple[str, int, str]:
        return (
            self.entry_date.isoformat(),
            self.duration_minutes,
            self.description_hash,
        )


class VisibleTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def plain_text(value: str) -> str:
    parser = VisibleTextParser()
    parser.feed(html.unescape(value))
    return " ".join(" ".join(parser.parts).split())


def normalized(value: str) -> str:
    return " ".join(value.split())


def parse_date(value: str, row_number: int) -> date:
    text = value.strip()
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return date.fromisoformat(text)
        if re.fullmatch(r"\d{2}/\d{2}/\d{4}", text):
            return datetime.strptime(text, "%d/%m/%Y").date()
    except ValueError as exc:
        raise ValueError(f"row {row_number}: invalid date {text!r}") from exc
    raise ValueError(
        f"row {row_number}: date must be YYYY-MM-DD or DD/MM/YYYY, got {text!r}"
    )


def parse_duration(value: str, row_number: int) -> int:
    try:
        hours = Decimal(value.strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(
            f"row {row_number}: hours must be a non-negative number, got {value!r}"
        ) from exc
    if not hours.is_finite() or hours < 0:
        raise ValueError(
            f"row {row_number}: hours must be a finite non-negative number"
        )

    minutes = hours * 60
    if minutes != minutes.to_integral_value():
        raise ValueError(
            f"row {row_number}: {value!r} hours does not convert to a whole minute"
        )
    total_minutes = int(minutes)
    if total_minutes > 15 * 60 + 59:
        raise ValueError(
            f"row {row_number}: duration exceeds the available 15 hours 59 minutes"
        )
    return total_minutes


def _read_entries_from_rows(
    path: Path,
    headers: list[str],
    rows: Iterable[tuple[int, dict[str | None, object]]],
) -> list[Entry]:
    if len(headers) != len(set(headers)):
        raise ValueError(f"{path.suffix.lower()} has duplicate column names")
    missing = set(REQUIRED_COLUMNS) - set(headers)
    extra = set(headers) - ALLOWED_COLUMNS
    if missing:
        raise ValueError(
            f"{path.suffix.lower()} is missing columns: {', '.join(sorted(missing))}"
        )
    if extra:
        raise ValueError(
            f"{path.suffix.lower()} has unexpected columns: {', '.join(sorted(extra))}"
        )

    entries: list[Entry] = []
    errors: list[str] = []
    for row_number, raw in rows:
        if None in raw:
            errors.append(f"row {row_number}: too many fields")
            continue
        row: dict[str, str] = {}
        for key, value in raw.items():
            if key is None:
                continue
            if isinstance(value, (date, datetime)):
                if isinstance(value, datetime):
                    value = value.date()
                row[key] = value.isoformat()
            elif value is None:
                row[key] = ""
            else:
                row[key] = str(value).strip()

        try:
            entry_date = parse_date(row["date"], row_number)
            duration_minutes = parse_duration(row["hours"], row_number)
            evidence_type = row["evidence_type"]
            sub_type = row["sub_type"]
            description = row["description"]
            if evidence_type not in EVIDENCE_TYPES:
                raise ValueError(
                    f"row {row_number}: evidence_type must exactly match one "
                    "of the listed options"
                )
            if sub_type not in SUB_TYPES:
                raise ValueError(
                    f"row {row_number}: sub_type must exactly match one "
                    "of the listed options"
                )
            if not description:
                raise ValueError(f"row {row_number}: description is required")
            digest = hashlib.sha256(description.encode("utf-8")).hexdigest()
            entries.append(
                Entry(
                    row_number=row_number,
                    entry_date=entry_date,
                    duration_minutes=duration_minutes,
                    evidence_type=evidence_type,
                    sub_type=sub_type,
                    evidence_name=row.get("evidence_name", ""),
                    description=description,
                    description_hash=digest,
                )
            )
        except ValueError as exc:
            errors.append(str(exc))

    if errors:
        raise ValueError("Entry validation failed:\n  " + "\n  ".join(errors))
    return entries


def _read_csv_entries(path: Path) -> list[Entry]:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            headers = reader.fieldnames or []
            rows = (
                (row_number, raw)
                for row_number, raw in enumerate(reader, start=2)
            )
            return _read_entries_from_rows(path, headers, rows)
    except OSError as exc:
        raise ValueError(f"could not read CSV {path}: {exc}") from exc


def _read_xlsx_entries(path: Path) -> list[Entry]:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise ValueError(
            "XLSX support requires the openpyxl package"
        ) from exc

    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            header_row: tuple[object, ...] | None = None
            header_row_number = 0
            worksheet = None
            for candidate in workbook.worksheets:
                for row_number, values in enumerate(
                    candidate.iter_rows(
                        min_row=1,
                        max_row=min(candidate.max_row, 20),
                        values_only=True,
                    ),
                    start=1,
                ):
                    normalized_headers = [
                        str(value).strip() for value in values if value is not None
                    ]
                    if set(REQUIRED_COLUMNS).issubset(set(normalized_headers)):
                        header_row = values
                        header_row_number = row_number
                        worksheet = candidate
                        break
                if worksheet is not None:
                    break

            if worksheet is None or header_row is None:
                raise ValueError(
                    "XLSX is missing an Entries table with the required columns"
                )

            headers = [
                str(value).strip() for value in header_row
                if value is not None
            ]
            def rows() -> Iterable[tuple[int, dict[str | None, object]]]:
                for row_number, values in enumerate(
                    worksheet.iter_rows(
                        min_row=header_row_number + 1,
                        values_only=True,
                    ),
                    start=header_row_number + 1,
                ):
                    if not any(value is not None for value in values):
                        continue
                    raw = dict(zip(headers, values))
                    if len(values) > len(headers):
                        raw[None] = values[len(headers):]
                    yield row_number, raw

            return _read_entries_from_rows(path, headers, rows())
        finally:
            workbook.close()
    except OSError as exc:
        raise ValueError(f"could not read XLSX {path}: {exc}") from exc
    except Exception as exc:
        if isinstance(exc, ValueError):
            raise
        raise ValueError(f"could not read XLSX {path}: {exc}") from exc


def read_entries(path: Path) -> list[Entry]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return _read_csv_entries(path)
    if suffix in {".xlsx", ".xlsm"}:
        return _read_xlsx_entries(path)
    raise ValueError(f"unsupported entry file type: {path.suffix or '(none)'}")


def read_log(path: Path) -> dict[tuple[str, int, str], str]:
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8", newline="") as log_file:
            reader = csv.DictReader(log_file, delimiter="\t")
            expected = {"status", "date", "duration_minutes", "description_sha256"}
            fieldnames = reader.fieldnames or []
            if len(fieldnames) != len(expected) or set(fieldnames) != expected:
                raise ValueError("unexpected submitted.log format")
            records: dict[tuple[str, int, str], str] = {}
            for record in reader:
                key = (
                    record["date"],
                    int(record["duration_minutes"]),
                    record["description_sha256"],
                )
                records[key] = record["status"]
            return records
    except (OSError, KeyError, ValueError) as exc:
        raise ValueError(f"could not read {path}: {exc}") from exc


def append_log(path: Path, entry: Entry, status: str) -> None:
    needs_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", encoding="utf-8", newline="") as log_file:
        writer = csv.writer(log_file, delimiter="\t", lineterminator="\n")
        if needs_header:
            writer.writerow(
                ("status", "date", "duration_minutes", "description_sha256")
            )
        writer.writerow((status, *entry.key))
        log_file.flush()
        os.fsync(log_file.fileno())


def read_submission_history(path: Path) -> list[SubmissionRecord]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as history_file:
            reader = csv.DictReader(history_file)
            expected = {
                "submitted_at",
                "batch_id",
                "status",
                "date",
                "duration_minutes",
                "evidence_type",
                "sub_type",
                "evidence_name",
                "description",
                "description_sha256",
            }
            fieldnames = reader.fieldnames or []
            if len(fieldnames) != len(expected) or set(fieldnames) != expected:
                raise ValueError("unexpected submission history format")

            records: list[SubmissionRecord] = []
            for row_number, record in enumerate(reader, start=2):
                if None in record or any(value is None for value in record.values()):
                    raise ValueError(
                        f"row {row_number}: incomplete submission history record"
                    )
                if record["status"] != "confirmed":
                    raise ValueError(
                        f"row {row_number}: unexpected submission history status"
                    )
                if not record["batch_id"]:
                    raise ValueError(
                        f"row {row_number}: submission batch ID is missing"
                    )
                submitted_at = datetime.fromisoformat(record["submitted_at"])
                if submitted_at.tzinfo is None:
                    raise ValueError(
                        f"row {row_number}: submission time has no timezone"
                    )
                duration_minutes = int(record["duration_minutes"])
                if duration_minutes < 0:
                    raise ValueError(
                        f"row {row_number}: duration must not be negative"
                    )
                records.append(
                    SubmissionRecord(
                        status=record["status"],
                        submitted_at=submitted_at,
                        batch_id=record["batch_id"],
                        entry_date=date.fromisoformat(record["date"]),
                        duration_minutes=duration_minutes,
                        evidence_type=record["evidence_type"],
                        sub_type=record["sub_type"],
                        evidence_name=record["evidence_name"],
                        description=record["description"],
                        description_hash=record["description_sha256"],
                    )
                )
            return records
    except (OSError, KeyError, ValueError) as exc:
        raise ValueError(f"could not read {path}: {exc}") from exc


def append_submission_history(
    path: Path,
    entry: Entry,
    batch_id: str,
    submitted_at: datetime | None = None,
) -> None:
    if not batch_id:
        raise ValueError("submission batch ID is required")
    if submitted_at is None:
        submitted_at = datetime.now().astimezone()
    if submitted_at.tzinfo is None:
        raise ValueError("submission time must include a timezone")

    needs_header = not path.exists() or path.stat().st_size == 0
    if not needs_header:
        read_submission_history(path)
    with path.open("a", encoding="utf-8", newline="") as history_file:
        writer = csv.writer(history_file, lineterminator="\n")
        if needs_header:
            writer.writerow(
                (
                    "submitted_at",
                    "batch_id",
                    "status",
                    "date",
                    "duration_minutes",
                    "evidence_type",
                    "sub_type",
                    "evidence_name",
                    "description",
                    "description_sha256",
                )
            )
        writer.writerow(
            (
                submitted_at.isoformat(timespec="seconds"),
                batch_id,
                "confirmed",
                entry.entry_date.isoformat(),
                entry.duration_minutes,
                entry.evidence_type,
                entry.sub_type,
                entry.evidence_name,
                entry.description,
                entry.description_hash,
            )
        )
        history_file.flush()
        os.fsync(history_file.fileno())


def labeled_control(page: Page, text: str, exact: bool = False) -> Locator:
    matches = page.get_by_label(text, exact=exact)
    if matches.count() != 1:
        raise RuntimeError(
            f"expected one control associated with visible label {text!r}, "
            f"found {matches.count()}"
        )
    return matches.first


def date_selects(page: Page) -> list[Locator]:
    return [
        labeled_control(page, "Day", exact=True),
        labeled_control(page, "Month", exact=True),
        labeled_control(page, "Year", exact=True),
    ]


def description_controls(
    page: Page, wait_for_editor: bool = False
) -> tuple[Locator, Locator]:
    labels = page.locator("label").filter(
        has_text=re.compile(r"^\s*Description\s*(?:Required field)?\s*$")
    )
    if labels.count() != 1 or not labels.first.is_visible():
        raise RuntimeError(
            "expected one visible Description label to identify the rich-text editor"
        )
    label = labels.first
    textarea = page.locator("textarea")
    if textarea.count() != 1:
        raise RuntimeError(
            "could not identify exactly one Description backing textarea; "
            "the editor may not be the expected Moodle-style editor. "
            f"{EDITOR_HELP}"
        )
    label_target = label.get_attribute("for")
    if not label_target or textarea.first.get_attribute("id") != label_target:
        raise RuntimeError(
            "the visible Description label is not associated with the detected "
            "backing textarea; refusing to guess the editor relationship"
        )
    textarea = textarea.first
    item = textarea.locator(
        "xpath=ancestor::*[contains(concat(' ', normalize-space(@class), ' '), "
        "' fitem ')][1]"
    )
    if item.count() != 1:
        raise RuntimeError(
            "could not locate the live Description form item; refusing to guess "
            "the editor/backing-field relationship"
        )
    editors = item.locator('[contenteditable="true"]:visible')
    if wait_for_editor:
        try:
            editors.first.wait_for(state="visible", timeout=15_000)
        except PlaywrightTimeoutError as exc:
            raise RuntimeError(
                "The Description editor did not initialize; only its plain "
                f"textarea is present. {EDITOR_HELP}"
            ) from exc
    if editors.count() != 1:
        raise RuntimeError(
            "could not uniquely identify the visible Description editor "
            f"from the live DOM (found {editors.count()} contenteditable editors). "
            f"{EDITOR_HELP}"
        )
    textareas = item.locator("textarea")
    if textareas.count() != 1:
        raise RuntimeError(
            "could not identify exactly one Description backing textarea; "
            "the editor may not be the expected Moodle-style editor. "
            f"{EDITOR_HELP}"
        )
    return editors.first, textarea


def selected_label(select: Locator) -> str:
    return select.locator("option:checked").inner_text().strip()


def get_form_snapshot(page: Page) -> dict[str, object]:
    name = labeled_control(page, "Evidence name", exact=True)
    date_parts = date_selects(page)
    evidence_type = labeled_control(page, "Type of evidence")
    sub_type = labeled_control(page, "Sub-type")
    hours = labeled_control(page, "Hours")
    minutes = labeled_control(page, "Minutes")
    editor, hidden = description_controls(page)
    return {
        "evidence_name": name.input_value(),
        "date": [selected_label(select) for select in date_parts],
        "evidence_type": selected_label(evidence_type),
        "sub_type": selected_label(sub_type),
        "description": normalized(editor.inner_text()),
        "description_backing_text": normalized(plain_text(hidden.input_value())),
        "hours": selected_label(hours),
        "minutes": selected_label(minutes),
    }


def fill_form(page: Page, entry: Entry) -> None:
    name = labeled_control(page, "Evidence name", exact=True)
    name.fill(entry.evidence_name)

    day, month, year = date_selects(page)
    day.select_option(label=str(entry.entry_date.day))
    month.select_option(label=entry.entry_date.strftime("%B"))
    year.select_option(label=str(entry.entry_date.year))

    labeled_control(page, "Type of evidence").select_option(label=entry.evidence_type)
    labeled_control(page, "Sub-type").select_option(label=entry.sub_type)

    editor, hidden = description_controls(page)
    editor.fill(entry.description)
    editor.dispatch_event("input")
    editor.dispatch_event("change")
    editor.evaluate("(element) => element.blur()")

    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if normalized(plain_text(hidden.input_value())) == normalized(entry.description):
            break
        time.sleep(0.1)
    else:
        raise RuntimeError(
            "Description did not sync to its backing textarea; refusing to save. "
            f"{EDITOR_HELP}"
        )

    labeled_control(page, "Hours").select_option(label=str(entry.hours))
    labeled_control(page, "Minutes").select_option(label=str(entry.minutes))

    snapshot = get_form_snapshot(page)
    expected_date = [
        str(entry.entry_date.day),
        entry.entry_date.strftime("%B"),
        str(entry.entry_date.year),
    ]
    expected = {
        "evidence_name": entry.evidence_name,
        "date": expected_date,
        "evidence_type": entry.evidence_type,
        "sub_type": entry.sub_type,
        "description": normalized(entry.description),
        "description_backing_text": normalized(entry.description),
        "hours": str(entry.hours),
        "minutes": str(entry.minutes),
    }
    if snapshot != expected:
        raise RuntimeError(
            "form values did not verify against the CSV row; refusing to save"
        )


def form_is_ready(page: Page) -> bool:
    if page.get_by_role("heading", name=FORM_HEADING, exact=True).count() != 1:
        return False
    description_controls(page, wait_for_editor=True)
    return True


def page_has_missing_record_error(page: Page) -> bool:
    body = page.locator("body").inner_text()
    return re.search(
        r"can\s+not\s+find\s+data\s+record\s+in\s+database|"
        r"cannot\s+find\s+data\s+record\s+in\s+database",
        body,
        re.IGNORECASE,
    ) is not None


def is_form_url(url: str) -> bool:
    parsed = urlparse(url)
    expected = urlparse(FORM_URL)
    query = parse_qs(parsed.query)
    expected_query = parse_qs(expected.query)
    return (
        parsed.scheme == expected.scheme
        and parsed.hostname == expected.hostname
        and parsed.path == expected.path
        and all(
            query.get(key) == expected_query.get(key)
            for key in ("typeid",)
        )
        and len(query.get("user_id", [])) == 1
        and query["user_id"][0].isdigit()
    )


def attached_form_page(browser: Browser) -> Page:
    matching_pages = [
        page
        for context in browser.contexts
        for page in context.pages
        if is_form_url(page.url)
    ]
    if len(matching_pages) > 1:
        visible_pages = [
            page
            for page in matching_pages
            if page.evaluate("() => document.visibilityState") == "visible"
        ]
        if len(visible_pages) == 1:
            matching_pages = visible_pages

    if len(matching_pages) != 1:
        pages = [
            f"{urlparse(page.url).hostname or '(blank)'}{urlparse(page.url).path}"
            for context in browser.contexts
            for page in context.pages
        ]
        raise RuntimeError(
            "Could not uniquely select the active OTJ form tab. Leave exactly "
            "one matching tab active in the dedicated browser window, then run "
            "run.bat again. Open tabs: "
            + (", ".join(pages) if pages else "(none)")
        )

    page = matching_pages[0]
    if page_has_missing_record_error(page):
        raise RuntimeError(
            "The open OTJ form displays 'Can not find data record in database'. "
            "Do not submit; verify the URL or open the form from the dashboard."
        )
    if not form_is_ready(page):
        raise RuntimeError(
            "The expected OTJ form or its rich-text editor is not ready in the "
            f"open tab. Current page: {page.url}"
        )
    return page


def save_and_wait(
    page: Page, button_name: str, entry: Entry, batch_id: str
) -> None:
    button = page.get_by_role("button", name=button_name, exact=True)
    if button.count() != 1 or not button.is_visible():
        raise RuntimeError(f"could not identify the {button_name!r} button")

    def record_confirmed_submission() -> None:
        append_submission_history(HISTORY_PATH, entry, batch_id)
        append_log(LOG_PATH, entry, "confirmed")

    # Persist an attempt before clicking so a crash cannot cause a blind retry.
    append_log(LOG_PATH, entry, "attempting")
    try:
        with page.expect_navigation(wait_until="domcontentloaded", timeout=30_000):
            button.click()
    except Exception as exc:
        append_log(LOG_PATH, entry, "uncertain")
        raise RuntimeError(
            "The save result could not be confirmed. The row is marked uncertain "
            "in submitted.log; verify it manually before removing that log row."
        ) from exc

    if page_has_missing_record_error(page):
        append_log(LOG_PATH, entry, "uncertain")
        raise RuntimeError(
            f"After {button_name!r}, the portal displayed a missing-record error. "
            "The row is marked uncertain in submitted.log; verify it manually."
        )

    if button_name == "Save and duplicate":
        if not form_is_ready(page):
            append_log(LOG_PATH, entry, "uncertain")
            raise RuntimeError(
                "Save and duplicate navigated, but a fresh evidence form was not "
                "identified. The row is marked uncertain in submitted.log."
            )
        record_confirmed_submission()
    else:
        if form_is_ready(page):
            append_log(LOG_PATH, entry, "uncertain")
            raise RuntimeError(
                "Save and return navigated but left the evidence form open. "
                "The row is marked uncertain in submitted.log."
            )
        if "/login/" in page.url:
            append_log(LOG_PATH, entry, "uncertain")
            raise RuntimeError(
                "Save and return redirected to the login page. The row is marked "
                "uncertain in submitted.log; verify it manually."
            )
        record_confirmed_submission()


def print_entries(
    entries: Iterable[Entry], emit: Callable[[str], None] = print
) -> None:
    for number, entry in enumerate(entries, start=1):
        name = entry.evidence_name if entry.evidence_name else "(blank)"
        emit(
            f"{number}. CSV row {entry.row_number}: "
            f"{entry.entry_date.strftime('%d/%m/%Y')}, "
            f"{entry.hours}h {entry.minutes}m, {entry.evidence_type}, "
            f"{entry.sub_type}, name={name!r}, "
            f"description={entry.description!r}"
        )


def run(
    args: argparse.Namespace,
    emit: Callable[[str], None] = print,
    confirm_submit: Callable[[list[Entry]], bool] | None = None,
    review_filled: Callable[[int], None] | None = None,
) -> int:
    browser_choice = getattr(args, "browser", "edge")
    cdp_url = browser_cdp_url(browser_choice)
    browser_name = BROWSER_NAMES[browser_choice]
    entries = read_entries(args.csv)
    log = read_log(LOG_PATH)
    pending: list[Entry] = []
    seen_keys: set[tuple[str, int, str]] = set()
    skipped_uncertain = 0
    for entry in entries:
        if entry.key in log:
            if log[entry.key] != "confirmed":
                skipped_uncertain += 1
            continue
        if entry.key in seen_keys:
            continue
        seen_keys.add(entry.key)
        pending.append(entry)
    if skipped_uncertain:
        emit(
            f"Skipped {skipped_uncertain} row(s) with an attempting/uncertain "
            "submitted.log record. Verify those in the portal before editing the log."
        )
    if args.limit is not None:
        pending = pending[: args.limit]
    if not pending:
        emit("No pending CSV rows to process.")
        return 0

    if args.submit and any(
        re.search(r"\bPLACEHOLDER\b", entry.description, re.IGNORECASE)
        for entry in pending
    ):
        raise ValueError(
            "Refusing to submit: at least one pending description contains "
            "the word PLACEHOLDER."
        )
    if args.submit:
        emit("Entries that would be submitted:")
        print_entries(pending, emit)
        confirmed = (
            confirm_submit(pending)
            if confirm_submit is not None
            else input("Type YES to confirm submission: ").strip() == "YES"
        )
        if not confirmed:
            emit("Submission cancelled.")
            return 0
        batch_id = uuid.uuid4().hex[:12].upper()
        emit(f"Submission batch: {batch_id}")
    else:
        batch_id = ""
        emit("Dry run: only the first pending row will be filled; nothing is saved.")

    emit(
        f"Attaching to the dedicated {browser_name} window. "
        "This script will not open a "
        "browser tab or handle login/CAPTCHA."
    )
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.connect_over_cdp(
                cdp_url, timeout=10_000
            )
        except Exception as exc:
            raise RuntimeError(
                f"Could not connect to {cdp_url}. Start the dedicated "
                f"{browser_name} window, finish login and CAPTCHA manually, "
                "and open the OTJ form."
            ) from exc
        page: Page | None = None
        try:
            page = attached_form_page(browser)
            page.set_default_timeout(10_000)

            if not args.submit:
                entry = pending[0]
                fill_form(page, entry)
                emit(
                    f"Filled CSV row {entry.row_number} for review. "
                    "No save button was clicked."
                )
                if review_filled is not None:
                    review_filled(entry.row_number)
                else:
                    input(
                        f"Review the form in {browser_name}; press Enter to "
                        f"disconnect ({browser_name} will remain open): "
                    )
                return 0

            for index, entry in enumerate(pending):
                if index:
                    previous_snapshot = get_form_snapshot(page)
                    previous_entry = pending[index - 1]
                    prefilled = (
                        previous_snapshot["evidence_name"] == previous_entry.evidence_name
                        and previous_snapshot["date"]
                        == [
                            str(previous_entry.entry_date.day),
                            previous_entry.entry_date.strftime("%B"),
                            str(previous_entry.entry_date.year),
                        ]
                        and previous_snapshot["evidence_type"]
                        == previous_entry.evidence_type
                        and previous_snapshot["sub_type"] == previous_entry.sub_type
                        and previous_snapshot["description"]
                        == normalized(previous_entry.description)
                        and previous_snapshot["hours"] == str(previous_entry.hours)
                        and previous_snapshot["minutes"] == str(previous_entry.minutes)
                    )
                    emit(
                        "Save and duplicate prefilled the prior row's values: "
                        + ("yes" if prefilled else "no/partially")
                    )

                fill_form(page, entry)
                final_row = index == len(pending) - 1
                button_name = "Save and return" if final_row else "Save and duplicate"
                emit(
                    f"Submitting CSV row {entry.row_number} using {button_name!r}."
                )
                save_and_wait(page, button_name, entry, batch_id)
                emit(f"Portal navigation confirmed CSV row {entry.row_number}.")
            return 0
        except Exception:
            if page is not None:
                try:
                    page.screenshot(path=str(FAILURE_SCREENSHOT), full_page=True)
                    emit(f"Failure screenshot saved to {FAILURE_SCREENSHOT}")
                except Exception as screenshot_error:
                    emit(f"Could not capture failure screenshot: {screenshot_error}")
            raise
        finally:
            # Closing a CDP-connected browser disconnects Playwright while
            # leaving the user-launched browser process and its tabs open.
            browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--csv",
        type=Path,
        default=CSV_PATH,
        help=f"CSV input path (default: {CSV_PATH})",
    )
    parser.add_argument(
        "--submit",
        action="store_true",
        help="submit entries after displaying them and receiving YES confirmation",
    )
    parser.add_argument(
        "--attach",
        action="store_true",
        help="attach to the open OTJ tab in the dedicated browser window",
    )
    parser.add_argument(
        "--browser",
        choices=SUPPORTED_BROWSERS,
        default="edge",
        help="browser to attach to (default: edge)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="process at most N pending rows",
    )
    args = parser.parse_args()
    if not args.attach:
        parser.error("start a browser with run.bat; direct browser launch is disabled")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")
    try:
        return run(args)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        try:
            ERROR_LOG_PATH.write_text(
                f"OTJ script failure at {datetime.now().astimezone().isoformat()}\n"
                f"{traceback.format_exc()}",
                encoding="utf-8",
            )
            print(f"Full error details saved to {ERROR_LOG_PATH}", file=sys.stderr)
        except OSError as log_error:
            print(f"Could not write error log: {log_error}", file=sys.stderr)
        if sys.stdin.isatty():
            input("Press Enter to close this window.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
