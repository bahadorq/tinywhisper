# Only exercise a disposable Windows runner, never a developer's installation.
param([string]$Baseline)
$ErrorActionPreference = "Stop"
if ($env:GITHUB_ACTIONS -ne "true" -or $env:RUNNER_ENVIRONMENT -ne "github-hosted") {
    throw "Requires a clean GitHub-hosted Windows VM"
}
$dir = Join-Path $env:RUNNER_TEMP "TinyWhisper Install Test"
$setup = (Resolve-Path "build\TinyWhisper-Setup.exe").Path
$root = (Resolve-Path "windows\dist\TinyWhisper").Path
$runKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
function Read-Startup {
    (Get-ItemProperty -Path $runKey -Name TinyWhisper -ErrorAction SilentlyContinue).TinyWhisper
}
if ((Test-Path $dir) -or (Read-Startup)) { throw "Dirty runner" }
function Invoke-Checked($file, $arguments) {
    $p = Start-Process -FilePath $file -ArgumentList $arguments -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "$file failed with $($p.ExitCode)" }
}
function Install-Candidate($file, $extra = "") {
    Write-Host "Testing $file $extra"
    Invoke-Checked $file "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=`"$dir`" $extra"
}
function Assert-Startup($enabled) {
    $value = Read-Startup
    Write-Host "Expected startup enabled=$enabled, actual command [$value]"
    if ($enabled) {
        if ($value -ne ('"' + $dir + '\TinyWhisper.exe"')) { throw "Unexpected startup command $value" }
    } elseif ($null -ne $value) { throw "Unexpected startup entry $value" }
}
function Test-Payload {
    foreach ($name in @("TinyWhisper.exe","node.exe","tinywhisper.ico","engine\worker.mjs","HOW-TO-USE.txt",
        "LICENSE","NOTICE","THIRD_PARTY.md","licenses\inventory.json","licenses\Node.txt","licenses\Python.txt",
        "licenses\TinyASR.txt","licenses\Silero-VAD.txt","licenses\Whisper.txt","licenses\PortAudio.txt",
        "licenses\pystray\COPYING.LGPL","licenses\pystray\COPYING")) {
        if (!(Test-Path "$dir\$name" -PathType Leaf)) { throw "Missing $name" }
    }
    foreach ($source in Get-ChildItem $root -Recurse -File) {
        $rel = [IO.Path]::GetRelativePath($root, $source.FullName)
        if ((Get-FileHash -LiteralPath $source.FullName).Hash -ne (Get-FileHash -LiteralPath "$dir\$rel").Hash) {
            throw "Payload mismatch $rel"
        }
    }
    $audio = @(Get-ChildItem "$dir\_internal\_sounddevice_data\portaudio-binaries" -Filter "libportaudio*")
    if ($audio.Count -ne 1 -or $audio[0].Name -ne "libportaudio64bit.dll") { throw "Unexpected audio libraries" }
    $savedPath = $env:Path
    try {
        $env:Path = "$env:WINDIR\System32;$env:WINDIR"
        Invoke-Checked "$dir\TinyWhisper.exe" "--self-test"
    } finally { $env:Path = $savedPath }
}
function Uninstall-Candidate {
    Invoke-Checked "$dir\unins000.exe" "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART"
    Assert-Startup $false
    if (Test-Path "$dir\TinyWhisper.exe") { throw "Executable left behind" }
    if (Get-Process TinyWhisper,node -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$dir\*" -or $_.Path -like "$root\*" }) {
        throw "Orphaned process"
    }
}
Invoke-Checked "$root\TinyWhisper.exe" "--self-test"
Install-Candidate $setup
Assert-Startup $false
Test-Payload
Test-Payload
Uninstall-Candidate
Write-Host "Clean install, bundled runtime restart and uninstall passed"
if ($Baseline) {
    if ((Get-FileHash $Baseline).Hash -ne "4c4b3604fd25dc5f8890d02f87feece2c7fba704d6cfbd0c6aa7757a2ec00f25") {
        throw "Wrong beta.1 installer"
    }
} else { $Baseline = $setup }
Install-Candidate $Baseline "/TASKS=startup"
Assert-Startup $true
Install-Candidate $setup
Assert-Startup $true
Test-Payload
# Simulate switching startup off inside the app, after the installer remembered ON.
Remove-ItemProperty -Path $runKey -Name TinyWhisper
Install-Candidate $setup
Assert-Startup $false
Test-Payload
Install-Candidate $setup "/TASKS=startup"
Assert-Startup $true
Uninstall-Candidate
Write-Host "Upgrade, startup preference and uninstall cleanup passed"
