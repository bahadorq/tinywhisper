param(
    [switch]$Debug
)

$ErrorActionPreference = "Stop"

$WinDir  = $PSScriptRoot
$VenvPy  = Join-Path $WinDir ".venv\Scripts\python.exe"
$VenvPyw = Join-Path $WinDir ".venv\Scripts\pythonw.exe"
$AppFile = Join-Path $WinDir "app.py"

if (-not (Test-Path $VenvPy)) {
    Write-Host "Virtual environment not found. Running setup.ps1 first..." -ForegroundColor Yellow
    & (Join-Path $WinDir "setup.ps1")
}

if ($Debug) {
    & $VenvPy $AppFile --debug
} else {
    Start-Process -FilePath $VenvPyw -ArgumentList "`"$AppFile`"" -WorkingDirectory $WinDir
}
