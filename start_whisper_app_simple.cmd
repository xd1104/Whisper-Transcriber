@echo off
chcp 65001 >nul
setlocal

REM 總是切到腳本所在資料夾
cd /d "%~dp0"

REM 明確指定 venv 的 python
set "PY=.venv\Scripts\python.exe"

if not exist "%PY%" (
  echo [ERROR] 找不到虛擬環境：.venv\Scripts\python.exe
  echo [INFO] 請在本資料夾 PowerShell 依序執行：
  echo     python -m venv .venv
  echo     .\.venv\Scripts\Activate.ps1
  echo     pip install -r requirements_win_py313.txt
  pause
  exit /b 1
)

REM 若 8501 被占用可改 8502
"%PY%" -m streamlit run app.py --server.port 8501
pause
