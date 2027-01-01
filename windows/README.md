# TinyWhisper for Windows

## Private test installer

Use the tested x64 **TinyWhisper-Setup.exe** and its matching checksum. The installer includes the speech models, Node.js and Python runtime. No developer tools are needed. Windows 10 and 11 are test targets. Record the actual Windows version tested.

1. In PowerShell, run `Get-FileHash .\TinyWhisper-Setup.exe -Algorithm SHA256`. Compare the entire hash with the one supplied through a trusted channel. A matching hash alone does not establish publisher identity.
2. Quit TinyWhisper in the tray. Run the verified installer. If Windows blocks it, stop and report the warning. Leave protections enabled.
3. Use Start or the tray icon beside the clock. Login startup is off on clean installs. Upgrades use the current startup preference.
4. Follow [the test guide](HOW-TO-USE.txt). Report failures privately to the tester contact without recording private content.

See [release preparation](RELEASE.md) for candidate builds, validation and rollback.

## Developer setup only

For a source checkout or developer ZIP use Windows x64, Python 3.12 x64 with Tk and Node.js 22.24.0 x64. The ZIP is a source snapshot. Build installers from a clean checkout.

```powershell
.\windows\setup.ps1 -NoAutoInstall -NoLaunch
.\windows\run.ps1 -Debug
```

Setup creates an isolated environment, installs hash-locked wheels, and verifies cached or freshly downloaded speech assets. If a checksum fails, investigate and move the affected file aside before retrying.

## Controls & Shortcuts

- **Default shortcut:** **Right Ctrl** — avoids `AltGr` conflicts on international/Persian keyboards and avoids browser refresh (`F5`).
- **Other options** (from tray menu or Settings window): **Right Alt**, **Alt + Space**, or **F5**.
- **Hybrid input:**
  - **Quick tap (< 0.35s):** Toggle hands-free recording; tap again to stop and send text.
  - **Hold (≥ 0.35s):** Record while held; release to stop and send text.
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

### The transcript did not appear or part of it is missing
Keep the cursor in the original field and release the shortcut. TinyWhisper checks the foreground window and focused field when recording starts and again before sending Unicode keystrokes. If focus or the clipboard changes, a password field is detected, or the app cannot identify an editable field, look for **Copy Last Transcript** in the tray menu or **Copy Last** in Settings. Check the destination and paste manually with `Ctrl+V`.

**Input sent** means Windows accepted the events. The target may ignore them. Administrator windows may block input, and some browsers, custom editors and chat drafts expose too little information for safe automatic input. Check for partial text before pasting. TinyWhisper never retries the keystrokes automatically.

### Node.js not found
`engine_client.py` checks `PATH`, `%ProgramFiles%\nodejs\node.exe`, `%LOCALAPPDATA%\Programs\nodejs\node.exe`, `%NVM_SYMLINK%\node.exe`, Volta, and Scoop. If Node is installed elsewhere, add it to `PATH` and relaunch.

### What happens to my clipboard?
Automatic input checks the clipboard change counter without opening or replacing its contents. Existing text, formatting, images, files and empty clipboards stay as they were. **Copy Last** explicitly replaces the clipboard with the most recent transcript. Windows clipboard history, sync and clipboard managers may retain that copy. If copying fails, keep TinyWhisper open and try Copy Last again before starting another dictation.
