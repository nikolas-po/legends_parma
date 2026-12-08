# Еженедельный бэкап «Легенды Пармы» (Windows)
# Файлы проекта + БД. Запускается Task Scheduler по средам в 03:03

param()

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $ScriptDir "backup_core.ps1")

try {
    $global:Config = Load-BackupConfig
    
    # Проверка дня недели (раскомментируй для продакшена)
    $currentDay = (Get-Date).DayOfWeek.value__
    $weeklyDay = switch ($global:Config.WEEKLY_DAY) {
        "Sunday"    { 0 }
        "Monday"    { 1 }
        "Tuesday"   { 2 }
        "Wednesday" { 3 }
        "Thursday"  { 4 }
        "Friday"    { 5 }
        "Saturday"  { 6 }
        default     { 3 }
    }
    # if ($currentDay -ne $weeklyDay) {
    #     Write-Host "Сегодня не день еженедельного бэкапа" -ForegroundColor Yellow
    #     exit 0
    # }
    
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $backupName = "weekly_$timestamp"
    $tempDir = Join-Path $env:TEMP "legends-parma-backup\weekly\$backupName"
    New-Item -ItemType Directory -Path $tempDir -Force | Out-Null
    
    Start-Metrics "weekly" $backupName
    Write-BackupLog "INFO" "Запуск еженедельного бэкапа"
    
    # Шаг 1: Файлы проекта
    Backup-ProjectFiles $tempDir
    
    # Шаг 2: Дамп БД
    Backup-Database $tempDir
    
    # Шаг 3: Архивация ZIP
    $archivePath = Join-Path $env:TEMP "legends-parma-backup\weekly\$backupName.zip"
    Create-ZipArchive $tempDir $archivePath
    
    # Шаг 4: Шифрование
    $encrypted = Encrypt-Backup $archivePath
    
    # Шаг 5: Перемещение в локальное хранилище
    $finalPath = Join-Path $global:Config.BACKUP_ROOT "weekly\$(Split-Path -Leaf $encrypted)"
    Move-Item $encrypted $finalPath -Force
    
    # Загрузка в облачное хранилище
    Upload-ToCloud $finalPath "weekly"
    
    # Шаг 6: Ротация
    Rotate-Backups "weekly" ([int]$global:Config.RETENTION_WEEKLY)
    
    Finish-Metrics "success" $finalPath
    Send-Notification "success" "Еженедельный бэкап завершён: $backupName`nРазмер: $($global:Metrics.file_size_human)"
    Write-BackupLog "INFO" "Еженедельный бэкап завершён"
}
catch {
    Write-BackupLog "ERROR" $_.Exception.Message
    Finish-Metrics "error"
    Send-Notification "error" "Еженедельный бэкап ОШИБКА: $($_.Exception.Message)"
    exit 1
}
finally {
    Remove-Item "$env:TEMP\legends-parma-backup\weekly" -Recurse -Force -ErrorAction SilentlyContinue
}
