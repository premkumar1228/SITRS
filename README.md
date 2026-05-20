# SITRS - Smart Issue Tracking & Resolution System

A full-stack issue tracking system built with Flask, SQLite, Bootstrap and a small AI/NLP module for predicting issue category and priority, geared toward IT companies and corporate organizations.

## Features
- User registration and login
- Role-based access: admin, support, user
- Submit, edit, delete, track issues
- Attach files to issues
- AI-based category & priority suggestion (TF-IDF + Naive Bayes)
- Email notifications via SMTP
- Admin dashboard with analytics

## Setup (Windows)
1. Clone or open the workspace in VS Code.
2. Create a Python virtual environment and activate it:
   python -m venv venv
   venv\Scripts\activate
3. Install dependencies:
   pip install -r requirements.txt
4. Create or update `.env` with your SMTP credentials and (optionally) Gemini API variables. Example entries:
   SECRET_KEY=change-me
   MAIL_SERVER=smtp.outlook.com
   MAIL_PORT=587
   MAIL_USERNAME=you@outlook.com
   MAIL_PASSWORD=your-password
   MAIL_USE_TLS=True
   MAIL_DEFAULT_SENDER=you@outlook.com
   GEMINI_API_KEY=your_gemini_api_key_here   # optional, used by AI module if provided
   GEMINI_API_URL=https://api.your-gemini-endpoint/v1/predict  # optional, provider-specific
5. Train the AI model and initialize DB:
   python train_model.py
   python db_init.py

   For safer development (avoids dropping the DB), you can create the database and seed an admin user without wiping existing data:
   python seed_admin.py

   If you want proper schema migrations, install `Flask-Migrate` (already in requirements) and use the Flask CLI:
   set FLASK_APP=app.py
   flask db init  # run once
   flask db migrate -m "initial"
   flask db upgrade
6. Run the app:
   python app.py
7. Open http://127.0.0.1:5000 in your browser.

## Admin credentials (sample data)
- admin@example.com / admin123

## Registration flows
- Employees: use `Register as Employee` (instant activation)
- IT Support: use `Register as IT Support` (requires admin approval). Admins can approve pending support at `Admin -> Pending Support`

Remarks & workflow enhancements
- IT Support and Admins (Managers) can add **remarks** to issues as they work on them. Remarks are visible on the issue detail page with author and timestamp.
- Only the Admin (Manager) can delete issues — employees cannot delete issues after posting.

To seed an admin account without wiping existing DB:
- `python seed_admin.py`

## Notes
- The AI model saves to `models/model.pkl` after training.
- Email sending depends on correct SMTP credentials.
- This project is for demo and educational use only; do not use in production without security hardening.

