#!/usr/bin/env bash
set -euo pipefail

# Builds a clean, pre-bundled Windows zip ready to send to a non-technical user.
# Output: build/TinyWhisper-Windows.zip (gitignored)

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
STAGE_ROOT="$PROJECT_DIR/build/windows-stage"
PKG_NAME="TinyWhisper-Windows"
STAGE_DIR="$STAGE_ROOT/$PKG_NAME"
OUT_ZIP="$PROJECT_DIR/build/${PKG_NAME}.zip"

for asset in tinyasr-relaxed.wasm silero_vad.onnx.gz tinylid.bin.gz en-ru-uk.tzf.gz fa.tzf.gz; do
  if [[ ! -f "$PROJECT_DIR/engine/assets/$asset" ]]; then
    echo "Missing engine/assets/$asset — run scripts/download-models.sh first." >&2
    exit 1
  fi
done

rm -rf "$STAGE_ROOT" "$OUT_ZIP"
mkdir -p "$STAGE_DIR/engine/assets" "$STAGE_DIR/windows" "$STAGE_DIR/scripts"

# Pre-bundled engine + models (~72 MB) so recipient needs ZERO GitHub downloads
cp "$PROJECT_DIR/engine/worker.mjs" "$STAGE_DIR/engine/"
cp "$PROJECT_DIR/engine/assets/"*.wasm "$PROJECT_DIR/engine/assets/"*.gz "$STAGE_DIR/engine/assets/"

# Fallback model downloader (in case an asset is ever removed)
cp "$PROJECT_DIR/scripts/download-models.ps1" "$STAGE_DIR/scripts/"

# Windows client files (exclude venv, pycache, tests, dev build script)
cp "$PROJECT_DIR/windows/"*.py \
   "$PROJECT_DIR/windows/"*.ps1 \
   "$PROJECT_DIR/windows/"*.bat \
   "$PROJECT_DIR/windows/requirements.txt" \
   "$PROJECT_DIR/windows/README.md" \
   "$PROJECT_DIR/windows/HOW-TO-USE.txt" \
   "$STAGE_DIR/windows/"

# Place super-obvious double-click installer and plain-language guide at zip ROOT
cp "$PROJECT_DIR/windows/HOW-TO-USE.txt" "$STAGE_DIR/HOW-TO-USE.txt"
cat << 'BAT' > "$STAGE_DIR/Install-TinyWhisper.bat"
@echo off
title TinyWhisper Setup
echo.
echo Starting TinyWhisper easy setup...
echo Please wait a moment while we check everything on your PC.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\setup.ps1"
if errorlevel 1 (
    echo.
    echo Something went wrong. Please take a screenshot of this window and send it over.
    echo.
    pause
)
BAT

# Keep Windows CRLF line endings for .bat and .txt files so Notepad renders them cleanly
python3 - <<PY
from pathlib import Path
root = Path(r"$STAGE_DIR")
for p in list(root.rglob("*.bat")) + list(root.rglob("*.txt")) + list(root.rglob("*.ps1")):
    text = p.read_text(encoding="utf-8")
    p.write_bytes(text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
PY

(cd "$STAGE_ROOT" && zip -r -q -9 "$OUT_ZIP" "$PKG_NAME")
rm -rf "$STAGE_ROOT"

echo "Built $OUT_ZIP"
ls -lh "$OUT_ZIP"
