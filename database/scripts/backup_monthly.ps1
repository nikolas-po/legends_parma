# Месячный бэкап «Легенды Пармы» (Windows)
# Файлы + БД + системная конфигурация. Запускается 12-го числа в 03:03

param()

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $ScriptDir "backup_core.ps1")

try {
    $global:Config = Load-BackupConfig
    
    # Проверка дня месяца (раскомментируй для продакшена)
    # $dayOfMonth = (Get-Date).Day
    # if ($dayOfMonth -ne [int]$global:Config.MONTHLY_DAY) {
    #     Write-BackupLog "INFO" "Сегодня не день месячного бэкапа (требуется $($global:Config.MONTHLY_DAY), сейчас $dayOfMonth)"
    #     exit 0
    # }
    
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $backupName = "monthly_$timestamp"
    $tempDir = Join-Path $env:TEMP "legends-parma-backup\monthly\$backupName"
    New-Item -ItemType Directory -Path $tempDir -Force | Out-Null
    
    Start-Metrics "monthly" $backupName
    Write-BackupLog "INFO" "Запуск месячного бэкапа"
    
    # Шаг 1: Файлы проекта
    Backup-ProjectFiles $tempDir
    
    # Шаг 2: Дамп БД
    Backup-Database $tempDir
    
    # Шаг 3: Системная конфигурация
    Backup-SystemConfig $tempDir
    
    # Шаг 4: Архивация ZIP
    $archivePath = Join-Path $env:TEMP "legends-parma-backup\monthly\$backupName.zip"
    Create-ZipArchive $tempDir $archivePath
    
    # Шаг 5: Шифрование
    $encrypted = Encrypt-Backup $archivePath
    
    # Шаг 6: Перемещение в локальное хранилище
    $finalPath = Join-Path $global:Config.BACKUP_ROOT "monthly\$(Split-Path -Leaf $encrypted)"
    Move-Item $encrypted $finalPath -Force
    
    # Загрузка в облачное хранилище
    Upload-ToCloud $finalPath "monthly"
    
    # Шаг 7: Ротация
    Rotate-Backups "monthly" ([int]$global:Config.RETENTION_MONTHLY)
    
    Finish-Metrics "success" $finalPath
    Send-Notification "success" "Месячный бэкап завершён: $backupName`nРазмер: $($global:Metrics.file_size_human)"
    Write-BackupLog "INFO" "Месячный бэкап завершён"
}
catch {
    Write-BackupLog "ERROR" $_.Exception.Message
    Finish-Metrics "error"
    Send-Notification "error" "Месячный бэкап ОШИБКА: $($_.Exception.Message)"
    exit 1
}
finally {
    Remove-Item "$env:TEMP\legends-parma-backup\monthly" -Recurse -Force -ErrorAction SilentlyContinue
}
