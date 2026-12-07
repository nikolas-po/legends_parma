@echo off
setlocal

where python >nul 2>nul
if errorlevel 1 (
    echo Python 3.11, 3.12, or 3.13 is not available in PATH.
    exit /b 1
)

python -c "import sys; raise SystemExit(0 if (3, 11) <= sys.version_info[:2] <= (3, 13) else 1)"
if errorlevel 1 (
    echo Activate a Python 3.11, 3.12, or 3.13 environment before running this script.
    exit /b 1
)

python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
python -m pip install pyinstaller
if errorlevel 1 exit /b 1

python -m PyInstaller --clean --noconfirm --windowed --onefile --name legends_parma --add-data "%CD%\.env.example;." --collect-all mysql.connector --distpath dist --workpath "build\pyinstaller" --specpath "build\pyinstaller" main.py
if errorlevel 1 exit /b 1

if not exist "dist\legends_parma.exe" (
    echo PyInstaller did not create dist\legends_parma.exe.
    exit /b 1
)

echo Build complete: dist\legends_parma.exe
endlocal
