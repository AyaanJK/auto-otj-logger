# Auto OTJ Logger

## Start the desktop app

Run `run.bat`. On first launch it creates a local virtual environment and
installs Playwright and the Sun Valley ttk theme, then opens the GUI. The
interface follows the Windows 11 visual style and remembers the light/dark
theme choice locally in `gui_theme.txt` between launches. This preference file
is ignored by Git.

1. Check the entries CSV, or choose another CSV with **Browse...**. The CSV
   must contain `date`, `hours`, `evidence_type`, `sub_type`, and `description`;
   `evidence_name` is optional. CSV dates can use `DD/MM/YYYY` or `YYYY-MM-DD`.
2. Select **Start dedicated Brave window**, sign in, complete any CAPTCHA
   yourself, and open the OTJ evidence form.
3. Use **Dry run: fill one row** to fill the first pending row without saving.
   Review it in Brave.
4. Use **Submit pending rows...** to submit entries. Review the list and type
   `YES` in the confirmation dialog to continue. You can limit the number of
   pending rows first.
5. Open **Submission history** to filter completed submissions by submission
   date or batch, sort by a column, and double-click a row to inspect its details.
   Date filters and dates displayed in the GUI use UK `DD/MM/YYYY` format. Older
   entries use their evidence date because their submission date was not logged.

The app uses a separate `browser_profile` and connects only to the local Brave
debugging port. It does not handle login or CAPTCHA. Rows recorded as
attempting/uncertain are skipped until verified manually; confirmed submissions
are tracked in `submitted.log`. New confirmed submissions also include their
timestamp, batch ID, and entry details in the local `submission_history.csv`.
Older `submitted.log` rows appear as legacy entries because their submission
times and batches were not recorded. Errors are written to `otj_error.log`.

The original command-line interface remains available by running
`python otj_log.py --attach` from the project environment after starting a
dedicated Brave window with remote debugging enabled and opening the OTJ form.