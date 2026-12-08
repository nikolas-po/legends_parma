# Ротация старых бэкапов «Легенды Пармы» (Windows)

param(
    [ValidateSet("daily", "weekly", "monthly", "all")]
    [string]$Type = "all"
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $ScriptDir "backup_core.ps1")

try {
    $global:Config = Load-BackupConfig
    
    Write-BackupLog "INFO" "=== РОТАЦИЯ БЭКАПОВ (тип: $Type) ==="
    
    switch ($Type) {
        "daily"   { Rotate-Backups "daily"   ([int]$global:Config.RETENTION_DAILY) }
        "weekly"  { Rotate-Backups "weekly"  ([int]$global:Config.RETENTION_WEEKLY) }
        "monthly" { Rotate-Backups "monthly" ([int]$global:Config.RETENTION_MONTHLY) }
        "all" {
            Rotate-Backups "daily"   ([int]$global:Config.RETENTION_DAILY)
            Rotate-Backups "weekly"  ([int]$global:Config.RETENTION_WEEKLY)
            Rotate-Backups "monthly" ([int]$global:Config.RETENTION_MONTHLY)
        }
    }
    
    Write-BackupLog "INFO" "=== РОТАЦИЯ ЗАВЕРШЕНА ==="
}
catch {
    Write-BackupLog "ERROR" $_.Exception.Message
    exit 1
}
