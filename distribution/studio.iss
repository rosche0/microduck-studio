[Setup]
AppId={{6DFE4A1A-C341-4885-8B51-FDDCB08037A5}
AppName=Microduck Studio
AppVersion={#Version}
AppPublisher=Microduck Studio
DefaultDirName={localappdata}\Programs\Microduck Studio
DefaultGroupName=Microduck Studio
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableWelcomePage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.22000
WizardStyle=modern
Compression=lzma2/fast
SolidCompression=yes
SetupLogging=yes
CloseApplications=yes
RestartApplications=no
OutputDir={#Output}
OutputBaseFilename=Microduck-Studio-{#Version}-Windows-x64-Setup
SetupIconFile={#Stage}\desktop\studio.ico
UninstallDisplayIcon={app}\desktop\studio.ico

[Languages]
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[Files]
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Microduck Studio"; Filename: "{app}\.runtime\python\pythonw.exe"; Parameters: "-B -m desktop.launcher"; WorkingDir: "{app}"; IconFilename: "{app}\desktop\studio.ico"

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\DirectX\UserGpuPreferences"; ValueType: string; ValueName: "{app}\.runtime\python\pythonw.exe"; ValueData: "GpuPreference=2;"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Microsoft\DirectX\UserGpuPreferences"; ValueType: string; ValueName: "{app}\.runtime\python\python.exe"; ValueData: "GpuPreference=2;"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\.runtime\python\pythonw.exe"; Parameters: "-B -m desktop.launcher"; WorkingDir: "{app}"; Description: "Apri Microduck Studio"; Flags: nowait postinstall skipifsilent
