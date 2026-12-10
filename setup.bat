@echo off
setlocal
cd /d "%~dp0"
echo ============================================================
echo  Diabetes Prediction System - first-time setup (Windows)
echo ============================================================
where python >nul 2>nul || (echo Python is not installed. Get Python 3.10+ from https://www.python.org/downloads/ and tick "Add Python to PATH". & pause & exit /b 1)

if not exist venv (
  echo [1/5] Creating virtual environment...
  python -m venv venv || (pause & exit /b 1)
)
echo [2/5] Installing libraries (needs internet, takes a few minutes)...
venv\Scripts\python -m pip install --upgrade pip >nul
venv\Scripts\pip install -r requirements.txt || (pause & exit /b 1)

echo [3/5] Preparing settings file...
venv\Scripts\python scripts\make_env.py
if not exist .env.checked (
  echo.
  echo  Open the file ".env" in Notepad and set your PostgreSQL password, e.g.
  echo  DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/diabetes_db
  notepad .env
  echo ok> .env.checked
  echo Press any key once you have saved the file...
  pause >nul
)

echo [4/5] Creating the PostgreSQL database and tables...
venv\Scripts\python scripts\init_db.py || (pause & exit /b 1)

echo [5/5] Training the machine-learning model...
venv\Scripts\python ml\train_model.py || (pause & exit /b 1)

echo.
echo Setup complete. Start the system by double-clicking run.bat
pause
