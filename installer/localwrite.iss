; Inno Setup script for LocalWrite.  Build with:  build_installer.bat
; Produces dist\LocalWrite-Setup.exe from the PyInstaller output in dist\LocalWrite.
;
; Installs per user by default (no admin rights needed), into
; %LOCALAPPDATA%\Programs\LocalWrite. Users can choose "for all users" if they are an admin.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "LocalWrite"
#define AppExe "LocalWrite.exe"
#define SourceDir "..\dist\LocalWrite"

[Setup]
; Keep this AppId forever: it is how upgrades and the uninstaller find the existing install.
AppId={{6E3B1F0A-5C2D-4B7E-9A41-8D2F7C0B4E15}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=LocalWrite
AppPublisherURL=https://github.com/chsrajavarma8/localwrite
AppSupportURL=https://github.com/chsrajavarma8/localwrite/issues
AppUpdatesURL=https://github.com/chsrajavarma8/localwrite/releases
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#AppName} Setup
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename={#AppName}-Setup
SetupIconFile=..\resources\icons\app.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[InstallDelete]
; Clean upgrade: remove the previous build's libraries so no stale files are left behind.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Close LocalWrite (it may be running in the tray) before its files are removed.
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im {#AppExe}"; Flags: runhidden; RunOnceId: "StopLocalWrite"

[Registry]
; Remove the optional "Start with Windows" entry on uninstall (LocalWrite creates it only if the user turns it on).
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "LocalWrite"; Flags: uninsdeletevalue dontcreatekey
