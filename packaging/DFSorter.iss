[Setup]
AppId={{2C5D1F79-FFAA-44F3-99DE-69F8405CAC58}
AppName=DFSorter
AppVersion={#AppVersion}
AppPublisher=DFSorter
AppPublisherURL=https://github.com/DysonFabienSun/dfsorter
DefaultDirName={localappdata}\Programs\DFSorter
UsePreviousAppDir=yes
DisableDirPage=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0
UninstallDisplayName=DFSorter
UninstallDisplayIcon={app}\DFSorter.exe
SetupIconFile={#PayloadDir}\resources\mascot\dfsorter.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
ShowLanguageDialog=auto

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "chinesesimplified"; MessagesFile: "{#ChineseIsl}"

[CustomMessages]
english.StartMenuTask=Create a Start menu shortcut
chinesesimplified.StartMenuTask=创建开始菜单快捷方式
english.FolderNotWritable=DFSorter keeps its library, settings and game definitions in its own folder, so this folder must be writable without administrator rights. Choose another folder, for example one under %LOCALAPPDATA%\Programs.
chinesesimplified.FolderNotWritable=DFSorter 将片库、设置和游戏定义保存在自身文件夹中，因此该文件夹必须无需管理员权限即可写入。请选择其他文件夹，例如 %LOCALAPPDATA%\Programs 下的文件夹。
english.DataKept=DFSorter was removed. The library, settings, game definitions, caches and update backups were kept in:%n%1%nDelete that folder to remove them.
chinesesimplified.DataKept=DFSorter 已卸载。片库、设置、游戏定义、缓存和更新备份仍保留在：%n%1%n如需移除，请删除该文件夹。

[Tasks]
Name: "startmenu"; Description: "{cm:StartMenuTask}"

[Files]
Source: "{#PayloadDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Uninstall checks the target in case another copy has taken over the shortcut.
Name: "{userprograms}\DFSuite\DFSorter"; Filename: "{app}\DFSorter.exe"; WorkingDir: "{app}"; \
    IconFilename: "{app}\resources\mascot\dfsorter.ico"; AppUserModelID: "DFSorter.Desktop"; \
    Tasks: startmenu; Flags: uninsneveruninstall

[Run]
Filename: "{app}\DFSorter.exe"; Description: "{cm:LaunchProgram,DFSorter}"; \
    Flags: postinstall skipifsilent nowait

[Code]
function FolderIsWritable(const Folder: String): Boolean;
var
  Directory, ExistingAncestor, Parent, Probe: String;
begin
  Result := False;
  Directory := RemoveBackslashUnlessRoot(ExpandFileName(Folder));
  ExistingAncestor := Directory;
  while not DirExists(ExistingAncestor) do
  begin
    Parent := ExtractFileDir(ExistingAncestor);
    if (Parent = '') or (Parent = ExistingAncestor) then
      Exit;
    ExistingAncestor := Parent;
  end;
  try
    if Directory <> ExistingAncestor then
      if not ForceDirectories(Directory) then
        Exit;
    repeat
      Probe := AddBackslash(Directory) + '.dfsorter-' + IntToStr(Random(2147483647)) + '.tmp';
    until not FileExists(Probe) and not DirExists(Probe);
    try
      Result := SaveStringToFile(Probe, 'DFSorter', False);
    finally
      if FileExists(Probe) then
        Result := DeleteFile(Probe) and Result;
    end;
  finally
    while Directory <> ExistingAncestor do
    begin
      if DirExists(Directory) and not RemoveDir(Directory) then
        Result := False;
      Directory := ExtractFileDir(Directory);
    end;
  end;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = wpSelectDir then
  begin
    Result := FolderIsWritable(WizardDirValue);
    if not Result then
      SuppressibleMsgBox(CustomMessage('FolderNotWritable'), mbError, MB_OK, IDOK);
  end;
end;

procedure RemoveOwnedShortcut;
var
  Link, Target: String;
  Shell, Shortcut: Variant;
begin
  Link := ExpandConstant('{userprograms}\DFSuite\DFSorter.lnk');
  if not FileExists(Link) then
    Exit;
  try
    Shell := CreateOleObject('WScript.Shell');
    Shortcut := Shell.CreateShortcut(Link);
    Target := Shortcut.TargetPath;
    if Target <> '' then
      if CompareText(ExpandFileName(Target), ExpandConstant('{app}\DFSorter.exe')) = 0 then
        if DeleteFile(Link) then
          RemoveDir(ExtractFileDir(Link));
  except
    Log('Could not check the DFSorter Start menu shortcut: ' + GetExceptionMessage);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  case CurUninstallStep of
    usUninstall: RemoveOwnedShortcut;
    usPostUninstall:
      if not UninstallSilent and
        (DirExists(ExpandConstant('{app}\data')) or DirExists(ExpandConstant('{app}\configs')) or
         DirExists(ExpandConstant('{app}\cache')) or DirExists(ExpandConstant('{app}\backups'))) then
        MsgBox(FmtMessage(CustomMessage('DataKept'), [ExpandConstant('{app}')]), mbInformation, MB_OK);
  end;
end;
