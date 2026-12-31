# TinyWhisper Windows One-Click Setup
# Automatically installs Node.js 20+ and Python 3.12 (via winget if missing),
# creates windows\.venv, installs Python dependencies, ensures TinyASR models
# exist (~72 MB; instant when pre-bundled), creates a Desktop shortcut, and
# launches TinyWhisper.

param(
    [switch]$NoAutoInstall,
    [switch]$NoShortcut,
    [switch]$NoLaunch
)

$ErrorActionPreference = "Stop"

$WinDir     = $PSScriptRoot
$ProjectDir = Split-Path -Parent $WinDir
$VenvDir    = Join-Path $WinDir ".venv"
$ReqFile    = Join-Path $WinDir "requirements.txt"
$DlScript   = Join-Path $ProjectDir "scripts\download-models.ps1"
$AssetsDir  = Join-Path $ProjectDir "engine\assets"

function Refresh-Path {
    $machine = [System.Environment]::GetEnvironmentVariable("Path", "Machine")
    $user    = [System.Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = ($machine, $user | Where-Object { $_ }) -join ";"
}

function Find-WorkingNode {
    $candidates = @()
    $cmd = Get-Command node -ErrorAction SilentlyContinue
    if ($cmd) { $candidates += $cmd.Source }
    $candidates += @(
        (Join-Path $env:ProgramFiles "nodejs\node.exe"),
        (Join-Path ${env:ProgramFiles(x86)} "nodejs\node.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\nodejs\node.exe")
    )
    foreach ($exe in $candidates) {
        if ($exe -and (Test-Path $exe)) {
            try {
                $ver = (& $exe -v 2>$null).Trim()
                if ($ver -match '^v(\d+)\.') {
                    $major = [int]$Matches[1]
                    if ($major -ge 20) {
                        return @{ Path = $exe; Version = $ver }
                    }
                }
            } catch {}
        }
    }
    return $null
}

function Find-WorkingPython {
    $attempts = @(
        @{ Exe = "py";     Args = @("-3.12") },
        @{ Exe = "py";     Args = @("-3") },
        @{ Exe = "python"; Args = @() }
    )
    foreach ($verName in @("Python313", "Python312", "Python311", "Python310")) {
        $p1 = Join-Path $env:LOCALAPPDATA "Programs\Python\$verName\python.exe"
        $p2 = Join-Path $env:ProgramFiles "$verName\python.exe"
        if (Test-Path $p1) { $attempts += @{ Exe = $p1; Args = @() } }
        if (Test-Path $p2) { $attempts += @{ Exe = $p2; Args = @() } }
    }
    foreach ($a in $attempts) {
        try {
            # Skip Microsoft Store stub that prints nothing / exits non-zero.
            $exePath = $a.Exe
            if (-not (Test-Path $exePath)) {
                $resolved = Get-Command $exePath -ErrorAction SilentlyContinue
                if (-not $resolved) { continue }
                $exePath = $resolved.Source
            }
            if ($exePath -like "*\Microsoft\WindowsApps\*") { continue }
            $out = (& $exePath @($a.Args) -c "import sys, tkinter; print(f'{sys.version_info[0]}.{sys.version_info[1]}')" 2>$null)
            if ($LASTEXITCODE -ne 0 -or -not $out) { continue }
            $ver = $out.Trim()
            $parts = $ver.Split('.')
            if ($parts.Count -ge 2 -and [int]$parts[0] -eq 3 -and [int]$parts[1] -ge 10) {
                return @{ Exe = $exePath; Args = $a.Args; Version = $ver }
            }
        } catch {}
    }
    return $null
}

function Install-WithWinget {
    param(
        [string]$PackageId,
        [string]$FriendlyName,
        [string]$FallbackUrl
    )
    $winget = Get-Command winget -ErrorAction SilentlyContinue
    if (-not $winget) {
        Write-Host ""
        Write-Host "Could not auto-install $FriendlyName because 'winget' is not available on this PC." -ForegroundColor Yellow
        Write-Host "Please download and install it from: $FallbackUrl" -ForegroundColor Cyan
        Write-Host "Then run Install-TinyWhisper again."
        try { Start-Process $FallbackUrl } catch {}
        return $false
    }
    Write-Host "  Installing $FriendlyName (this may take 1-2 minutes)..." -ForegroundColor Cyan
    & winget install -e --id $PackageId --scope user --accept-package-agreements --accept-source-agreements --silent
    if ($LASTEXITCODE -ne 0) {
        # Retry without --scope user (some installers prefer default/machine scope)
        & winget install -e --id $PackageId --accept-package-agreements --accept-source-agreements --silent
    }
    Refresh-Path
    return $true
}

function Has-AllAssets {
    $required = @(
        "tinyasr-relaxed.wasm",
        "silero_vad.onnx.gz",
        "tinylid.bin.gz",
        "en-ru-uk.tzf.gz",
        "fa.tzf.gz"
    )
    foreach ($f in $required) {
        if (-not (Test-Path (Join-Path $AssetsDir $f))) { return $false }
    }
    return $true
}

function Create-DesktopShortcut {
    try {
        $desktop = [Environment]::GetFolderPath("Desktop")
        $lnkPath = Join-Path $desktop "TinyWhisper.lnk"
        $pyw     = Join-Path $VenvDir "Scripts\pythonw.exe"
        $app     = Join-Path $WinDir "app.py"
        $wsh     = New-Object -ComObject WScript.Shell
        $sc      = $wsh.CreateShortcut($lnkPath)
        $sc.TargetPath       = $pyw
        $sc.Arguments        = "`"$app`" --show"
        $sc.WorkingDirectory = $WinDir
        $sc.Description      = "TinyWhisper - Offline English & Persian Dictation"
        $sc.Save()
        Write-Host "[OK] Created Desktop shortcut: TinyWhisper" -ForegroundColor Green
    } catch {
        Write-Host "[Note] Could not create Desktop shortcut automatically." -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "===============================================" -ForegroundColor Cyan
Write-Host "   TinyWhisper Setup for Windows (Easy Mode)   " -ForegroundColor Cyan
Write-Host "===============================================" -ForegroundColor Cyan
Write-Host ""

# Step 1: Node.js 20+ (required for WebAssembly Relaxed SIMD)
Write-Host "Step 1 of 4: Checking Node.js..." -ForegroundColor White
$node = Find-WorkingNode
if (-not $node -and -not $NoAutoInstall) {
    $ok = Install-WithWinget -PackageId "OpenJS.NodeJS.LTS" -FriendlyName "Node.js LTS" -FallbackUrl "https://nodejs.org/"
    if ($ok) { $node = Find-WorkingNode }
}
if (-not $node) {
    Write-Host "[ERROR] Node.js 20+ is needed to run the offline speech engine." -ForegroundColor Red
    Write-Host "Please install Node.js LTS from https://nodejs.org/ and run this setup again."
    exit 1
}
Write-Host "[OK] Node.js $($node.Version)" -ForegroundColor Green

# Step 2: Python 3.10+
Write-Host "Step 2 of 4: Checking Python..." -ForegroundColor White
$py = Find-WorkingPython
if (-not $py -and -not $NoAutoInstall) {
    $ok = Install-WithWinget -PackageId "Python.Python.3.12" -FriendlyName "Python 3.12" -FallbackUrl "https://www.python.org/downloads/windows/"
    if ($ok) { $py = Find-WorkingPython }
}
if (-not $py) {
    Write-Host "[ERROR] Python 3.10+ is needed to run TinyWhisper." -ForegroundColor Red
    Write-Host "Please install Python 3.12 from https://www.python.org/downloads/windows/"
    Write-Host "(Check the box 'Add python.exe to PATH' during install) and run this setup again."
    exit 1
}
Write-Host "[OK] Python $($py.Version)" -ForegroundColor Green

# Step 3: Isolated venv & packages
Write-Host "Step 3 of 4: Setting up TinyWhisper components..." -ForegroundColor White
$VenvPy  = Join-Path $VenvDir "Scripts\python.exe"
$VenvPyw = Join-Path $VenvDir "Scripts\pythonw.exe"
if (-not (Test-Path $VenvPy)) {
    & $py.Exe @($py.Args) -m venv $VenvDir
}
& $VenvPy -m pip install --upgrade pip --quiet
& $VenvPy -m pip install --no-warn-script-location --default-timeout=60 --retries 3 -r $ReqFile
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Could not install Python helper packages. Please check your internet connection." -ForegroundColor Red
    exit 1
}
Write-Host "[OK] Helper packages installed" -ForegroundColor Green

# Step 4: Speech models (instant if pre-bundled!)
Write-Host "Step 4 of 4: Checking offline speech models..." -ForegroundColor White
if (Has-AllAssets) {
    Write-Host "[OK] Offline English & Persian models are already included!" -ForegroundColor Green
} else {
    Write-Host "  Downloading offline speech models (~72 MB, one time only)..." -ForegroundColor Cyan
    & $DlScript
}

if (-not $NoShortcut) {
    Create-DesktopShortcut
}

Write-Host ""
Write-Host "===============================================" -ForegroundColor Green
Write-Host "   All done! TinyWhisper is ready to use.      " -ForegroundColor Green
Write-Host "===============================================" -ForegroundColor Green
Write-Host ""
Write-Host "How to dictate:"
Write-Host "  1. Click inside any app (WhatsApp, Word, browser, etc.)."
Write-Host "  2. Hold (or tap) the RIGHT CTRL key and speak English or Persian."
Write-Host "  3. Release (or tap again) - your text pastes automatically!"
Write-Host ""

if (-not $NoLaunch) {
    Write-Host "Starting TinyWhisper now..." -ForegroundColor Cyan
    $appFile = Join-Path $WinDir "app.py"
    $proc = Start-Process -FilePath $VenvPyw -ArgumentList "`"$appFile`" --show" -WorkingDirectory $WinDir -PassThru
    Start-Sleep -Seconds 2
    if ($proc.HasExited -and $proc.ExitCode -ne 0) {
        Write-Host ""
        Write-Host "[ERROR] TinyWhisper failed to start (exit code $($proc.ExitCode))." -ForegroundColor Red
        $logPath = Join-Path $env:LOCALAPPDATA "TinyWhisper\TinyWhisper.log"
        if (Test-Path $logPath) {
            Write-Host "Recent log output ($logPath):" -ForegroundColor Yellow
            Get-Content -Path $logPath -Tail 25
        }
        exit 1
    }
}
