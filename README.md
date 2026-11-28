# Auto OTJ Logger

## Start the desktop app

Run `run.bat`. On first launch it creates a local virtual environment and
installs Playwright, then opens the GUI.

1. Check the entries CSV, or choose another CSV with **Browse...**. The CSV
   must contain `date`, `hours`, `evidence_type`, `sub_type`, and `description`;
   `evidence_name` is optional.
2. Select **Start dedicated Brave window**, sign in, complete any CAPTCHA
   yourself, and open the OTJ evidence form.
3. Use **Dry run: fill one row** to fill the first pending row without saving.
   Review it in Brave.
4. Use **Submit pending rows...** to submit entries. Review the list and type
   `YES` in the confirmation dialog to continue. You can limit the number of
   pending rows first.

The app uses a separate `browser_profile` and connects only to the local Brave
debugging port. It does not handle login or CAPTCHA. Rows recorded as
attempting/uncertain are skipped until verified manually; confirmed submissions
are tracked in `submitted.log`. Errors are written to `otj_error.log`.

The original command-line interface remains available by running
`python otj_log.py --attach` from the project environment after starting a
dedicated Brave window with remote debugging enabled and opening the OTJ form.