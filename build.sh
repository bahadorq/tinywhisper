#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_NAME="TinyWhisper"
BUILD_APP="$PROJECT_DIR/build/${APP_NAME}.app"
INSTALL_APP="/Applications/${APP_NAME}.app"

rm -rf "$BUILD_APP"
mkdir -p "$BUILD_APP/Contents/MacOS" "$BUILD_APP/Contents/Resources/engine"

if [[ ! -f "$PROJECT_DIR/engine/assets/tinyasr-relaxed.wasm" ]] || \
   [[ ! -f "$PROJECT_DIR/engine/assets/en-ru-uk.tzf.gz" ]] || \
   [[ ! -f "$PROJECT_DIR/engine/assets/fa.tzf.gz" ]] || \
   [[ ! -f "$PROJECT_DIR/engine/assets/silero_vad.onnx.gz" ]] || \
   [[ ! -f "$PROJECT_DIR/engine/assets/tinylid.bin.gz" ]]; then
  echo "Downloading TinyASR engine and models..."
  "$PROJECT_DIR/scripts/download-models.sh"
fi

swiftc -O -swift-version 5 \
  -framework AppKit \
  -framework AVFoundation \
  -framework Carbon \
  -framework CoreGraphics \
  -framework IOKit \
  -framework ServiceManagement \
  "$PROJECT_DIR/src/AudioRecorder.swift" \
  "$PROJECT_DIR/src/EngineClient.swift" \
  "$PROJECT_DIR/src/F5KeyListener.swift" \
  "$PROJECT_DIR/src/HUDPanel.swift" \
  "$PROJECT_DIR/src/SettingsWindow.swift" \
  "$PROJECT_DIR/src/TextInjector.swift" \
  "$PROJECT_DIR/src/main.swift" \
  -o "$BUILD_APP/Contents/MacOS/$APP_NAME"

# Copy engine worker & assets into app bundle
cp -R "$PROJECT_DIR/engine/"* "$BUILD_APP/Contents/Resources/engine/"

cat << 'PLIST' > "$BUILD_APP/Contents/Info.plist"
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key>
    <string>en</string>
    <key>CFBundleExecutable</key>
    <string>TinyWhisper</string>
    <key>CFBundleIdentifier</key>
    <string>com.tinywhisper.app</string>
    <key>CFBundleInfoDictionaryVersion</key>
    <string>6.0</string>
    <key>CFBundleName</key>
    <string>TinyWhisper</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0.0</string>
    <key>CFBundleVersion</key>
    <string>1</string>
    <key>LSMinimumSystemVersion</key>
    <string>13.0</string>
    <key>LSUIElement</key>
    <true/>
    <key>NSHighResolutionCapable</key>
    <true/>
    <key>NSMicrophoneUsageDescription</key>
    <string>TinyWhisper needs microphone access to transcribe your speech locally on-device with TinyASR.</string>
</dict>
</plist>
PLIST

codesign --force --deep --sign - "$BUILD_APP"

if [[ "${1:-}" == "--install" ]]; then
  pkill -x "$APP_NAME" 2>/dev/null || true
  rm -rf "$INSTALL_APP"
  cp -R "$BUILD_APP" "$INSTALL_APP"
  echo "Installed to $INSTALL_APP"
fi

echo "Built $BUILD_APP"
