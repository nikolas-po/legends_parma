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

REM Удаляем старые файлы сборки
if exist "build" rmdir /s /q build
if exist "dist" rmdir /s /q dist

REM Пути (используем %~dp0 — путь к этому .bat файлу)
set PROJECT_DIR=%~dp0
set ICON_FILE=%PROJECT_DIR%icons\logo.ico
set ICON_FLAG=

if exist "%ICON_FILE%" (
    set ICON_FLAG=--icon=%ICON_FILE%
    echo Icon: %ICON_FILE%
) else (
    echo WARNING: icons\logo.ico not found. EXE will have default icon.
)

REM Запускаем PyInstaller
python -m PyInstaller --clean --noconfirm --windowed --onefile --name legends_parma %ICON_FLAG% --add-data "%PROJECT_DIR%.env.example;." --add-data "%PROJECT_DIR%icons;icons" --collect-all mysql.connector --distpath "%PROJECT_DIR%dist" --workpath "%PROJECT_DIR%build\pyinstaller" --specpath "%PROJECT_DIR%build\pyinstaller" main.py
if errorlevel 1 exit /b 1

if not exist "%PROJECT_DIR%dist\legends_parma.exe" (
    echo PyInstaller did not create dist\legends_parma.exe.
    exit /b 1
)

REM Копируем в release
if not exist "%PROJECT_DIR%release" mkdir "%PROJECT_DIR%release"
copy /y "%PROJECT_DIR%dist\legends_parma.exe" "%PROJECT_DIR%release\legends_parma.exe" >nul

echo Build complete: release\legends_parma.exe
endlocal
