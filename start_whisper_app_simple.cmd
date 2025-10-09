@echo off
cd /d "%~dp0"
if not exist ".venv312\Scripts\python.exe" py -3.12 -m venv .venv312
call ".venv312\Scripts\activate.bat"
python -m pip install -U pip
pip install -q streamlit openai-whisper ffmpeg-python torch --index-url https://download.pytorch.org/whl/cpu
python -m streamlit run app.py --server.port 8501
