# Downloads TinyASR WebAssembly engine and quantized EN/FA/VAD/tinylid assets
# into engine\assets\ (~72 MB total). Equivalent to scripts/download-models.sh.

$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path -Parent $PSScriptRoot
$AssetsDir  = Join-Path $ProjectDir "engine\assets"
$BaseUrl    = "https://raw.githubusercontent.com/dkaraush/tinyasr/main"

New-Item -ItemType Directory -Force -Path $AssetsDir | Out-Null

function Get-AssetIfMissing {
    param(
        [string]$FileName,
        [string]$RemotePath
    )
    $Dest = Join-Path $AssetsDir $FileName
    if (Test-Path $Dest) {
        Write-Host "[OK] $FileName already present"
        return
    }
    $Url  = "$BaseUrl/$RemotePath"
    $Part = "$Dest.part"
    Write-Host "[DL] Downloading $FileName..."
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $Url -OutFile $Part -UseBasicParsing
        Move-Item -Force -Path $Part -Destination $Dest
    } catch {
        if (Test-Path $Part) { Remove-Item -Force $Part }
        throw "Failed to download $FileName from $Url : $($_.Exception.Message)"
    }
}

Get-AssetIfMissing -FileName "tinyasr-relaxed.wasm" -RemotePath "web/tinyasr-relaxed.wasm"
Get-AssetIfMissing -FileName "silero_vad.onnx.gz"   -RemotePath "models/silero_vad.onnx.gz"
Get-AssetIfMissing -FileName "tinylid.bin.gz"       -RemotePath "models/tinylid.bin.gz"
Get-AssetIfMissing -FileName "en-ru-uk.tzf.gz"      -RemotePath "models/en-ru-uk.tzf.gz"
Get-AssetIfMissing -FileName "fa.tzf.gz"            -RemotePath "models/fa.tzf.gz"

Write-Host ""
Write-Host "Done! Assets ready in $AssetsDir"
Get-ChildItem -Path $AssetsDir | Select-Object Name, @{Name="SizeMB";Expression={[math]::Round($_.Length / 1MB, 2)}} | Format-Table -AutoSize
