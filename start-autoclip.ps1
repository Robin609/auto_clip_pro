$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot

$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
$env:LOG_LEVEL = "INFO"
$env:LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
$env:LOG_FILE = "backend.log"
$env:CUSTOM_OPENAI_BASE_URL = "https://api.deepseek.com"
$env:CUSTOM_OPENAI_MODEL = "deepseek-v4-flash"
$env:CUSTOM_OPENAI_API_KEY = ""
$env:CLIP_CONTEXT_PREROLL_SECONDS = "8"
$env:CLIP_CONTEXT_POSTROLL_SECONDS = "5"

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$celery = Join-Path $PSScriptRoot ".venv\Scripts\celery.exe"
$venvScripts = Join-Path $PSScriptRoot ".venv\Scripts"
$ffmpegTools = Join-Path $PSScriptRoot "tools\ffmpeg"
$env:Path = "$ffmpegTools;$venvScripts;$env:Path"

if (-not (Test-Path $python)) {
    python -m uv venv --python 3.11 .venv
    python -m uv pip install --python $python -r requirements.txt
    python -m uv pip install --python $python "openai>=1.0.0" "google-generativeai>=0.3.0" "dashscope>=1.10.0"
}

function Test-PythonImport {
    param([string]$ModuleName)

    & $python -c "import $ModuleName" *> $null
    return $LASTEXITCODE -eq 0
}

function Ensure-PythonPackage {
    param(
        [string]$ModuleName,
        [string[]]$PackageArgs
    )

    if (-not (Test-PythonImport $ModuleName)) {
        python -m uv pip install --python $python @PackageArgs
    }
}

Ensure-PythonPackage -ModuleName "pip" -PackageArgs @("pip")
Ensure-PythonPackage -ModuleName "pytz" -PackageArgs @("pytz")
Ensure-PythonPackage -ModuleName "whisper" -PackageArgs @("openai-whisper")

$installBcut = Join-Path $PSScriptRoot "scripts\install_bcut_asr.py"
if (-not (Test-PythonImport "bcut_asr") -and (Test-Path $installBcut)) {
    & $python $installBcut
}

$redisService = Get-Service Redis -ErrorAction SilentlyContinue
if ($redisService -and $redisService.Status -ne "Running") {
    Start-Service Redis
}

function Start-IfMissing {
    param(
        [string]$Name,
        [int]$Port,
        [string]$FilePath,
        [string[]]$ArgumentList,
        [string]$WorkingDirectory,
        [string]$OutFile,
        [string]$ErrFile
    )

    $listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($listener) {
        Write-Host "$Name already listening on port $Port"
        return
    }

    Set-Content -Path $OutFile -Value ""
    Set-Content -Path $ErrFile -Value ""
    Start-Process -FilePath $FilePath -ArgumentList $ArgumentList -WorkingDirectory $WorkingDirectory -RedirectStandardOutput $OutFile -RedirectStandardError $ErrFile -WindowStyle Hidden | Out-Null
    Write-Host "Started $Name"
}

Start-IfMissing `
    -Name "AutoClip backend" `
    -Port 8000 `
    -FilePath $python `
    -ArgumentList @("-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000") `
    -WorkingDirectory $PSScriptRoot `
    -OutFile (Join-Path $PSScriptRoot "autoclip-backend.log") `
    -ErrFile (Join-Path $PSScriptRoot "autoclip-backend.err.log")

$celeryRunning = Get-CimInstance Win32_Process |
    Where-Object { $_.CommandLine -like "*$PSScriptRoot*" -and $_.CommandLine -like "*celery*" }
if (-not $celeryRunning) {
    Set-Content -Path (Join-Path $PSScriptRoot "autoclip-celery.log") -Value ""
    Set-Content -Path (Join-Path $PSScriptRoot "autoclip-celery.err.log") -Value ""
    Start-Process -FilePath $celery -ArgumentList @("-A", "backend.core.celery_app", "worker", "--loglevel=info", "--pool=solo", "-Q", "processing,video,notification,upload,celery") -WorkingDirectory $PSScriptRoot -RedirectStandardOutput (Join-Path $PSScriptRoot "autoclip-celery.log") -RedirectStandardError (Join-Path $PSScriptRoot "autoclip-celery.err.log") -WindowStyle Hidden | Out-Null
    Write-Host "Started AutoClip Celery worker"
} else {
    Write-Host "AutoClip Celery worker already running"
}

Start-IfMissing `
    -Name "AutoClip frontend" `
    -Port 3000 `
    -FilePath "npm.cmd" `
    -ArgumentList @("run", "dev", "--", "--host", "127.0.0.1") `
    -WorkingDirectory (Join-Path $PSScriptRoot "frontend") `
    -OutFile (Join-Path $PSScriptRoot "autoclip-frontend.log") `
    -ErrFile (Join-Path $PSScriptRoot "autoclip-frontend.err.log")

Write-Host "AutoClip frontend: http://127.0.0.1:3000"
Write-Host "AutoClip backend docs: http://127.0.0.1:8000/docs"
