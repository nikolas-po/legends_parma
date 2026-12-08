@echo off
setlocal

set "BACKUP_DIR=%LOCALAPPDATA%\LegendsParma\backups"
if not "%~1"=="" set "BACKUP_DIR=%~1"
set "DB_NAME=legends_parma"
if not "%LP_DB_NAME%"=="" set "DB_NAME=%LP_DB_NAME%"
if not "%~2"=="" set "DB_NAME=%~2"
if not defined LP_DB_NAME (
    set "ENV_FILE=%LOCALAPPDATA%\LegendsParma\.env"
    if not exist "%ENV_FILE%" set "ENV_FILE=%~dp0..\\.env"
    if exist "%ENV_FILE%" for /f "usebackq tokens=1,* delims==" %%A in ("%ENV_FILE%") do (
        if /i "%%A"=="LP_DB_NAME" set "DB_NAME=%%~B"
    )
)
if not defined MYSQLDUMP set "MYSQLDUMP=mysqldump.exe"

where "%MYSQLDUMP%" >nul 2>nul
if errorlevel 1 (
    echo mysqldump.exe was not found. Add the active MySQL bin directory to PATH or set MYSQLDUMP.
    exit /b 1
)

if not exist "%BACKUP_DIR%" mkdir "%BACKUP_DIR%"
if errorlevel 1 (
    echo Could not create backup directory: "%BACKUP_DIR%"
    exit /b 1
)

for /f %%I in ('powershell.exe -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "STAMP=%%I"
if not defined STAMP (
    echo Could not generate a backup timestamp.
    exit /b 1
)

set "BACKUP_FILE=%BACKUP_DIR%\%DB_NAME%_%STAMP%.sql"
"%MYSQLDUMP%" --login-path=lp_backup --single-transaction --routines --triggers --default-character-set=utf8mb4 "%DB_NAME%" --result-file="%BACKUP_FILE%"
if errorlevel 1 (
    echo Backup failed. See the mysqldump output above.
    exit /b 1
)
if not exist "%BACKUP_FILE%" (
    echo mysqldump completed without creating the backup file.
    exit /b 1
)
for %%F in ("%BACKUP_FILE%") do if %%~zF EQU 0 (
    echo Backup file is empty: "%BACKUP_FILE%"
    exit /b 1
)

echo Backup created: "%BACKUP_FILE%"
endlocal
