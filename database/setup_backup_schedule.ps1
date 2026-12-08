$ErrorActionPreference = "Stop"

$backupScript = Join-Path $PSScriptRoot "backup_database.bat"
if (-not (Test-Path -LiteralPath $backupScript -PathType Leaf)) {
    throw "Backup script was not found: $backupScript"
}

$identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$command = '"' + $backupScript + '"'
$action = New-ScheduledTaskAction `
    -Execute $env:ComSpec `
    -Argument "/d /c $command" `
    -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Daily -At "2:00AM"
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1)
$principal = New-ScheduledTaskPrincipal `
    -UserId $identity `
    -LogonType Interactive `
    -RunLevel Limited

Register-ScheduledTask `
    -TaskName "LegendsParma-MySQL-Backup" `
    -Description "Daily full backup of the Legends Parma MySQL database." `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Principal $principal `
    -Force | Out-Null

Write-Output "Daily backup task registered for $identity at 02:00."
Write-Output "The task runs when this Windows user is signed in; configure mysql_config_editor for this account."
