# Регистрация задач резервного копирования в Планировщике Windows
# Автоматически запрашивает права администратора

param()

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# Проверка прав администратора
$currentPrincipal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
$isAdmin = $currentPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Host "Требуются права администратора. Запрашиваю..." -ForegroundColor Yellow
    Write-Host "Появится окно UAC - нажмите 'Да'" -ForegroundColor Yellow
    Start-Sleep -Seconds 1
    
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
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$scriptsDir\backup_daily.ps1`"" `
    -WorkingDirectory $scriptsDir
$dailyTrigger = New-ScheduledTaskTrigger -Daily -At $DailyTime
$dailySettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "LegendsParma-Backup-Daily" `
    -Description "Ежедневный бэкап БД Легенды Пармы" `
    -Action $dailyAction -Trigger $dailyTrigger -Settings $dailySettings | Out-Null
Write-Host "Зарегистрирована задача: LegendsParma-Backup-Daily (ежедневно в $DailyTime)" -ForegroundColor Green

# Еженедельный бэкап
$weeklyAction = New-ScheduledTaskAction -Execute $powershellExe `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$scriptsDir\backup_weekly.ps1`"" `
    -WorkingDirectory $scriptsDir
$weeklyTrigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $WeeklyDay -At $DailyTime
$weeklySettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "LegendsParma-Backup-Weekly" `
    -Description "Еженедельный бэкап (файлы+БД) Легенды Пармы" `
    -Action $weeklyAction -Trigger $weeklyTrigger -Settings $weeklySettings | Out-Null
Write-Host "Зарегистрирована задача: LegendsParma-Backup-Weekly ($WeeklyDay в $DailyTime)" -ForegroundColor Green

# Месячный бэкап
$monthlyAction = New-ScheduledTaskAction -Execute $powershellExe `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$scriptsDir\backup_monthly.ps1`"" `
    -WorkingDirectory $scriptsDir
$monthlyTrigger = New-ScheduledTaskTrigger -Daily -At $DailyTime
$monthlySettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 3) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "LegendsParma-Backup-Monthly" `
    -Description "Месячный бэкап (файлы+БД+конфиг) Легенды Пармы" `
    -Action $monthlyAction -Trigger $monthlyTrigger -Settings $monthlySettings | Out-Null
Write-Host "Зарегистрирована задача: LegendsParma-Backup-Monthly (ежедневно, проверка $MonthlyDay-го числа)" -ForegroundColor Green

Write-Host ""
Write-Host "Все задачи зарегистрированы!" -ForegroundColor Green
Write-Host "Управление: taskschd.msc или schtasks /query /tn `"LegendsParma-Backup-*`""

Write-Host ""
Write-Host "Окно закроется через 5 секунд..." -ForegroundColor Gray
Start-Sleep -Seconds 5
