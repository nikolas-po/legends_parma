# Ядро системы резервного копирования "Легенды Пармы" (Windows)

param()

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ConfigDir = Join-Path (Split-Path -Parent $ScriptDir) "config"

# Загрузка конфигурации
function Load-BackupConfig {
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
    
    if ($config.Count -eq 0) {
        throw "Конфиг пустой: $configPath"
    }
    
    $secretsPath = Join-Path $ConfigDir "secrets.conf"
    
    if (-not (Test-Path $secretsPath)) {
        throw "Файл секретов не найден: $secretsPath`nВыполните: Copy-Item secrets.conf.example secrets.conf`nЗатем заполните пароли в secrets.conf"
    }
    
    Get-Content $secretsPath -Encoding UTF8 | ForEach-Object {
        if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
            $key = $matches[1].Trim()
            $value = $matches[2].Trim().Trim('"')
            $value = [Environment]::ExpandEnvironmentVariables($value)
            $config[$key] = $value
        }
    }
    
    # Проверка обязательных параметров
    $required = @("BACKUP_ROOT", "DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD")
    foreach ($param in $required) {
        $val = $config[$param]
        if ([string]::IsNullOrWhiteSpace($val)) {
            Write-Host "ОШИБКА: Параметр $param пустой!" -ForegroundColor Red
            Write-Host "Откройте secrets.conf и заполните пароли" -ForegroundColor Yellow
            throw "Пустой обязательный параметр: $param"
        }
    }
    
    # Создание каталогов
    @("daily", "weekly", "monthly", "logs") | ForEach-Object {
        $dir = Join-Path $config.BACKUP_ROOT $_
        if (-not (Test-Path $dir)) {
            New-Item -ItemType Directory -Path $dir -Force | Out-Null
        }
    }
    
    return $config
}

# Логирование
function Write-BackupLog {
    param([string]$Level, [string]$Message)
    
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $logLine = "[$timestamp] [$Level] $Message"
    
    # Запись в файл (если Config загружен)
    if ($global:Config -and $global:Config.BACKUP_ROOT) {
        $logFile = Join-Path $global:Config.BACKUP_ROOT "logs\backup.log"
        Add-Content -Path $logFile -Value $logLine -Encoding UTF8
    }
    
    if ($Level -eq "ERROR") {
        Write-Host $logLine -ForegroundColor Red
    } elseif ($Level -eq "WARN") {
        Write-Host $logLine -ForegroundColor Yellow
    } else {
        Write-Host $logLine
    }
}

# Поиск mysqldump
function Find-MySQLDump {
    # Если путь задан в конфиге
    $configPath = $global:Config.MYSQLDUMP_PATH
    if (-not [string]::IsNullOrWhiteSpace($configPath) -and (Test-Path $configPath)) {
        return $configPath
    }
    
    # Если mysqldump в PATH
    $inPath = Get-Command mysqldump -ErrorAction SilentlyContinue
    if ($inPath) {
        return $inPath.Source
    }
    
    # Автопоиск в типовых местах
    $searchPaths = @(
        "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe",
        "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysqldump.exe",
        "C:\Program Files\MySQL\MySQL Server 5.7\bin\mysqldump.exe",
        "C:\Program Files (x86)\MySQL\MySQL Server 8.0\bin\mysqldump.exe",
        "C:\xampp\mysql\bin\mysqldump.exe",
        "C:\wamp64\bin\mysql\mysql8.0.31\bin\mysqldump.exe",
        "C:\mariadb\bin\mysqldump.exe"
    )
    
    # Поиск в OpenServer (все варианты)
    if (Test-Path "C:\OSPanel") {
        Get-ChildItem "C:\OSPanel\modules" -Directory -Recurse -Depth 3 -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "mysql|mariadb|database" } | ForEach-Object {
            $dump = Join-Path $_.FullName "bin\mysqldump.exe"
            if (Test-Path $dump) {
                $searchPaths = @($dump) + $searchPaths
            }
        }
    }
    
    foreach ($path in $searchPaths) {
        if (Test-Path $path) {
            Write-BackupLog "INFO" "mysqldump найден: $path"
            return $path
        }
    }
    
    return $null
}

# Дамп базы данных
function Backup-Database {
    param([string]$TargetDir)
    
    $dumpFile = Join-Path $TargetDir "$($global:Config.DB_NAME).sql"
    Write-BackupLog "INFO" "Дамп БД: $($global:Config.DB_NAME)"
    
    # Поиск mysqldump
    $mysqldumpExe = Find-MySQLDump
    if (-not $mysqldumpExe) {
        throw "mysqldump не найден. Укажите путь в backup.conf: MYSQLDUMP_PATH=C:\path\to\mysqldump.exe"
    }
    
    $env:MYSQL_PWD = $global:Config.DB_PASSWORD
    
    # Выносим параметры в переменные (PowerShell 5.1 не парсит $hash.property в строках)
    $dbHost = $global:Config.DB_HOST
    $dbPort = $global:Config.DB_PORT
    $dbUser = $global:Config.DB_USER
    $dbName = $global:Config.DB_NAME
    
    try {
        $errorOutput = ""
        & $mysqldumpExe `
            --host=$dbHost `
            --port=$dbPort `
            --user=$dbUser `
            --single-transaction `
            --routines `
            --triggers `
            --events `
            --default-character-set=utf8mb4 `
            --result-file=$dumpFile `
            $dbName 2>&1 | ForEach-Object {
                $errorOutput += "$_`n"
                Write-Host "$_" -ForegroundColor Yellow
            }
        
        if ($LASTEXITCODE -ne 0) {
            throw "mysqldump ошибка (код $LASTEXITCODE): $errorOutput"
        }
        
        if (-not (Test-Path $dumpFile) -or (Get-Item $dumpFile).Length -eq 0) {
            throw "Файл дампа пуст или не создан. Проверьте лог выше."
        }
        
        $size = (Get-Item $dumpFile).Length
        $sizeStr = if ($size -gt 1MB) { "$([math]::Round($size/1MB, 1)) МБ" } else { "$([math]::Round($size/1KB, 1)) КБ" }
        Write-BackupLog "INFO" "Дамп создан: $sizeStr"
    } finally {
        Remove-Item Env:\MYSQL_PWD -ErrorAction SilentlyContinue
    }
}

# Копирование файлов проекта
function Backup-ProjectFiles {
    param([string]$TargetDir)
    
    $projectDir = Join-Path $TargetDir "project_files"
    Write-BackupLog "INFO" "Копирование файлов: $($global:Config.PROJECT_FILES)"
    
    if (-not (Test-Path $global:Config.PROJECT_FILES)) {
        throw "Каталог проекта не найден: $($global:Config.PROJECT_FILES)"
    }
    
    New-Item -ItemType Directory -Path $projectDir -Force | Out-Null
    
    # Исключаем папки: venv, build, release, dist, __pycache__, data, .git, node_modules, .pytest_cache
    # Исключаем файлы: *.pyc, *.log, .env, *.exe (сборки)
    $excludeDirs = "/XD venv .venv build release dist __pycache__ .pytest_cache data .git node_modules"
    $excludeFiles = "/XF *.pyc *.log .env *.exe *.dll *.spec"
    robocopy $global:Config.PROJECT_FILES $projectDir /MIR $excludeDirs $excludeFiles /NFL /NDL /NJH /NJS | Out-Null
    
    Write-BackupLog "INFO" "Файлы скопированы (исключены venv, build, dist, release и др.)"
}

# Копирование конфигурации Windows
function Backup-SystemConfig {
    param([string]$TargetDir)
    
    $configDir = Join-Path $TargetDir "system_config"
    Write-BackupLog "INFO" "Копирование системной конфигурации"
    
    New-Item -ItemType Directory -Path $configDir -Force | Out-Null
    
    $paths = @(
        "$env:SystemRoot\System32\drivers\etc\hosts",
        "$env:SystemRoot\System32\drivers\etc\services",
        "$env:APPDATA\LegendsParma\.env"
    )
    
    foreach ($path in $paths) {
        if (Test-Path $path) {
            Copy-Item $path $configDir -Force -ErrorAction SilentlyContinue
        }
    }
    
    Get-ItemProperty HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\* |
        Select-Object DisplayName, DisplayVersion, Publisher |
        Export-Csv (Join-Path $configDir "installed_software.csv") -NoTypeInformation -Encoding UTF8
    
    Write-BackupLog "INFO" "Системная конфигурация скопирована"
}

# Архивация ZIP
function Create-ZipArchive {
    param([string]$SourceDir, [string]$ArchivePath)
    
    Write-BackupLog "INFO" "Архивация: $(Split-Path -Leaf $ArchivePath)"
    
    if (Test-Path $ArchivePath) { Remove-Item $ArchivePath -Force }
    Compress-Archive -Path $SourceDir -DestinationPath $ArchivePath -CompressionLevel Optimal -Force
    
    if (-not (Test-Path $ArchivePath)) {
        throw "Ошибка создания ZIP-архива"
    }
    
    $size = (Get-Item $ArchivePath).Length
    $sizeStr = if ($size -gt 1MB) { "$([math]::Round($size/1MB, 1)) МБ" } else { "$([math]::Round($size/1KB, 1)) КБ" }
    Write-BackupLog "INFO" "Архив создан: $sizeStr"
}

# Загрузка бэкапа в облако
function Upload-ToCloud {
    param([string]$FilePath, [string]$BackupType)
    
    $cloudStorage = $global:Config.CLOUD_STORAGE
    if ([string]::IsNullOrWhiteSpace($cloudStorage)) {
        Write-BackupLog "INFO" "CLOUD_STORAGE не задан - бэкап только локально"
        return
    }
    
    $fileName = Split-Path -Leaf $FilePath
    Write-BackupLog "INFO" "Загрузка в облако: $fileName -> $cloudStorage"
    
    if ($cloudStorage -match "^(gdrive|drive|google):") {
        if (-not (Get-Command rclone -ErrorAction SilentlyContinue)) {
            Write-BackupLog "WARN" "rclone не установлен. Скачайте: https://rclone.org/downloads/"
            return
        }
        
        $remotePath = "$cloudStorage/$BackupType"
        try {
            & rclone copy $FilePath $remotePath 2>&1 | Out-Null
            if ($LASTEXITCODE -eq 0) {
                Write-BackupLog "INFO" "Бэкап загружен в Google Drive"
            } else {
                Write-BackupLog "ERROR" "rclone ошибка: $LASTEXITCODE"
            }
        } catch {
            Write-BackupLog "ERROR" "Ошибка загрузки в Google Drive: $($_.Exception.Message)"
        }
    } elseif ($cloudStorage -match "^\\\\") {
        $remoteDir = Join-Path $cloudStorage $BackupType
        if (-not (Test-Path $remoteDir)) {
            New-Item -ItemType Directory -Path $remoteDir -Force -ErrorAction SilentlyContinue | Out-Null
        }
        $destFile = Join-Path $remoteDir $fileName
        try {
            Copy-Item $FilePath $destFile -Force
            Write-BackupLog "INFO" "Бэкап скопирован на сетевой диск"
        } catch {
            Write-BackupLog "ERROR" "Ошибка копирования: $($_.Exception.Message)"
        }
    } else {
        $localDir = Join-Path $cloudStorage $BackupType
        if (-not (Test-Path $localDir)) {
            New-Item -ItemType Directory -Path $localDir -Force | Out-Null
        }
        $destFile = Join-Path $localDir $fileName
        try {
            Copy-Item $FilePath $destFile -Force
            Write-BackupLog "INFO" "Бэкап скопирован в облачную папку: $destFile"
        } catch {
            Write-BackupLog "ERROR" "Ошибка копирования: $($_.Exception.Message)"
        }
    }
}

# Шифрование
function Encrypt-Backup {
    param([string]$InputFile)
    
    $password = $global:Config.GPG_PASSPHRASE
    $encryptionMethod = $global:Config.ENCRYPTION_METHOD
    
    # Если шифрование отключено
    if ($encryptionMethod -eq "none") {
        Write-BackupLog "INFO" "Шифрование отключено"
        return $InputFile
    }
    
    $encryptedFile = "$InputFile.encrypted"
    Write-BackupLog "INFO" "Шифрование: $(Split-Path -Leaf $InputFile)"
    
    if ([string]::IsNullOrWhiteSpace($password)) {
        Write-BackupLog "INFO" "Шифрование отключено (GPG_PASSPHRASE не задан)"
        return $InputFile
    }
    
    # AES-256 шифрование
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
    
    $inputStream = [System.IO.File]::OpenRead($InputFile)
    $outputStream = [System.IO.File]::Create($encryptedFile)
    $cryptoStream = [System.Security.Cryptography.CryptoStream]::new(
        $outputStream, $aes.CreateEncryptor(), [System.Security.Cryptography.CryptoStreamMode]::Write
    )
    
    $inputStream.CopyTo($cryptoStream)
    $cryptoStream.FlushFinalBlock()
    
    $inputStream.Close()
    $outputStream.Close()
    $cryptoStream.Close()
    
    Remove-Item $InputFile -Force
    $size = (Get-Item $encryptedFile).Length
    $sizeStr = if ($size -gt 1MB) { "$([math]::Round($size/1MB, 1)) МБ" } else { "$([math]::Round($size/1KB, 1)) КБ" }
    Write-BackupLog "INFO" "Зашифрованный файл: $sizeStr"
    
    return $encryptedFile
}

# Ротация старых бэкапов
function Rotate-Backups {
    param([string]$BackupType, [int]$KeepCount)
    
    $backupDir = Join-Path $global:Config.BACKUP_ROOT $BackupType
    Write-BackupLog "INFO" "Ротация $BackupType : храним $KeepCount файлов"
    
    if (-not (Test-Path $backupDir)) { return }
    
    $files = Get-ChildItem $backupDir -File | Sort-Object LastWriteTime
    if ($files.Count -le $KeepCount) {
        Write-BackupLog "INFO" "Файлов ($($files.Count)) <= лимита ($KeepCount)"
        return
    }
    
    $toDelete = $files.Count - $KeepCount
    $files | Select-Object -First $toDelete | ForEach-Object {
        Write-BackupLog "INFO" "Удаление: $($_.Name)"
        Remove-Item $_.FullName -Force
    }
    
    Write-BackupLog "INFO" "Удалено $toDelete старых файлов"
}

# Метрики
function Start-Metrics {
    param([string]$BackupType, [string]$BackupName)
    
    $global:Metrics = @{
        backup_name = $BackupName
        backup_type = $BackupType
        status = "running"
        start_time = [int][double]::Parse((Get-Date -UFormat %s))
        hostname = $env:COMPUTERNAME
    }
}

function Finish-Metrics {
    param([string]$Status, [string]$FilePath = "")
    
    # Защита от null Metrics
    if (-not $global:Metrics) {
        $global:Metrics = @{
            backup_type = "unknown"
            start_time = [int][double]::Parse((Get-Date -UFormat %s))
        }
    }
    
    $endTime = [int][double]::Parse((Get-Date -UFormat %s))
    $duration = $endTime - $global:Metrics.start_time
    $fileSize = 0
    
    if ($FilePath -and (Test-Path $FilePath)) {
        $fileSize = (Get-Item $FilePath).Length
    }
    
    $global:Metrics.status = $Status
    $global:Metrics.end_time = $endTime
    $global:Metrics.duration_seconds = $duration
    $global:Metrics.file_size_bytes = $fileSize
    $global:Metrics.file_size_human = if ($fileSize -gt 1MB) { "$([math]::Round($fileSize/1MB, 1)) MB" } else { "$([math]::Round($fileSize/1KB, 1)) KB" }
    $global:Metrics.timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    
    if ($global:Config -and $global:Config.BACKUP_ROOT) {
        $metricsFile = Join-Path $global:Config.BACKUP_ROOT "logs\metrics_$($global:Metrics.backup_type).json"
        $global:Metrics | ConvertTo-Json | Set-Content $metricsFile -Encoding UTF8
    }
    
    Write-BackupLog "INFO" "Метрики: $Status, $duration с, $($global:Metrics.file_size_human)"
}

# Уведомления (только Telegram)
function Send-Notification {
    param([string]$Status, [string]$Message)
    
    if (-not $global:Config) { return }
    
    $method = $global:Config.NOTIFY_METHOD
    if ([string]::IsNullOrWhiteSpace($method) -or $method -ne "telegram") {
        return
    }
    
    $token = $global:Config.TELEGRAM_BOT_TOKEN
    $chatId = $global:Config.TELEGRAM_CHAT_ID
    
    if ([string]::IsNullOrWhiteSpace($token) -or [string]::IsNullOrWhiteSpace($chatId)) {
        Write-BackupLog "WARN" "Telegram не настроен (проверьте secrets.conf)"
        return
    }
    
    $body = "Статус: $Status`nКомпьютер: $env:COMPUTERNAME`nВремя: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')`n`n$Message"
    
    try {
        $url = "https://api.telegram.org/bot$token/sendMessage"
        $payload = @{ chat_id = $chatId; text = $body } | ConvertTo-Json
        Invoke-RestMethod -Uri $url -Method Post -Body $payload -ContentType "application/json; charset=utf-8" -TimeoutSec 30
        Write-BackupLog "INFO" "Telegram-уведомление отправлено"
    } catch {
        Write-BackupLog "WARN" "Ошибка Telegram: $($_.Exception.Message)"
    }
}

$global:Config = $null
$global:Metrics = $null
