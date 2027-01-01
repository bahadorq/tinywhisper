; TinyWhisper for Windows — Inno Setup 6 Installer Script
; Produces a standard Windows Setup Wizard (Next -> Next -> Install -> Finish)
; with zero prerequisites (bundles TinyWhisper.exe, portable node.exe, and offline EN/FA models).

#define MyAppName "TinyWhisper"
#define MyAppVersion "1.0.1-beta.4"
#define MyAppPublisher "TinyWhisper"
#define MyAppURL "https://bahadorq.github.io/tinywhisper/"
#define MyAppExeName "TinyWhisper.exe"

[Setup]
AppId={{9F4E2B61-6D52-4A77-B3A5-82B8C1B4E9D2}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
; Per-user install (%LOCALAPPDATA%\Programs\TinyWhisper) — no Administrator UAC prompt needed.
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableWelcomePage=no
DisableDirPage=no
DisableProgramGroupPage=yes
DisableReadyPage=no
UsePreviousTasks=no
WizardStyle=modern
SetupIconFile=assets\tinywhisper.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
AppMutex=Local\TinyWhisperSingleInstance
CloseApplications=yes
OutputDir=..\build
OutputBaseFilename=TinyWhisper-Setup
Compression=lzma2/normal
SolidCompression=no
VersionInfoVersion=1.0.1.4
VersionInfoProductTextVersion={#MyAppVersion}
VersionInfoProductName={#MyAppName}
VersionInfoDescription={#MyAppName} Setup

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &Desktop shortcut"; GroupDescription: "Additional options:"
Name: "startup"; Description: "Start {#MyAppName} automatically when Windows starts"; GroupDescription: "Additional options:"; Flags: unchecked; Check: not StartupWasEnabled
Name: "keepstartup"; Description: "Keep starting {#MyAppName} automatically when Windows starts"; GroupDescription: "Additional options:"; Check: StartupWasEnabled

[InstallDelete]
; Remove obsolete binaries from private betas on upgrade.
Type: files; Name: "{app}\_internal\_sounddevice_data\portaudio-binaries\libportaudio.dylib"
Type: files; Name: "{app}\_internal\_sounddevice_data\portaudio-binaries\libportaudio32bit.dll"
Type: files; Name: "{app}\_internal\_sounddevice_data\portaudio-binaries\libportaudio32bit-asio.dll"
Type: files; Name: "{app}\_internal\_sounddevice_data\portaudio-binaries\libportaudio64bit-asio.dll"
Type: files; Name: "{app}\_internal\_sounddevice_data\portaudio-binaries\libportaudioarm64.dll"
Type: files; Name: "{app}\_internal\_sounddevice_data\portaudio-binaries\libportaudioarm64-asio.dll"

[Files]
; Pre-compressed gzipped models: store as-is for fast build & instant extraction
Source: "dist\TinyWhisper\engine\assets\*.gz"; DestDir: "{app}\engine\assets"; Flags: ignoreversion nocompression
; Everything else (TinyWhisper.exe, _internal\, node.exe, worker.mjs, tinyasr-relaxed.wasm, icon)
Source: "dist\TinyWhisper\*"; DestDir: "{app}"; Excludes: "engine\assets\*.gz"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--show"; IconFilename: "{app}\tinywhisper.ico"; Comment: "Offline English & Persian Voice Dictation"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--show"; IconFilename: "{app}\tinywhisper.ico"; Comment: "Offline English & Persian Voice Dictation"; Tasks: desktopicon

[Registry]
; Optional autostart (matches windows/startup.py). Always cleaned up on uninstall.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#MyAppName}"; ValueData: """{app}\{#MyAppExeName}"""; Flags: uninsdeletevalue; Tasks: startup or keepstartup
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "{#MyAppName}"; Flags: dontcreatekey deletevalue uninsdeletevalue; Tasks: not (startup or keepstartup)

[Run]
Filename: "{app}\{#MyAppExeName}"; Parameters: "--show"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent

[Code]
var
  PriorStartup: Boolean;

function InitializeSetup: Boolean;
begin
  PriorStartup := RegValueExists(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'TinyWhisper');
  Result := True;
end;

function StartupWasEnabled: Boolean;
begin
  Result := PriorStartup;
end;
