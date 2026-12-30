#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
ASSETS_DIR="$PROJECT_DIR/engine/assets"
BASE_URL="https://raw.githubusercontent.com/dkaraush/tinyasr/main"

mkdir -p "$ASSETS_DIR"

download_if_missing() {
  local dest="$ASSETS_DIR/$1"
  local url="$BASE_URL/$2"
  if [[ -f "$dest" ]]; then
    echo "✓ $1 already present"
    return 0
  fi
  echo "↓ Downloading $1..."
  curl -fL --retry 3 --progress-bar -o "$dest.part" "$url"
  mv "$dest.part" "$dest"
}

download_if_missing "tinyasr-relaxed.wasm" "web/tinyasr-relaxed.wasm"
download_if_missing "silero_vad.onnx.gz"   "models/silero_vad.onnx.gz"
download_if_missing "tinylid.bin.gz"       "models/tinylid.bin.gz"
download_if_missing "en-ru-uk.tzf.gz"      "models/en-ru-uk.tzf.gz"
download_if_missing "fa.tzf.gz"            "models/fa.tzf.gz"

echo "Done! Assets ready in engine/assets/"
ls -lh "$ASSETS_DIR"
