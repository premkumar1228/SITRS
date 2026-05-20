@echo off
REM Production run script for Smart Issue Tracker

if not exist venv (
    if exist .venv (
        REM Support both venv and .venv
        call .venv\Scripts\activate
    ) else (
        echo "Creating virtual environment..."
        python -m venv venv
        call venv\Scripts\activate
        pip install -r requirements-lite.txt
    )
) else (
    call venv\Scripts\activate
)

echo "Ensuring production dependencies (waitress)..."
pip install waitress

echo "Running application in production mode..."
set FLASK_ENV=production
set FLASK_APP=app.py

python serve.py
pause
