; Rainy Desktop Assistant — Windows 10/11 Per-User Installer (Inno Setup 6)
; Requires zero Administrator / UAC privileges; installs cleanly to %LOCALAPPDATA%\Programs\Rainy.

#define MyAppName "Rainy"
#define MyAppVersion "0.1-beta"
#define MyAppNumericVersion "0.1.0.0"
#define MyAppPublisher "Rainy"
#define MyAppURL "https://github.com/razannaufal/rainy"
#define MyAppExeName "Rainy.exe"

[Setup]
AppId={{E4F7D892-6C11-4E5B-9A40-9B5C71E0A611}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
VersionInfoVersion={#MyAppNumericVersion}
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppNumericVersion}
VersionInfoProductTextVersion={#MyAppVersion}
VersionInfoDescription=Rainy Desktop AI Companion & System Widget Installer
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
SetupIconFile=..\assets\rainy.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
OutputDir=..\dist\installer
OutputBaseFilename=Rainy-Setup-v{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
CloseApplications=force
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Buat shortcut di Desktop"; GroupDescription: "Opsi Tambahan:"
Name: "autostart"; Description: "Jalankan Rainy otomatis saat Windows login"; GroupDescription: "Opsi Tambahan:"; Flags: unchecked

[Files]
Source: "..\dist\Rainy\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Comment: "Rainy Desktop AI Companion"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Comment: "Rainy Desktop AI Companion"; Tasks: desktopicon

[Registry]
; Matches backend/startup.py (HKCU\Software\Microsoft\Windows\CurrentVersion\Run -> Rainy)
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Rainy"; ValueData: """{app}\{#MyAppExeName}"""; Flags: uninsdeletevalue; Tasks: autostart
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "Rainy"; Flags: dontcreatekey uninsdeletevalue

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Jalankan Rainy sekarang"; Flags: nowait postinstall skipifsilent
