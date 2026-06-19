; Inno Setup script for the IBW Reconciliation App (spec §8).
; Wraps the PyInstaller-built dist\IBWReconApp.exe into a Windows installer with
; Start Menu / optional desktop shortcuts and an uninstaller.
;
; Compile from the repository root after running PyInstaller:
;     iscc /DAppVersion=0.0.1 packaging\installer.iss
; The CI workflow passes the version read from ibwrecon\__init__.py.

#ifndef AppVersion
  #define AppVersion "0.0.2"
#endif

#define AppName "IBW Reconciliation App"
#define AppPublisher "Institute of Beauty and Wellness"
#define AppExeName "IBWReconApp.exe"

[Setup]
; A stable AppId keeps upgrades/uninstalls tied to the same product.
AppId={{B6D2E0F4-9C3A-4E2B-9A4C-7F1E2A3B4C5D}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\IBWReconApp
DefaultGroupName=IBW Reconciliation App
DisableProgramGroupPage=yes
OutputDir=..\Output
OutputBaseFilename=IBWReconApp-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Per-user install by default so no admin rights are required (offline app).
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; The single-file executable produced by PyInstaller (dist\IBWReconApp.exe).
Source: "..\dist\IBWReconApp.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\IBW Reconciliation App"; Filename: "{app}\{#AppExeName}"
Name: "{group}\Uninstall IBW Reconciliation App"; Filename: "{uninstallexe}"
Name: "{autodesktop}\IBW Reconciliation App"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "{cm:LaunchProgram,IBW Reconciliation App}"; Flags: nowait postinstall skipifsilent
