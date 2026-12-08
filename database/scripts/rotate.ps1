# Ротация старых бэкапов "Легенды Пармы" (Windows)

param(
    [string]$Type = "all"
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $ScriptDir "backup_core.ps1")

$global:Config = Load-BackupConfig

$types = @()
if ($Type -eq "all") {
    $types = @("daily", "weekly", "monthly")
} else {
    $types = @($Type)
}

foreach ($t in $types) {
    $retention = switch ($t) {
        "daily" { [int]$global:Config.RETENTION_DAILY }
        "weekly" { [int]$global:Config.RETENTION_WEEKLY }
        "monthly" { [int]$global:Config.RETENTION_MONTHLY }
    }
    
    Write-Host "Ротация $t бэкапов (храним $retention)..." -ForegroundColor Cyan
    Rotate-Backups $t $retention
}

Write-Host "Ротация завершена!" -ForegroundColor Green
