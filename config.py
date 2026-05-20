import os
try:
    from dotenv import load_dotenv
    # Load .env file if present
    load_dotenv()
except Exception as e:
    # If python-dotenv not installed, warn and continue (helpful message during startup)
    print('Warning: python-dotenv not installed. Environment variables from .env will not be loaded. Install with: pip install python-dotenv')
    load_dotenv = lambda *a, **k: None

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
# Use DATABASE_URL if provided (for hosted Postgres/Supabase). Fall back to local SQLite for development.
SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or ('sqlite:///' + os.path.join(BASE_DIR, 'sitrs.db'))
# If using Heroku-style DATABASE_URL with postgres:// prefix, SQLAlchemy may require postgresql://
if SQLALCHEMY_DATABASE_URI and SQLALCHEMY_DATABASE_URI.startswith('postgres://'):
    SQLALCHEMY_DATABASE_URI = SQLALCHEMY_DATABASE_URI.replace('postgres://', 'postgresql://', 1)
SQLALCHEMY_TRACK_MODIFICATIONS = False
SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key')

# Email settings (set in .env for real usage)
MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
MAIL_USERNAME = os.environ.get('MAIL_USERNAME', 'your-email@example.com')
MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', 'your-email-password')
MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'True') == 'True'
MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', MAIL_USERNAME)

# Gemini / LLM settings (optional)
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', None)
GEMINI_API_URL = os.environ.get('GEMINI_API_URL', '')  # Set this to the provider's prediction endpoint if using Gemini
# If you accidentally stored your Gemini API key in SECRET_KEY (development only), allow a safe fallback.
if not GEMINI_API_KEY:
    # Heuristic: if SECRET_KEY looks long enough to be an API key, use it as fallback for Gemini
    try:
        if SECRET_KEY and isinstance(SECRET_KEY, str) and len(SECRET_KEY) > 20:
            GEMINI_API_KEY = SECRET_KEY
            print('Info: GEMINI_API_KEY not set; using SECRET_KEY as fallback for Gemini API key. Consider setting GEMINI_API_KEY explicitly in .env')
    except Exception:
        pass

# Uploads
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'txt', 'log'}
