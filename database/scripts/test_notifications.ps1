# Тест уведомлений «Легенды Пармы» (Windows) — только Telegram

param()

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $ScriptDir "backup_core.ps1")

$global:Config = Load-BackupConfig
$global:ComputerName = $env:COMPUTERNAME

Write-Host "=== ТЕСТ TELEGRAM УВЕДОМЛЕНИЙ ===" -ForegroundColor Cyan
Write-Host ""

Write-Host "Отправка тестового сообщения..." -ForegroundColor Yellow
try {
    Send-Notification "success" "Тест уведомлений — если вы видите это сообщение, Telegram настроен корректно."
    Write-Host "[OK] Telegram сообщение отправлено" -ForegroundColor Green
}
catch {
    Write-Host "[ОШИБКА] $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Проверьте secrets.conf:"
    Write-Host "  TELEGRAM_BOT_TOKEN"
    Write-Host "  TELEGRAM_CHAT_ID"
}
Write-Host ""
Write-Host "=== ТЕСТ ЗАВЕРШЁН ===" -ForegroundColor Cyan
