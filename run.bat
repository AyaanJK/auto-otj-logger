@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=%~dp0.venv\Scripts\python.exe"
set "BRAVE_EXE=C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
set "CDP_URL=http://127.0.0.1:9222"
set "START_URL=https://learn.filearn.co.uk/"

if not exist "%PYTHON%" (
    echo Creating the Python virtual environment...
    py -3 -m venv "%~dp0.venv"
    if errorlevel 1 goto setup_failed
)

"%PYTHON%" -c "import playwright" >nul 2>&1
if errorlevel 1 (
    echo Installing Playwright...
    "%PYTHON%" -m pip install playwright
    if errorlevel 1 goto setup_failed
)

if not exist "%BRAVE_EXE%" (
    echo Brave was not found at:
    echo %BRAVE_EXE%
    echo Update BRAVE_EXE in run.bat to match your installation.
    set "RESULT=1"
    goto finish
)

echo.
echo Choose a mode:
echo   D - Dry run (fills one row; does not save)
echo   S - Submit entries (lists entries and requires typing YES)
choice /c DS /n /m "Select D or S: "
if errorlevel 2 goto submit_mode
goto dry_run

:dry_run
set "SCRIPT_ARGS=--attach"
goto launch_browser

:submit_mode
set /p "LIMIT=Maximum pending rows (press Enter for all): "
if defined LIMIT (
    set "SCRIPT_ARGS=--attach --submit --limit %LIMIT%"
) else (
    set "SCRIPT_ARGS=--attach --submit"
)

:launch_browser
"%PYTHON%" -c "import urllib.request; urllib.request.urlopen('%CDP_URL%/json/version', timeout=1)" >nul 2>&1
if not errorlevel 1 (
    echo A browser is already listening on the local debugging port.
    choice /c YN /n /m "Reuse it only if it is your dedicated OTJ Brave window [Y/N]? "
    if errorlevel 2 (
        set "RESULT=1"
        goto finish
    )
    goto browser_ready
)

echo.
echo Starting a dedicated Brave profile for OTJ. Your regular Brave profile is not used.
start "OTJ Brave" "%BRAVE_EXE%" --remote-debugging-port=9222 --user-data-dir="%~dp0browser_profile" --no-first-run --start-maximized "%START_URL%"

:browser_ready
echo.
echo In the OTJ Brave window, log in and complete CAPTCHA manually if needed.
echo Open your OTJ evidence dashboard and the "New Learning Log evidence item" form, then return here.
echo The debugging connection is local-only; close this dedicated Brave window when finished.
pause

"%PYTHON%" "%~dp0otj_log.py" %SCRIPT_ARGS%
set "RESULT=%ERRORLEVEL%"
goto finish

:setup_failed
set "RESULT=1"
echo.
echo Setup failed. Check that Python 3 is installed and available as "py".

:finish
echo.
pause
exit /b %RESULT%
