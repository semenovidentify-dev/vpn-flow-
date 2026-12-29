[Setup]
AppId=SalesFlowSearchPC
AppName=Sales Flow
AppVersion=0.1.11
DefaultDirName={autopf}\SalesFlowPC
UsePreviousAppDir=no
DisableDirPage=yes
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
WizardStyle=modern
ShowLanguageDialog=no
DisableWelcomePage=yes
LanguageDetectionMethod=uilanguage
SetupIconFile=SalesFlow.ico
VersionInfoVersion=0.1.11.0
VersionInfoProductName=Sales Flow
UninstallDisplayIcon={app}\SalesFlow.exe
OutputDir=output
OutputBaseFilename=SalesFlow-0.1.11-Setup-x64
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

[CustomMessages]
russian.StopFail=Не удалось остановить поиск. Закройте Sales Flow и повторите установку.
english.StopFail=Could not stop the search service. Close Sales Flow and try again.
russian.StartFail=Не удалось запустить Sales Flow. Проверьте свободное место и доступ к папке программы. Подробности сохранены в setup-error.log.
english.StartFail=Could not start Sales Flow. Check available disk space and folder permissions. See setup-error.log for details.
russian.RemoveFail=Не удалось удалить службу Sales Flow. Перезапустите Windows и повторите удаление.
english.RemoveFail=Could not remove the service. Restart Windows and try again.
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
    if not ServiceAction('stop') then Result := CustomMessage('StopFail');
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    if not ServiceAction('install') then RaiseException(CustomMessage('StartFail'));
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
    if FileExists(ExpandConstant('{app}\SalesFlow.exe')) then
      if not ServiceAction('remove') then RaiseException(CustomMessage('RemoveFail'));
end;
