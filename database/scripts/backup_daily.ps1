# Ежедневный бэкап «Легенды Пармы» (Windows)
# Только база данных. Запускается Task Scheduler ежедневно в 03:03

param()

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $ScriptDir "backup_core.ps1")

try {
    $global:Config = Load-BackupConfig
    
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $backupName = "daily_$timestamp"
    $tempDir = Join-Path $env:TEMP "legends-parma-backup\daily\$backupName"
    New-Item -ItemType Directory -Path $tempDir -Force | Out-Null
    
    Start-Metrics "daily" $backupName
    Write-BackupLog "INFO" "Запуск ежедневного бэкапа"
    
    # Шаг 1: Дамп БД
    Backup-Database $tempDir
    
    # Шаг 2: Архивация ZIP
    $archivePath = Join-Path $env:TEMP "legends-parma-backup\daily\$backupName.zip"
    Create-ZipArchive $tempDir $archivePath
    
    # Шаг 3: Шифрование
    $encrypted = Encrypt-Backup $archivePath
    
    # Шаг 4: Перемещение в локальное хранилище
    $finalPath = Join-Path $global:Config.BACKUP_ROOT "daily\$(Split-Path -Leaf $encrypted)"
    Move-Item $encrypted $finalPath -Force
    
    # Загрузка в облачное хранилище
    Upload-ToCloud $finalPath "daily"
    
    # Шаг 5: Ротация
    Rotate-Backups "daily" ([int]$global:Config.RETENTION_DAILY)
    
    Finish-Metrics "success" $finalPath
    Send-Notification "success" "Ежедневный бэкап завершён: $backupName`nРазмер: $($global:Metrics.file_size_human)"
    Write-BackupLog "INFO" "Ежедневный бэкап завершён"
}
catch {
    Write-BackupLog "ERROR" $_.Exception.Message
    Finish-Metrics "error"
    Send-Notification "error" "Ежедневный бэкап ОШИБКА: $($_.Exception.Message)"
    exit 1
}
finally {
    Remove-Item "$env:TEMP\legends-parma-backup\daily" -Recurse -Force -ErrorAction SilentlyContinue
}
