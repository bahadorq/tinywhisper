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
if ($nodeVer -ne 'v22.24.0' -or (& $NodeExe -p "process.arch") -ne 'x64') {
    throw "Use Node.js 22.24.0 x64 for release builds"
}
& $PythonExe -c "import sys,platform; assert sys.version_info[:3] == (3,12,10) and platform.machine() == 'AMD64'"
if ($LASTEXITCODE -ne 0) { throw "Use Python 3.12.10 x64 for release builds" }
& $NodeExe (Join-Path $ProjectDir "scripts\models.mjs") verify
if ($LASTEXITCODE -ne 0) { throw "Offline models missing or corrupt" }

Write-Host "[1/4] Installing locked dependencies..."
& $PythonExe -m pip install --only-binary=:all: --require-hashes -r (Join-Path $WinDir "build-requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Dependency install failed" }
& $PythonExe -m pip check
if ($LASTEXITCODE -ne 0) { throw "Dependency check failed" }
Write-Host "[2/4] Generating Windows icon..."
& $PythonExe (Join-Path $WinDir "make_icon.py") $IconPath
if ($LASTEXITCODE -ne 0) { throw "Icon generation failed" }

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
& $NodeExe (Join-Path $ProjectDir "scripts\models.mjs") stage $DistAssetsDir
if ($LASTEXITCODE -ne 0) { throw "Model staging failed" }

$audio = Join-Path $DistAppDir "_internal\_sounddevice_data\portaudio-binaries"
if (-not (Test-Path "$audio\libportaudio64bit.dll")) { throw "Missing x64 PortAudio" }
Get-ChildItem $audio -File -Filter "libportaudio*" |
    Where-Object Name -ne "libportaudio64bit.dll" | Remove-Item
Copy-Item (Join-Path $WinDir "HOW-TO-USE.txt") $DistAppDir
& $PythonExe (Join-Path $WinDir "collect_licenses.py") --dist $DistAppDir --node $NodeExe
if ($LASTEXITCODE -ne 0) { throw "License collection failed" }
Write-Host "Built self-contained app bundle at $DistAppDir"
