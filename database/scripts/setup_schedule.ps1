# Регистрация задач резервного копирования в Task Scheduler (Windows)
# Автоматически запрашивает права администратора

param()

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# Проверка прав администратора
$currentPrincipal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
$isAdmin = $currentPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Host "Требуются права администратора. Запрашиваю..." -ForegroundColor Yellow
    Write-Host "Появится окно UAC - нажми 'Да'" -ForegroundColor Yellow
    Start-Sleep -Seconds 1
    
    # Перезапуск от администратора
    $scriptPath = $MyInvocation.MyCommand.Path
    Start-Process powershell.exe -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$scriptPath`""
    exit
}

# Загрузка конфигурации
$ConfigDir = Join-Path (Split-Path -Parent $ScriptDir) "config"
$configPath = Join-Path $ConfigDir "backup.conf"

if (-not (Test-Path $configPath)) {
    throw "Конфиг не найден: $configPath"
}

$config = @{}
Get-Content $configPath -Encoding UTF8 | ForEach-Object {
    if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
        $key = $matches[1].Trim()
        $value = $matches[2].Trim().Trim('"')
        $value = [Environment]::ExpandEnvironmentVariables($value)
        $config[$key] = $value
    }
}

$BackupRoot = $config.BACKUP_ROOT
$DailyTime = if ($config.DAILY_TIME) { $config.DAILY_TIME } else { "03:03" }
$WeeklyDay = if ($config.WEEKLY_DAY) { $config.WEEKLY_DAY } else { "Wednesday" }
$MonthlyDay = if ($config.MONTHLY_DAY) { [int]$config.MONTHLY_DAY } else { 12 }

Write-Host "Настройки расписания:" -ForegroundColor Cyan
Write-Host "  Ежедневно: $DailyTime"
Write-Host "  Еженедельно: $WeeklyDay в $DailyTime"
Write-Host "  Ежемесячно: $MonthlyDay-го числа в $DailyTime"
Write-Host ""

# Пути к скриптам
$scriptsDir = $ScriptDir
$powershellExe = (Get-Command powershell.exe).Source

# Создание каталогов
@("$BackupRoot\daily", "$BackupRoot\weekly", "$BackupRoot\monthly", "$BackupRoot\logs") | ForEach-Object {
    if (-not (Test-Path $_)) { New-Item -ItemType Directory -Path $_ -Force | Out-Null }
}

# Удаление старых задач
@("LegendsParma-Backup-Daily", "LegendsParma-Backup-Weekly", "LegendsParma-Backup-Monthly") | ForEach-Object {
    Unregister-ScheduledTask -TaskName $_ -Confirm:$false -ErrorAction SilentlyContinue
}

# Ежедневный бэкап
$dailyAction = New-ScheduledTaskAction -Execute $powershellExe `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$scriptsDir\backup_daily.ps1`""
$dailyTrigger = New-ScheduledTaskTrigger -Daily -At $DailyTime
$dailySettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "LegendsParma-Backup-Daily" `
    -Description "Ежедневный бэкап БД Legends of Parma" `
    -Action $dailyAction -Trigger $dailyTrigger -Settings $dailySettings -RunLevel Highest | Out-Null
Write-Host "Зарегистрирована задача: LegendsParma-Backup-Daily (ежедневно в $DailyTime)" -ForegroundColor Green

# Еженедельный бэкап
$weeklyAction = New-ScheduledTaskAction -Execute $powershellExe `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$scriptsDir\backup_weekly.ps1`""
$weeklyTrigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $WeeklyDay -At $DailyTime
$weeklySettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName "LegendsParma-Backup-Weekly" `
    -Description "Еженедельный бэкап файлов+БД Legends of Parma" `
    -Action $weeklyAction -Trigger $weeklyTrigger -Settings $weeklySettings -RunLevel Highest | Out-Null
Write-Host "Зарегистрирована задача: LegendsParma-Backup-Weekly ($WeeklyDay в $DailyTime)" -ForegroundColor Green

# Месячный бэкап
$monthlyAction = New-ScheduledTaskAction -Execute $powershellExe `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$scriptsDir\backup_monthly.ps1`""
$monthlyTrigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -WeeksInterval 1 -At $DailyTime
# Для месячного используем Daily trigger с проверкой дня в скрипте
$monthlyTrigger = New-ScheduledTaskTrigger -Daily -At $DailyTime
$monthlySettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 3)
Register-ScheduledTask -TaskName "LegendsParma-Backup-Monthly" `
    -Description "Месячный бэкап файлов+БД+конфиг Legends of Parma (запускается ежедневно, проверка дня в скрипте)" `
    -Action $monthlyAction -Trigger $monthlyTrigger -Settings $monthlySettings -RunLevel Highest | Out-Null
Write-Host "Зарегистрирована задача: LegendsParma-Backup-Monthly (ежедневно, проверка $MonthlyDay-го числа)" -ForegroundColor Green

Write-Host ""
Write-Host "Все задачи зарегистрированы!" -ForegroundColor Green
Write-Host "Управление: taskschd.msc или schtasks /query /tn `"LegendsParma-Backup-*`""
Write-Host ""
Write-Host "Окно закроется через 5 секунд..." -ForegroundColor Gray

Start-Sleep -Seconds 5
