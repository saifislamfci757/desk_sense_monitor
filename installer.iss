; Build with Inno Setup 6 after packaging the app with PyInstaller.
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{690A654A-6479-4420-A15D-A6B50D86964B}
AppName=Desk Sense Monitor
AppVersion={#AppVersion}
AppPublisher=Desk Sense Monitor
DefaultDirName={localappdata}\Programs\DeskSenseMonitor
DefaultGroupName=Desk Sense Monitor
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=release
OutputBaseFilename=DeskSenseMonitor-Setup-{#AppVersion}
SetupIconFile=assets\app.ico
UninstallDisplayIcon={app}\DeskSenseMonitor.exe
WizardStyle=modern
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
SetupLogging=yes

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: checkedonce

[Files]
Source: "dist\DeskSenseMonitor\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\Desk Sense Monitor"; Filename: "{app}\DeskSenseMonitor.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\Desk Sense Monitor"; Filename: "{app}\DeskSenseMonitor.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\DeskSenseMonitor.exe"; Description: "Open Desk Sense Monitor"; Flags: nowait postinstall skipifsilent

; No user-data deletion: settings and history survive uninstall/reinstall.
