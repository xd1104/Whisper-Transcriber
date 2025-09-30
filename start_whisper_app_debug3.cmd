@echo off
chcp 65001 >nul
setlocal
set LOG=start_log.txt

echo ==== Whisper Launch Log %DATE% %TIME% ==== > "%LOG%"
echo [INFO] Debug launcher: output will also be logged to %LOG%.
echo.

cd /d "%~dp0"

REM 1) Find python
where python >nul 2>&1
if %errorlevel% neq 0 (
  echo [ERROR] Python not found. Install Python 3.11 or 3.13 and check "Add to PATH". >> "%LOG%"
  echo [ERROR] Python not found. Install Python 3.11 or 3.13 and check "Add to PATH".
  pause
  exit /b 1
)

REM 2) Create venv if missing
if not exist ".venv\Scripts\python.exe" (
  echo [INFO] Creating virtual env .venv ...
  python -m venv .venv >> "%LOG%" 2>&1
  if %errorlevel% neq 0 (
    echo [ERROR] Failed to create venv. See %LOG%.
    pause
    exit /b 1
  )
)

REM 3) Activate venv
call ".venv\Scripts\activate"

REM 4) Upgrade pip/setuptools/wheel (fewer build probs)
echo [INFO] Upgrading pip/setuptools/wheel ... 
python -m pip install --upgrade pip setuptools wheel >> "%LOG%" 2>&1

REM 5) Use the py313 requirements (works for Python 3.13)
set REQ=requirements_win_py313.txt

echo [INFO] Installing dependencies (this can take several minutes) ...
pip install -r "%REQ%" >> "%LOG%" 2>&1
if %errorlevel% neq 0 (
  echo [ERROR] Dependency install failed. Open %LOG% and share it.
  pause
  exit /b 1
)

REM 6) Check ffmpeg (optional)
where ffmpeg >nul 2>&1
if %errorlevel% neq 0 (
  echo [WARN] ffmpeg not found. Please install ffmpeg if transcription fails.
)

REM 7) Launch app (same window to reveal errors)
echo [INFO] Starting Streamlit app ...
python -m streamlit run app.py >> "%LOG%" 2>&1

echo.
echo [DONE or EXITED] If browser didn't open, visit http://localhost:8501
echo [TIP] If it failed, open start_log.txt and share it.
echo.
pause
