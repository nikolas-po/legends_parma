# Тест уведомлений "Легенды Пармы" (Windows)

param()

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $ScriptDir "backup_core.ps1")

$global:Config = Load-BackupConfig

Write-Host "Тест Telegram-уведомления..." -ForegroundColor Cyan

Send-Notification "test" "Тестовое сообщение от системы бэкапов Легенды Пармы"

Write-Host "Тест завершён! Проверьте Telegram." -ForegroundColor Green
