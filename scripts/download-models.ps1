param([string]$NodeExe = "node")
$ErrorActionPreference = "Stop"
& $NodeExe (Join-Path $PSScriptRoot "models.mjs") download
if ($LASTEXITCODE -ne 0) { throw "Offline model verification failed" }
