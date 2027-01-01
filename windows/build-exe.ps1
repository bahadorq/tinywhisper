# Build a self-contained Windows dist\TinyWhisper\ folder via PyInstaller,
# bundling portable node.exe and offline TinyASR models so end users need
# zero Python or Node.js installation.

param(
    [string]$PythonExe = "",
    [string]$NodeExe = ""
)

$ErrorActionPreference = "Stop"

$WinDir     = $PSScriptRoot
$ProjectDir = Split-Path -Parent $WinDir
$DistAppDir = Join-Path $WinDir "dist\TinyWhisper"
$IconPath   = Join-Path $WinDir "assets\tinywhisper.ico"

if (-not $PythonExe) {
    $venvPy = Join-Path $WinDir ".venv\Scripts\python.exe"
    if (Test-Path $venvPy) {
        $PythonExe = $venvPy
    } else {
        $PythonExe = (Get-Command python -ErrorAction Stop).Source
    }
}

if (-not $NodeExe) {
    $NodeExe = (Get-Command node -ErrorAction Stop).Source
}

$nodeVer = (& $NodeExe -v).Trim()
if ($nodeVer -notmatch '^v(\d+)\.' -or [int]$Matches[1] -lt 20) {
    throw "Node.js 20+ is required for tinyasr-relaxed.wasm (found $nodeVer at $NodeExe)"
}

foreach ($asset in @("tinyasr-relaxed.wasm", "silero_vad.onnx.gz", "tinylid.bin.gz", "en-ru-uk.tzf.gz", "fa.tzf.gz")) {
    $p = Join-Path $ProjectDir "engine\assets\$asset"
    if (-not (Test-Path $p)) {
        throw "Missing $p - run scripts\download-models.ps1 first."
    }
}

Write-Host "[1/4] Generating Windows icon..." -ForegroundColor Cyan
& $PythonExe (Join-Path $WinDir "make_icon.py") $IconPath

Write-Host "[2/4] Ensuring PyInstaller is installed..." -ForegroundColor Cyan
& $PythonExe -m pip install --quiet pyinstaller

Write-Host "[3/4] Building TinyWhisper.exe with PyInstaller..." -ForegroundColor Cyan
if (Test-Path $DistAppDir) { Remove-Item -Recurse -Force $DistAppDir }

Push-Location $WinDir
try {
    & $PythonExe -m PyInstaller `
        --noconfirm `
        --clean `
        --onedir `
        --windowed `
        --name "TinyWhisper" `
        --icon "$IconPath" `
        --collect-all "sounddevice" `
        --collect-all "_sounddevice_data" `
        --hidden-import "comtypes.gen" `
        --hidden-import "comtypes.automation" `
        --hidden-import "comtypes.typeinfo" `
        --hidden-import "pystray._win32" `
        --hidden-import "PIL._tkinter_finder" `
        "app.py"
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller exited with code $LASTEXITCODE"
    }
} finally {
    Pop-Location
}

Write-Host "[4/4] Bundling portable Node.js ($nodeVer), icon, and offline speech models..." -ForegroundColor Cyan
Copy-Item -Force $IconPath (Join-Path $DistAppDir "tinywhisper.ico")
Copy-Item -Force $NodeExe (Join-Path $DistAppDir "node.exe")

$DistEngineDir = Join-Path $DistAppDir "engine"
$DistAssetsDir = Join-Path $DistEngineDir "assets"
New-Item -ItemType Directory -Force -Path $DistAssetsDir | Out-Null
Copy-Item -Force (Join-Path $ProjectDir "engine\worker.mjs") $DistEngineDir
Copy-Item -Force (Join-Path $ProjectDir "engine\assets\*.wasm") $DistAssetsDir
Copy-Item -Force (Join-Path $ProjectDir "engine\assets\*.gz") $DistAssetsDir

Write-Host ""
Write-Host "Built self-contained app bundle at: $DistAppDir" -ForegroundColor Green
