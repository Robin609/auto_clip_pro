$ErrorActionPreference = "Stop"

$root = (Resolve-Path $PSScriptRoot).Path

$processes = Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -and
    $_.CommandLine -like "*$root*" -and
    (
        $_.CommandLine -like "*uvicorn*backend.main*" -or
        $_.CommandLine -like "*celery*" -or
        $_.CommandLine -like "*vite*" -or
        $_.CommandLine -like "*npm*run*dev*"
    )
}

foreach ($process in $processes) {
    Stop-Process -Id $process.ProcessId -Force -ErrorAction SilentlyContinue
    Write-Host "Stopped PID $($process.ProcessId)"
}

if (-not $processes) {
    Write-Host "No AutoClip app processes found."
}
