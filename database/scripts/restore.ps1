# Восстановление из бэкапа "Легенды Пармы" (Windows)

param(
    [Parameter(Mandatory=$true)]
    [string]$BackupFile,

    [switch]$RestoreDB,
    [switch]$RestoreFiles
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $ScriptDir "backup_core.ps1")

$global:Config = Load-BackupConfig

# Пути временных файлов, которые надо удалить при любом исходе
$script:TempDir = $null
$script:DecryptedTmp = $null

function Remove-RestoreTemp {
    # Расшифрованный ZIP с базой не должен оставаться на диске
    if ($script:DecryptedTmp -and (Test-Path -LiteralPath $script:DecryptedTmp)) {
        Remove-Item -LiteralPath $script:DecryptedTmp -Force -ErrorAction SilentlyContinue
    }
    $script:DecryptedTmp = $null

    if ($script:TempDir -and (Test-Path -LiteralPath $script:TempDir)) {
        $removed = $false
        for ($i = 1; ($i -le 5) -and (-not $removed); $i++) {
            try {
                [GC]::Collect()
                [GC]::WaitForPendingFinalizers()
                Remove-Item -LiteralPath $script:TempDir -Recurse -Force -ErrorAction Stop
                $removed = $true
            } catch {
                Start-Sleep -Seconds 2
            }
        }
        if (-not $removed) {
            Write-Host "Не удалось удалить temp папку (можно удалить вручную): $($script:TempDir)" -ForegroundColor Yellow
        }
    }
    $script:TempDir = $null
}

trap {
    Write-Host "Ошибка восстановления: $($_.Exception.Message)" -ForegroundColor Red
    Remove-RestoreTemp
    exit 1
}

Write-Host "Восстановление из: $BackupFile" -ForegroundColor Cyan

# Проверка существования файла
if (-not (Test-Path $BackupFile)) {
    throw "Файл не найден: $BackupFile"
}

# Расшифровка если нужно
if ($BackupFile -match "\.encrypted$") {
    Write-Host "Расшифровка..." -ForegroundColor Yellow

    $password = $global:Config.GPG_PASSPHRASE
    if ([string]::IsNullOrWhiteSpace($password)) {
        throw "GPG_PASSPHRASE не задан в secrets.conf"
    }

    # Расшифрованный файл пишем во временную папку пользователя, а не рядом с бэкапом
    $decryptedFile = Join-Path $env:TEMP ("legends-parma-" + [guid]::NewGuid().ToString("N") + ".zip")
    $script:DecryptedTmp = $decryptedFile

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

    # Простая расшифровка (для файлов до 100 МБ)
    $encryptedData = [System.IO.File]::ReadAllBytes($BackupFile)
    $decryptor = $aes.CreateDecryptor()
    $decryptedData = $decryptor.TransformFinalBlock($encryptedData, 0, $encryptedData.Length)
    [System.IO.File]::WriteAllBytes($decryptedFile, $decryptedData)

    $BackupFile = $decryptedFile
    Write-Host "Расшифровано во временный файл" -ForegroundColor Green
}

# Проверка что файл ZIP
if ($BackupFile -notmatch "\.zip$") {
    throw "Файл не является ZIP архивом: $BackupFile"
}

Write-Host "Размер архива: $([math]::Round((Get-Item $BackupFile).Length/1KB, 1)) КБ" -ForegroundColor Gray

# Извлечение ZIP
$tempDir = Join-Path $env:TEMP "legends-parma-restore-$(Get-Date -Format 'yyyyMMdd_HHmmss')"
New-Item -ItemType Directory -Path $tempDir -Force | Out-Null
$script:TempDir = $tempDir

Write-Host "Извлечение архива..." -ForegroundColor Yellow

try {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::ExtractToDirectory($BackupFile, $tempDir)
    Write-Host "Архив извлечён" -ForegroundColor Green
}
catch {
    Write-Host "Ошибка Expand-Archive, пробую альтернативный метод..." -ForegroundColor Yellow
    $shell = New-Object -ComObject Shell.Application
    $zip = $shell.Namespace($BackupFile)
    $dest = $shell.Namespace($tempDir)
    $dest.CopyHere($zip.Items(), 16)
    Start-Sleep -Seconds 1
    Write-Host "Архив извлечён (альтернативный метод)" -ForegroundColor Green
}

# Поиск SQL файла
$sqlFiles = Get-ChildItem $tempDir -Recurse -Filter "*.sql" -ErrorAction SilentlyContinue

if (-not $sqlFiles) {
    Write-Host "SQL файл не найден в архиве!" -ForegroundColor Red
    Write-Host "Содержимое архива:" -ForegroundColor Yellow
    Get-ChildItem $tempDir -Recurse | Select-Object FullName
    throw "SQL файл не найден"
}

Write-Host "Найден SQL файл: $($sqlFiles[0].Name)" -ForegroundColor Gray

# Восстановление БД.
# Флаг -RestoreDB необязателен: если не указан -RestoreFiles, база восстанавливается всегда.
if ($RestoreDB -or (-not $RestoreFiles)) {
    Write-Host "Восстановление базы данных: $($global:Config.DB_NAME)" -ForegroundColor Yellow

    $dbHost = $global:Config.DB_HOST
    $dbPort = $global:Config.DB_PORT
    $dbUser = $global:Config.DB_USER
    $dbName = $global:Config.DB_NAME
    $sqlFile = $sqlFiles[0].FullName

    # Поиск mysql (предпочитаем MySQL 8.0, не MariaDB)
    $mysqlExe = $null

    if (Test-Path "C:\OSPanel") {
        $mysqlExe = Get-ChildItem "C:\OSPanel\modules" -Directory -Recurse -Depth 3 -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -match "MySQL" -and $_.Name -notmatch "MariaDB" } |
            ForEach-Object {
                $exe = Join-Path $_.FullName "bin\mysql.exe"
                if (Test-Path $exe) { $exe }
            } | Select-Object -First 1
    }

    if (-not $mysqlExe) {
        $cmd = Get-Command mysql -ErrorAction SilentlyContinue
        if ($cmd) { $mysqlExe = $cmd.Source }
    }

    if (-not $mysqlExe) {
        if (Test-Path "C:\OSPanel") {
            $mysqlExe = Get-ChildItem "C:\OSPanel\modules" -Directory -Recurse -Depth 3 -ErrorAction SilentlyContinue |
                Where-Object { $_.Name -match "mysql|mariadb|database" } |
                ForEach-Object {
                    $exe = Join-Path $_.FullName "bin\mysql.exe"
                    if (Test-Path $exe) { $exe }
                } | Select-Object -First 1
        }
    }

    if (-not $mysqlExe) {
        throw "mysql.exe не найден. Укажите путь в PATH или установите MySQL клиент."
    }

    Write-Host "Используется: $mysqlExe" -ForegroundColor Gray
    Write-Host "Выполняется: $dbName < $($sqlFiles[0].Name)" -ForegroundColor Gray

    $env:MYSQL_PWD = $global:Config.DB_PASSWORD

    try {
        $result = Get-Content $sqlFile -Raw -Encoding UTF8 | & $mysqlExe --host=$dbHost --port=$dbPort --user=$dbUser --default-character-set=utf8mb4 $dbName 2>&1
        $exitCode = $LASTEXITCODE

        if ($result) {
            Write-Host "Вывод MySQL: $result" -ForegroundColor Gray
        }

        if ($exitCode -ne 0) {
            throw "Ошибка восстановления MySQL (код: $exitCode)"
        }

        Write-Host "База данных восстановлена!" -ForegroundColor Green
    }
    finally {
        Remove-Item Env:\MYSQL_PWD -ErrorAction SilentlyContinue
    }
}

# Восстановление файлов
if ($RestoreFiles) {
    $projectDir = Join-Path $tempDir "project_files"
    if (Test-Path $projectDir) {
        Write-Host "Восстановление файлов в: $($global:Config.PROJECT_FILES)" -ForegroundColor Yellow
        robocopy $projectDir $global:Config.PROJECT_FILES /MIR /NFL /NDL /NJH /NJS | Out-Null
        Write-Host "Файлы восстановлены!" -ForegroundColor Green
    } else {
        Write-Host "Папка project_files не найдена в архиве" -ForegroundColor Yellow
    }
}

# Очистка временных файлов (расшифрованный архив и папка извлечения)
Start-Sleep -Seconds 2
Remove-RestoreTemp

Write-Host "Восстановление завершено!" -ForegroundColor Green
