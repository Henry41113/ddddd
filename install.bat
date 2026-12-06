@echo off
REM Installation Windows : double-clic sur install.bat puis run.bat
cd /d "%~dp0"
if exist .git if not exist vendor\maigret\pyproject.toml git submodule update --init --depth 1 vendor/maigret
if not exist .venv py -3 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if exist vendor\maigret\pyproject.toml (pip install .\vendor\maigret) else (pip install maigret)
echo.
echo Installe. Lance run.bat
pause
