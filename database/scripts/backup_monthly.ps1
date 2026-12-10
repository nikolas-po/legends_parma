# Месячный бэкап "Легенды Пармы" (Windows)
# БД + файлы + системная конфигурация. Запускается по расписанию

param()

$ErrorActionPreference = "Stop"

# Логирование ошибок до всего остального
$ErrorLogPath = Join-Path $env:LOCALAPPDATA "LegendsParma\backups\logs\error.log"
if (-not (Test-Path (Split-Path -Parent $ErrorLogPath))) {
    New-Item -ItemType Directory -Path (Split-Path -Parent $ErrorLogPath) -Force | Out-Null
}
Add-Content -Path $ErrorLogPath -Value "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] Месячный скрипт запущен" -Encoding UTF8

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

try {
    . (Join-Path $ScriptDir "backup_core.ps1")
} catch {
    Add-Content -Path $ErrorLogPath -Value "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] ОШИБКА загрузки backup_core.ps1: $($_.Exception.Message)" -Encoding UTF8
    throw
}

try {
    $global:Config = Load-BackupConfig
    
    # Проверка дня месяца
    $dayOfMonth = (Get-Date).Day
    if ($dayOfMonth -ne [int]$global:Config.MONTHLY_DAY) {
        Write-BackupLog "INFO" "Пропуск: сегодня $dayOfMonth-е, запланировано $($global:Config.MONTHLY_DAY)-е"
        exit 0
    }
    
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $backupName = "monthly_$timestamp"
    $tempDir = Join-Path $env:TEMP "legends-parma-backup\monthly\$backupName"
    New-Item -ItemType Directory -Path $tempDir -Force | Out-Null
    
    Start-Metrics "monthly" $backupName
    Write-BackupLog "INFO" "Запуск месячного бэкапа"
    
    Backup-ProjectFiles $tempDir
    Backup-Database $tempDir
    Backup-SystemConfig $tempDir
    
    $archivePath = Join-Path $env:TEMP "legends-parma-backup\monthly\$backupName.zip"
    Create-ZipArchive $tempDir $archivePath
    
    $encrypted = Encrypt-Backup $archivePath
    
    $finalPath = Join-Path $global:Config.BACKUP_ROOT "monthly\$(Split-Path -Leaf $encrypted)"
    Move-Item $encrypted $finalPath -Force
    
    Upload-ToCloud $finalPath "monthly"
    
    Rotate-Backups "monthly" ([int]$global:Config.RETENTION_MONTHLY)
    
    Finish-Metrics "success" $finalPath
    Send-Notification "success" "Месячный бэкап завершён: $backupName`nРазмер: $($global:Metrics.file_size_human)"
    Write-BackupLog "INFO" "Месячный бэкап завершён"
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
    Send-Notification "error" "Месячный бэкап ОШИБКА (строка $errorLine):`n$errorMsg"
    exit 1
}
finally {
    Remove-Item "$env:TEMP\legends-parma-backup\monthly" -Recurse -Force -ErrorAction SilentlyContinue
}
