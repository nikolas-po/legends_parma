# Еженедельный бэкап "Легенды Пармы" (Windows)
# БД + файлы проекта. Запускается еженедельно

param()

$ErrorActionPreference = "Stop"

# Логирование ошибок до всего остального
$ErrorLogPath = Join-Path $env:LOCALAPPDATA "LegendsParma\backups\logs\error.log"
if (-not (Test-Path (Split-Path -Parent $ErrorLogPath))) {
    New-Item -ItemType Directory -Path (Split-Path -Parent $ErrorLogPath) -Force | Out-Null
}
Add-Content -Path $ErrorLogPath -Value "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] Еженедельный скрипт запущен" -Encoding UTF8

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

try {
    . (Join-Path $ScriptDir "backup_core.ps1")
} catch {
    Add-Content -Path $ErrorLogPath -Value "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] ОШИБКА загрузки backup_core.ps1: $($_.Exception.Message)" -Encoding UTF8
    throw
}

try {
    $global:Config = Load-BackupConfig
    
    # Проверка дня недели (раскомментируйте для продакшена)
    # $currentDay = (Get-Date).DayOfWeek.value__
    # $weeklyDay = switch ($global:Config.WEEKLY_DAY) {
    #     "Sunday"    { 0 }
    #     "Monday"    { 1 }
    #     "Tuesday"   { 2 }
    #     "Wednesday" { 3 }
    #     "Thursday"  { 4 }
    #     "Friday"    { 5 }
    #     "Saturday"  { 6 }
    #     default     { 3 }
    # }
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
    
    Backup-ProjectFiles $tempDir
    Backup-Database $tempDir
    
    $archivePath = Join-Path $env:TEMP "legends-parma-backup\weekly\$backupName.zip"
    Create-ZipArchive $tempDir $archivePath
    
    $encrypted = Encrypt-Backup $archivePath
    
    $finalPath = Join-Path $global:Config.BACKUP_ROOT "weekly\$(Split-Path -Leaf $encrypted)"
    Move-Item $encrypted $finalPath -Force
    
    Upload-ToCloud $finalPath "weekly"
    
    Rotate-Backups "weekly" ([int]$global:Config.RETENTION_WEEKLY)
    
    Finish-Metrics "success" $finalPath
    Send-Notification "success" "Еженедельный бэкап завершён: $backupName`nРазмер: $($global:Metrics.file_size_human)"
    Write-BackupLog "INFO" "Еженедельный бэкап завершён"
}
catch {
    $errorMsg = $_.Exception.Message
    $errorLine = $_.InvocationInfo.ScriptLineNumber
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    
    if ($global:Config -and $global:Config.BACKUP_ROOT) {
        $logFile = Join-Path $global:Config.BACKUP_ROOT "logs\backup.log"
    } else {
        $logFile = Join-Path $env:LOCALAPPDATA "LegendsParma\backups\logs\backup.log"
    }
    
    $logDir = Split-Path -Parent $logFile
    if (-not (Test-Path $logDir)) {
        New-Item -ItemType Directory -Path $logDir -Force | Out-Null
    }
    
    Add-Content -Path $logFile -Value "[$timestamp] [ERROR] $errorMsg (строка $errorLine)" -Encoding UTF8
    Add-Content -Path $ErrorLogPath -Value "[$timestamp] ОШИБКА строка $errorLine : $errorMsg" -Encoding UTF8
    
    if ($global:Metrics) { Finish-Metrics "error" }
    Send-Notification "error" "Еженедельный бэкап ОШИБКА (строка $errorLine):`n$errorMsg"
    exit 1
}
finally {
    Remove-Item "$env:TEMP\legends-parma-backup\weekly" -Recurse -Force -ErrorAction SilentlyContinue
}
