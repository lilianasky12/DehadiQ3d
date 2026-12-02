@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    py -3 -m venv .venv
    if errorlevel 1 goto error
)

call ".venv\Scripts\activate.bat"
echo Installing project requirements...
python -m pip install --upgrade pip
if errorlevel 1 goto error
python -m pip install -r requirements.txt
if errorlevel 1 goto error

echo.
echo Starting DehadiQ. Open http://127.0.0.1:5000 in your browser.
python app.py
goto end

:error
echo.
echo Setup failed. Confirm Python 3 is installed and try again.
pause
:end
endlocal
