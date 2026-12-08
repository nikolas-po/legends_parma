# Восстановление из бэкапа "Легенды Пармы" (Windows)

param(
    [Parameter(Mandatory=$true)]
    [string]$BackupFile,
    
    [switch]$RestoreDB,
    [switch]$RestoreFiles,
    [switch]$Decrypt
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $ScriptDir "backup_core.ps1")

$global:Config = Load-BackupConfig

Write-Host "Восстановление из: $BackupFile" -ForegroundColor Cyan

# Расшифровка если нужно
if ($BackupFile -match "\.encrypted$") {
    Write-Host "Расшифровка..." -ForegroundColor Yellow
    
    $password = $global:Config.GPG_PASSPHRASE
    if ([string]::IsNullOrWhiteSpace($password)) {
        throw "GPG_PASSPHRASE не задан в secrets.conf"
    }
    
    $decryptedFile = $BackupFile -replace '\.encrypted$', ''
    
    $aes = [System.Security.Cryptography.Aes]::Create()
    $aes.KeySize = 256
    $aes.Mode = [System.Security.Cryptography.CipherMode]::CBC
    
    $pdb = [System.Security.Cryptography.Rfc2898DeriveBytes]::new(
        $password,
        [System.Text.Encoding]::UTF8.GetBytes("LegendsParmaBackup"),
        100000
    )
    $aes.Key = $pdb.GetBytes(32)
    $aes.IV = $pdb.GetBytes(16)
    
    $inputStream = [System.IO.File]::OpenRead($BackupFile)
    $outputStream = [System.IO.File]::Create($decryptedFile)
    $cryptoStream = [System.Security.Cryptography.CryptoStream]::new(
        $outputStream, $aes.CreateDecryptor(), [System.Security.Cryptography.CryptoStreamMode]::Read
    )
    
    $inputStream.CopyTo($cryptoStream)
    
    $inputStream.Close()
    $outputStream.Close()
    $cryptoStream.Close()
    
    $BackupFile = $decryptedFile
    Write-Host "Расшифровано: $BackupFile" -ForegroundColor Green
}

# Извлечение ZIP
$tempDir = Join-Path $env:TEMP "legends-parma-restore-$(Get-Date -Format 'yyyyMMdd_HHmmss')"
New-Item -ItemType Directory -Path $tempDir -Force | Out-Null

Write-Host "Извлечение архива..." -ForegroundColor Yellow
Expand-Archive -Path $BackupFile -DestinationPath $tempDir -Force

# Восстановление БД
if ($RestoreDB -or (-not $RestoreFiles)) {
    $sqlFiles = Get-ChildItem $tempDir -Recurse -Filter "*.sql"
    if ($sqlFiles) {
        Write-Host "Восстановление базы данных: $($global:Config.DB_NAME)" -ForegroundColor Yellow
        
        $env:MYSQL_PWD = $global:Config.DB_PASSWORD
        try {
            & mysql `
                --host=$global:Config.DB_HOST `
                --port=$global:Config.DB_PORT `
                --user=$global:Config.DB_USER `
                $global:Config.DB_NAME `
                -e "source $($sqlFiles[0].FullName)"
            
            Write-Host "База данных восстановлена!" -ForegroundColor Green
        } finally {
            Remove-Item Env:\MYSQL_PWD -ErrorAction SilentlyContinue
        }
    }
}

# Восстановление файлов
if ($RestoreFiles) {
    $projectDir = Join-Path $tempDir "project_files"
    if (Test-Path $projectDir) {
        Write-Host "Восстановление файлов в: $($global:Config.PROJECT_FILES)" -ForegroundColor Yellow
        robocopy $projectDir $global:Config.PROJECT_FILES /MIR /NFL /NDL /NJH /NJS | Out-Null
        Write-Host "Файлы восстановлены!" -ForegroundColor Green
    }
}

# Очистка
Remove-Item $tempDir -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "Восстановление завершено!" -ForegroundColor Green
