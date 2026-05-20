# Setup script for Windows PowerShell (creates .venv, installs deps, trains model, initializes DB)
python -m venv .venv
# Activate the venv - you may need to set execution policy to allow scripts: Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
& .\.venv\Scripts\Activate.ps1
pip install -r requirements-lite.txt
python train_model.py
python db_init.py
Write-Host "Setup complete. Activate venv with: .\\.venv\\Scripts\\Activate.ps1 and run: python app.py"
Write-Host "To install full optional ML dependencies (may require C build tools): pip install -r requirements.txt"