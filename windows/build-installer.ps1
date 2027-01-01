# Builds TinyWhisper-Setup.exe (standard Windows Next -> Next -> Install -> Finish wizard)
# Output: build\TinyWhisper-Setup.exe

param(
    [string]$PythonExe = "",
    [string]$NodeExe = "",
    [string]$IsccExe = ""
)

$ErrorActionPreference = "Stop"

$WinDir     = $PSScriptRoot
$ProjectDir = Split-Path -Parent $WinDir
$IssFile    = Join-Path $WinDir "installer.iss"
$OutExe     = Join-Path $ProjectDir "build\TinyWhisper-Setup.exe"

& (Join-Path $WinDir "build-exe.ps1") -PythonExe $PythonExe -NodeExe $NodeExe

if (-not $IsccExe) {
    $candidates = @(
        (Get-Command ISCC.exe -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source),
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
    ) | Where-Object { $_ -and (Test-Path $_) }
    $IsccExe = $candidates | Select-Object -First 1
}

if (-not $IsccExe) {
    throw "Inno Setup 6 (ISCC.exe) not found. Install via: winget install JRSoftware.InnoSetup"
}

Write-Host ""
Write-Host "Compiling Windows installer with Inno Setup ($IsccExe)..." -ForegroundColor Cyan
& $IsccExe $IssFile | Tee-Object -Variable lines | Out-Host
if ($LASTEXITCODE -ne 0) {
    throw "ISCC.exe failed with exit code $LASTEXITCODE"
}

if (-not ($lines -match 'Compiler engine version: Inno Setup 6[.]7[.]1$')) {
    throw "Use Inno Setup 6.7.1 for release builds"
}
if (-not (Test-Path $OutExe)) {
    throw "Expected installer not found at $OutExe"
}

$sizeMB = [math]::Round((Get-Item $OutExe).Length / 1MB, 1)
Write-Host ""
Write-Host "Built Windows installer: $OutExe ($sizeMB MB)" -ForegroundColor Green
