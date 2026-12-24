; Inno Setup script. Run build.ps1, which compiles the game first.
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{7D0B1C52-6E0A-4C55-9E0B-3F6B0A1977FB}
AppName=LED Football
AppVersion={#AppVersion}
AppVerName=LED Football {#AppVersion}
DefaultDirName={autopf}\LED Football
DefaultGroupName=LED Football
DisableProgramGroupPage=yes
; Installs for the current user, so no administrator password is needed.
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=dist
OutputBaseFilename=LEDFootballSetup-{#AppVersion}
UninstallDisplayIcon={app}\LEDFootball.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Put a shortcut on the &desktop"

[InstallDelete]
; Clear the old version's libraries when upgrading.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\LEDFootball\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\LED Football"; Filename: "{app}\LEDFootball.exe"
Name: "{autodesktop}\LED Football"; Filename: "{app}\LEDFootball.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\LEDFootball.exe"; Description: "&Play LED Football now"; Flags: nowait postinstall skipifsilent
