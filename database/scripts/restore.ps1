# Восстановление из резервной копии «Легенды Пармы» (Windows)

param(
    [Parameter(Mandatory)]
    [ValidateSet("daily", "weekly", "monthly")]
    [string]$Type,
    
    [Parameter(Mandatory)]
    [string]$BackupFile,
    
    [string]$RestoreDir = "$env:TEMP\legends-parma-restore"
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $ScriptDir "backup_core.ps1")

function Restore-Database {
    param([string]$SqlFile)
    
    Write-BackupLog "INFO" "Восстановление БД: $($global:Config.DB_NAME)"
    
    $env:MYSQL_PWD = $global:Config.DB_PASSWORD
    try {
        & mysql --host=$global:Config.DB_HOST `
                --port=$global:Config.DB_PORT `
                --user=$global:Config.DB_USER `
                --default-character-set=utf8mb4 `
                $global:Config.DB_NAME `
                --execute="source $SqlFile" 2>&1 | Out-Null
        
        if ($LASTEXITCODE -ne 0) {
            throw "Ошибка восстановления БД"
        }
    }
    finally {
        Remove-Item Env:\MYSQL_PWD -ErrorAction SilentlyContinue
    }
    
    Write-BackupLog "INFO" "БД восстановлена"
}

function Restore-ProjectFiles {
    param([string]$SourceDir)
    
    $projectFilesDir = Join-Path $SourceDir "project_files"
    if (-not (Test-Path $projectFilesDir)) {
        Write-BackupLog "WARN" "В бэкапе нет файлов проекта"
        return
    }
    
    Write-BackupLog "INFO" "Восстановление файлов: $projectFilesDir → $($global:Config.PROJECT_FILES)"
    New-Item -ItemType Directory -Path $global:Config.PROJECT_FILES -Force | Out-Null
    robocopy $projectFilesDir $global:Config.PROJECT_FILES /MIR /NFL /NDL /NJH /NJS | Out-Null
    Write-BackupLog "INFO" "Файлы восстановлены"
}

function Decrypt-Backup {
    param([string]$InputFile)
    
    $outputFile = $InputFile -replace '\.encrypted$', ''
    Write-BackupLog "INFO" "Расшифровка: $InputFile"
    
    $password = $global:Config.GPG_PASSPHRASE
    if ([string]::IsNullOrWhiteSpace($password)) {
        # DPAPI — привязка к учётной записи Windows
        Copy-Item $InputFile $outputFile
        cipher /d $outputFile | Out-Null
    }
    else {
        # AES-256
        $aes = [System.Security.Cryptography.Aes]::Create()
        $aes.KeySize = 256
        $aes.Mode = [System.Security.Cryptography.CipherMode]::CBC
        
        $pdb = [System.Security.Cryptography.Rfc2898DeriveBytes]::new(
            $password, 
            [System.Text.Encoding]::UTF8.GetBytes("LegendsParmaBackup"), 
            100000
        )
        $aes.Key = $pdb.GetBytes(32)
        
        $inputStream = [System.IO.File]::OpenRead($InputFile)
        $aes.IV = $pdb.GetBytes(16)
        
        $outputStream = [System.IO.File]::Create($outputFile)
        $cryptoStream = [System.Security.Cryptography.CryptoStream]::new(
            $inputStream, $aes.CreateDecryptor(), [System.Security.Cryptography.CryptoStreamMode]::Read
        )
        
        $cryptoStream.CopyTo($outputStream)
        
        $inputStream.Close()
        $outputStream.Close()
        $cryptoStream.Close()
    }
    
    Write-BackupLog "INFO" "Файл расшифрован: $outputFile"
    return $outputFile
}

try {
    $global:Config = Load-BackupConfig
    
    if (-not (Test-Path $BackupFile)) {
        throw "Файл бэкапа не найден: $BackupFile"
    }
    
    Write-BackupLog "INFO" "=== ВОССТАНОВЛЕНИЕ ==="
    Write-BackupLog "INFO" "Тип: $Type, Файл: $BackupFile"
    
    New-Item -ItemType Directory -Path $RestoreDir -Force | Out-Null
    
    # Расшифровка
    $decryptedFile = $BackupFile
    if ($BackupFile -like "*.encrypted") {
        $decryptedFile = Decrypt-Backup $BackupFile
    }
    
    # Распаковка
    $extractDir = Join-Path $RestoreDir "extracted"
    if ($decryptedFile -like "*.zip") {
        Write-BackupLog "INFO" "Распаковка: $decryptedFile → $extractDir"
        New-Item -ItemType Directory -Path $extractDir -Force | Out-Null
        Expand-Archive -Path $decryptedFile -DestinationPath $extractDir -Force
        
        $dataDir = (Get-ChildItem $extractDir -Directory | Select-Object -First 1).FullName
    }
    else {
        $dataDir = $RestoreDir
        Copy-Item $decryptedFile $dataDir
    }
    
    # Восстановление по типу
    switch ($Type) {
        "daily" {
            $sqlFile = Get-ChildItem $dataDir -Recurse -Filter "*.sql" | Select-Object -First 1
            if (-not $sqlFile) { throw "SQL-файл не найден" }
            Restore-Database $sqlFile.FullName
        }
        "weekly" {
            Restore-ProjectFiles $dataDir
            $sqlFile = Get-ChildItem $dataDir -Recurse -Filter "*.sql" | Select-Object -First 1
            if ($sqlFile) { Restore-Database $sqlFile.FullName }
        }
        "monthly" {
            Restore-ProjectFiles $dataDir
            $sqlFile = Get-ChildItem $dataDir -Recurse -Filter "*.sql" | Select-Object -First 1
            if ($sqlFile) { Restore-Database $sqlFile.FullName }
        }
    }
    
    Write-BackupLog "INFO" "=== ВОССТАНОВЛЕНИЕ ЗАВЕРШЕНО ==="
}
catch {
    Write-BackupLog "ERROR" $_.Exception.Message
    exit 1
}
