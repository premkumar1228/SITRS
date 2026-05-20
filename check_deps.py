"""Check for required Python packages and print helpful install instructions."""
import importlib

required = ['flask','sqlalchemy','sklearn','pandas','nltk','requests','dotenv']
missing = []
for pkg in required:
    try:
        importlib.import_module(pkg)
    except Exception:
        missing.append(pkg)

if not missing:
    print('All required packages appear to be installed.')
else:
    print('Missing packages detected:', ', '.join(missing))
    print('Install them by running:')
    print('  pip install -r requirements.txt')
    print('\nOr to create a venv and run the batch setup (Windows):')
    print('  run.bat')
    print('\nOr (PowerShell):')
    print('  .\\setup.ps1')
