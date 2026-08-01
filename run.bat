@echo off
cd /d %~dp0
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
python scripts\generate_data.py
cd backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
