@echo off
REM Create or use .venv (preferred) and run project setup + app
if not exist .venv (
  python -m venv .venv
)
call .venv\Scripts\activate
pip install -r requirements-lite.txt
python train_model.py
python db_init.py
set FLASK_APP=app.py
set FLASK_ENV=development
python app.py
pause
