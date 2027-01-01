# TinyWhisper for Windows

A native-feeling, 100% offline Windows 10/11 system tray dictation app that reuses the exact same **`engine/worker.mjs`** TinyASR WebAssembly + `tinylid` engine as macOS — with automatic **English / Persian (Farsi)** detection, Persian **ZWNJ (نیم‌فاصله)** preservation, hybrid tap-or-hold shortcuts, a non-activating floating pill HUD, and clipboard-safe `Ctrl+V` auto-paste.

No Visual Studio, Rust, or Electron build tools required.

---

## Prerequisites

- **Windows 10 or Windows 11** (64-bit)
- **Node.js 20+**: `winget install OpenJS.NodeJS.LTS`
- **Python 3.10+**: `winget install Python.Python.3.12` (with **Tcl/Tk / tkinter** enabled — included by default in the standard Windows installer)

---

## Quick Start

### Easiest (for non-technical users)
Build a pre-bundled zip on macOS/Linux (`./scripts/package-windows.sh` → `build/TinyWhisper-Windows.zip`, ~72 MB, all models included), send the zip, unzip it, and double-click **`Install-TinyWhisper.bat`**. Setup auto-installs Node.js/Python via `winget` if missing, installs dependencies, creates a **TinyWhisper** Desktop shortcut, and opens the app.

### From a git clone (PowerShell)

```powershell
powershell -ExecutionPolicy Bypass -File .\windows\setup.ps1
.\windows\TinyWhisper.bat
```

`setup.ps1`:
1. Verifies Node.js 20+ and Python 3.10+.
2. Creates an isolated virtual environment at `windows\.venv` and installs `sounddevice`, `numpy`, `pystray`, and `Pillow`.
3. Runs `scripts\download-models.ps1` to download the TinyASR WASM engine and quantized EN/FA/VAD/`tinylid` models (~72 MB) into `engine\assets\`.

To watch console logs while testing:

```powershell
powershell -ExecutionPolicy Bypass -File .\windows\run.ps1 -Debug
```

*(Optional)* To package a standalone `windows\dist\TinyWhisper\TinyWhisper.exe`:

```powershell
powershell -ExecutionPolicy Bypass -File .\windows\build-exe.ps1
```

---

## Controls & Shortcuts

- **Default shortcut:** **Right Ctrl** — avoids `AltGr` conflicts on international/Persian keyboards and avoids browser refresh (`F5`).
- **Other options** (from tray menu or Settings window): **Right Alt**, **Alt + Space**, or **F5**.
- **Hybrid input:**
  - **Quick tap (< 0.35s):** Toggle hands-free recording; tap again to stop & paste.
  - **Hold (≥ 0.35s):** Record while held; release to stop & paste.
- **Tray icon:** Look for the waveform beside the clock at the bottom right. Expand **^** if hidden. Click it to open Settings, or launch TinyWhisper again from Start or the desktop shortcut. The running copy reopens its window.

---

## Files & Storage

- **App config:** `%APPDATA%\TinyWhisper\windows-config.json`
- **Last detected language (shared with engine):** `%USERPROFILE%\.config\tinywhisper\state.json`
- **Logs:** `%LOCALAPPDATA%\TinyWhisper\TinyWhisper.log`
- **Start with Windows:** Toggles `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\TinyWhisper` (no admin rights required).

---

## Troubleshooting

### Microphone permission or no audio captured
1. Open **Settings → Privacy & security → Microphone** (or click **Mic Settings** inside TinyWhisper) and enable **Let desktop apps access your microphone**.
2. Confirm your default recording device in Windows Sound settings is active and not muted.

### Auto-paste doesn't type into an elevated (Administrator) app
Windows UIPI blocks `SendInput` from a normal process into an Administrator window (e.g., an elevated Terminal). Either run that target app non-elevated, or use **Copy Last** / `Ctrl+V` (TinyWhisper always puts the transcript on the clipboard before pasting).

### Node.js not found
`engine_client.py` checks `PATH`, `%ProgramFiles%\nodejs\node.exe`, `%LOCALAPPDATA%\Programs\nodejs\node.exe`, `%NVM_SYMLINK%\node.exe`, Volta, and Scoop. If Node is installed elsewhere, add it to `PATH` and relaunch.

### Note on clipboard restore
TinyWhisper snapshots and restores previous **Unicode text** (`CF_UNICODETEXT`) using `GetClipboardSequenceNumber()` so it never overwrites something new you copied. Non-text clipboard items (images/files) are not currently restored.
