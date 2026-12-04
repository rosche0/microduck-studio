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
#ifdef UpdateFromRevision
CloseApplications=no
UsePreviousAppDir=no
#else
CloseApplications=yes
#endif
RestartApplications=no
OutputDir={#Output}
#ifdef UpdateFromRevision
OutputBaseFilename=Microduck-Studio-{#Version}-Aggiornamento
#else
OutputBaseFilename=Microduck-Studio-{#Version}-Windows-x64-Setup
#endif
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

#ifdef UpdateFromRevision
[Code]
const
  StudioKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{6DFE4A1A-C341-4885-8B51-FDDCB08037A5}_is1';

function StudioDir(): String;
begin
  Result := ExpandConstant('{localappdata}\Programs\Microduck Studio');
end;

function InitializeSetup(): Boolean;
var
  Location, InstalledVersion: String;
  Metadata: AnsiString;
begin
  Result := RegQueryStringValue(HKCU, StudioKey, 'InstallLocation', Location)
    and (CompareText(AddBackslash(Location), AddBackslash(StudioDir())) = 0)
    and RegQueryStringValue(HKCU, StudioKey, 'DisplayVersion', InstalledVersion)
    and FileExists(StudioDir() + '\.runtime\python\pythonw.exe')
    and LoadStringFromFile(StudioDir() + '\build-info.json', Metadata);
  if Result then
    Result := ((InstalledVersion = '{#UpdateFromVersion}') and (Pos('{#UpdateFromRevision}', Metadata) > 0))
      or ((InstalledVersion = '{#Version}') and (Pos('{#UpdateToRevision}', Metadata) > 0));
  if not Result then
    SuppressibleMsgBox('Questo aggiornamento richiede una versione compatibile di Microduck Studio.',
      mbError, MB_OK, IDOK);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if CompareText(AddBackslash(WizardDirValue()), AddBackslash(StudioDir())) <> 0 then
    Result := 'Usa la cartella di Microduck Studio esistente.'
  else if FindWindowByWindowName('Microduck Studio') <> 0 then
    Result := 'Chiudi Microduck Studio prima di aggiornare.';
end;
#endif
