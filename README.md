# Auto OTJ Logger

Auto OTJ Logger is a Windows desktop app for preparing and submitting off-the-job
(OTJ) learning evidence to the First Intuition learning portal. It reads entries
from CSV or XLSX files and fills the portal form in a dedicated
Microsoft Edge or Brave window.

The app does not log in for you or save your account password.
You sign in and open the correct portal form yourself. A dry run fills one entry
without saving it and submissions require you to review the pending entries and
type `YES` to confirm.

## Features

- Qt Quick interface using Qt's FluentWinUI3 style, with light/dark themes and
  a native Mica backdrop on supported Windows 11 builds.
- CSV/XLSX validation and a preview of entries and their submission status.
- Dedicated Microsoft Edge and Brave browser profiles, with Edge selected by
  default when it is installed.
- A one-entry dry run, plus explicit confirmation before submitting pending
  entries.
- Local duplicate/submission tracking and a searchable submission history tab.
- History filters for submission date and batch and entry
  details.

## Requirements

- Windows 10 or 11.
- Microsoft Edge or Brave installed. The app can locate common install paths;
  use **Browse...** to choose another executable if needed.

## Download and run on Windows

1. Open the repository's
   [**Releases** page](https://github.com/AyaanJK/auto-otj-logger/releases) and
   download `AutoOTJLogger-windows.zip` from the latest release.
2. Extract the ZIP to a folder and run `AutoOTJLogger.exe` from that folder.
   Keep the `_internal` folder beside the executable. Python is not required.
   The app creates its local files under `%LOCALAPPDATA%\Auto OTJ Logger` and
   copies in the example workbook on first launch.
3. Add entries to the `Entries` worksheet in that workbook, or choose another
   CSV/XLSX file with **Browse...**. The example workbook is a blank template.
4. Check the selected entries file and browser. Choose **Start dedicated browser
   window**, sign in to the portal, complete any CAPTCHA yourself, and navigate
   to the **New Learning Log** evidence form.
5. Choose **Dry run: fill one row** first. Review the filled form in the browser;
   this does not save the entry.
6. When ready, choose **Submit pending rows...**. Review the confirmation list
   and type `YES` to submit. Set **Max pending rows** first if you want to limit
   the batch.
7. Open **Submission history** to filter, sort, and inspect completed entries.

The executable is not code-signed, so Windows SmartScreen may show a warning
the first time it is run. Download executables only from releases published by
this repository. Release archives include Qt/Tk license notices and the LGPL
license text. Open **About and licenses** in the sidebar for the app's in-app
notice. The Qt runtime libraries remain separate in `_internal`.

## Uninstall

Close Auto OTJ Logger and its dedicated Edge or Brave window, then run
`AutoOTJLoggerUninstall.exe` from the extracted app folder. Choose to remove all
local data or keep submission history and duplicate protection. The keep option
preserves `submission_history.csv` and `submitted.log` under
`%LOCALAPPDATA%\Auto OTJ Logger`; the history file includes full submission
descriptions. Entry files, browser profiles, settings, and diagnostic files are
removed in either mode.

The uninstaller also removes files from the extracted app folder that are listed
in its package manifest. Any extra files you added to that folder are left
untouched, and the folder remains if it is not empty. This uninstaller is for the
packaged Windows release; source checkouts keep their data beside the source
files.

## Run from source

For development, install Python 3 and run `run.bat`. It creates `.venv`,
installs the dependencies from `requirements.txt`, then starts the GUI.

## Publishing a Windows release

Push a version tag such as `v1.0.0` to run the Windows build and tests; the
workflow attaches `AutoOTJLogger-windows.zip` to the GitHub release
automatically.
Manually running the workflow creates an Actions artifact without publishing a
release.

The app launches a separate browser profile for each browser:

| Browser | Profile folder | Local debugging port |
| --- | --- | ---: |
| Microsoft Edge | `edge_browser_profile` | 9223 |
| Brave | `browser_profile` | 9222 |

Use the same browser selection for starting the window and for filling or
submitting entries. If a browser is already listening on its debugging port,
the app checks its browser identity and asks before reusing the connection.

## CSV format

CSV and XLSX input files must contain these columns:

| Column | Required | Description |
| --- | --- | --- |
| `date` | Yes | Evidence date in `DD/MM/YYYY` or `YYYY-MM-DD` format. |
| `hours` | Yes | Duration in decimal hours, convertible to whole minutes; maximum `15:59`. |
| `evidence_type` | Yes | Must exactly match one of the portal options below. |
| `sub_type` | Yes | Must exactly match one of the portal options below. |
| `evidence_name` | No | Optional name or title for the evidence. |
| `description` | Yes | Description of the learning activity; cannot be blank. |

Example:

```csv
date,hours,evidence_type,sub_type,evidence_name,description
28/11/2026,1.5,Online learning,N/A,Accessibility course,Completed a module and recorded key learning points.
```

For XLSX files, use a worksheet named `Entries` or another worksheet containing
the required header row. The header can be in the first 20 rows; completely
blank rows are ignored. Excel dates, numeric hours, and text values are
accepted.

Accepted `evidence_type` values:

- Attending courses and associated learning
- Online learning
- Practical training
- Writing assignments
- Shadowing
- Mentoring
- Industry visits
- Competitions
- Learning support

Accepted `sub_type` values:

- I have not completed this task before
- I took more ownership of the task than I have before
- I was leading/supervising this task for the first time
- N/A

## Submission tracking and local files

`submitted.log` is used to avoid processing entries already recorded as
attempting, uncertain, or confirmed. Entries are matched using their evidence
date, duration, and description hash. If a run fails after a save may have
occurred, the app marks the entry uncertain and skips it on later runs; verify
the entry in the portal before changing the local log.

Confirmed submissions are also written to `submission_history.csv`, including
the submission timestamp, batch ID, and entry details. This enables the history
filters and detail view. Older records from before history tracking are shown
as legacy; their submission time and batch cannot be recovered, so their
evidence date is used as the date-filter fallback.

When using the downloaded executable, these files are stored under
`%LOCALAPPDATA%\Auto OTJ Logger`. When running from source, they remain beside
the source files. These files are local and ignored by Git:

- `otj_entries.csv` — your input data.
- `submitted.log` and `submission_history.csv` — local submission records.
- `browser_profile/` and `edge_browser_profile/` — separate browser sessions.
- `gui_theme.txt` — saved light/dark theme preference.
- `otj_error.log` and `otj_failure.png` — diagnostic details created after a
  failure. The submission history contains full descriptions, so keep it
  private and do not share it unless you intend to.

## Command-line usage

The GUI is the recommended way to start the dedicated browser. From the source
project environment, you can also run the original command-line interface:

```powershell
.\.venv\Scripts\python.exe otj_log.py --attach --browser edge
```

The CLI defaults to Edge. Use `--browser brave` to attach to Brave instead.
Add `--submit` to show the pending entries and require the interactive `YES`
confirmation before saving; without it, the CLI runs a dry run and fills only
the first pending entry. `--limit N` limits the number of pending entries
processed.

## Troubleshooting

- **Browser not found:** choose the browser's executable with **Browse...**.
- **Could not connect:** start the dedicated browser from the GUI, finish
  signing in, open the correct OTJ form, and make sure the same browser is
  selected in the app.
- **The form editor does not load:** allow JavaScript for
  `learn.filearn.co.uk` in that browser. If needed, allow cookies/site data for
  this site only; do not disable browser protections globally.
- **An entry is uncertain:** check the portal manually before retrying or
  editing `submitted.log`; uncertainty means the app could not confirm whether
  the portal saved it.

Errors are also written to `otj_error.log`; a screenshot may be saved as
`otj_failure.png` when a browser operation fails.
