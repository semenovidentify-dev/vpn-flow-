[Setup]
AppId=SalesFlowSearchPC
AppName=Sales Flow
AppVersion=0.1.10
DefaultDirName={autopf}\SalesFlowPC
UsePreviousAppDir=no
DisableDirPage=yes
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
WizardStyle=modern
SetupIconFile=SalesFlow.ico
VersionInfoVersion=0.1.10.0
VersionInfoProductName=Sales Flow
UninstallDisplayIcon={app}\SalesFlow.exe
OutputDir=output
OutputBaseFilename=SalesFlow-0.1.10-Setup-x64
Compression=lzma2
SolidCompression=yes
CloseApplications=no
RestartApplications=no
MinVersion=10.0

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Files]
Source: "dist\SalesFlow\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autodesktop}\Sales Flow"; Filename: "{app}\SalesFlow.exe"
Name: "{autoprograms}\Sales Flow"; Filename: "{app}\SalesFlow.exe"

[Run]
Filename: "{app}\SalesFlow.exe"; Description: "Sales Flow"; Flags: nowait postinstall skipifsilent runasoriginaluser

[Code]
function ServiceAction(Command: String): Boolean;
var
  Code: Integer;
begin
  Result := Exec(ExpandConstant('{app}\SalesFlow.exe'), Command, ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Code);
  if Result then Result := Code = 0;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if FileExists(ExpandConstant('{app}\SalesFlow.exe')) then
    if not ServiceAction('stop') then Result := 'Could not stop Sales Flow Search.';
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    if not ServiceAction('install') then RaiseException('Sales Flow Search failed to start. See setup-error.log.');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
    if FileExists(ExpandConstant('{app}\SalesFlow.exe')) then
      if not ServiceAction('remove') then RaiseException('Could not remove Sales Flow Search.');
end;
