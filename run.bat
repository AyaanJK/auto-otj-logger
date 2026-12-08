@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=%~dp0.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo Creating the Python virtual environment...
    py -3 -m venv "%~dp0.venv"
    if errorlevel 1 goto setup_failed
)

"%PYTHON%" -c "import PySide6, playwright, openpyxl" >nul 2>&1
if errorlevel 1 (
    echo Installing GUI and browser dependencies...
    "%PYTHON%" -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 goto setup_failed
)

echo Starting Auto OTJ Logger...
if exist "%~dp0.venv\Scripts\pythonw.exe" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0otj_gui.py"
) else (
    start "" "%PYTHON%" "%~dp0otj_gui.py"
)
exit /b 0

:setup_failed
echo.
echo Setup failed. Check that Python 3 is installed and available as "py".
pause
exit /b 1
