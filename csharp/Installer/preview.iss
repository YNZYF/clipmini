[Setup]
AppId=Qingyan.CSharp.PrivatePreview
AppName=轻延 4.0
AppVersion=4.0.0
AppMutex=Local\Qingyan.Preview4.P1.Mutex
MinVersion=10.0.19041
VersionInfoVersion=4.0.0.0
DefaultDirName={localappdata}\Programs\QingyanPreview4
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DefaultGroupName=轻延 4.0
DisableProgramGroupPage=yes
DisableDirPage=no
UsePreviousAppDir=yes
UninstallDisplayIcon={app}\Qingyan-Preview.exe
OutputBaseFilename=Qingyan-v4.0.0-Setup-x64
OutputDir=..\out
SetupIconFile=..\Desktop\qingyan.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
RestartApplications=no
InfoBeforeFile=notice.txt
[Languages]
Name: "chinesesimp"; MessagesFile: "ChineseSimplified.isl"
[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; Flags: unchecked
[Files]
Source: "..\out\self\Qingyan-Preview.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\Tools\*"; Excludes: "Install.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\licenses\*"; DestDir: "{app}\licenses"; Flags: ignoreversion
[Icons]
Name: "{group}\轻延 4.0"; Filename: "{app}\Qingyan-Preview.exe"
Name: "{autodesktop}\轻延 4.0"; Filename: "{app}\Qingyan-Preview.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\Qingyan-Preview.exe"; Description: "启动轻延 4.0"; Flags: postinstall nowait skipifsilent
[Code]
function NextButtonClick(CurPageID: Integer): Boolean;
var dir: String;
begin
 Result := True;
 if CurPageID = wpSelectDir then begin
   dir := AddBackslash(WizardDirValue());
   if FileExists(dir + 'clipmini-v3.sqlite') or FileExists(dir + 'clipmini.json') or FileExists(dir + 'clipmini.exe') then begin
     MsgBox('请使用单独的预览版目录。启动后在工作台导入旧版资料。', mbError, MB_OK);
     Result := False;
   end;
 end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Path: String;
  Code: Integer;
begin
  Result := '';
  Path := AddBackslash(WizardDirValue());
  if FileExists(Path+'clipmini-v3.sqlite') or FileExists(Path+'clipmini.json') or
     FileExists(Path+'clipmini.exe') or FileExists(Path+'qingyan-install.json') or
     (FileExists(Path+'Qingyan-Preview.exe') and not FileExists(Path+'unins000.exe')) then
  begin
    Result := '请选择独立目录，不要覆盖旧版、便携版或其他安装向导管理的目录。';
    Exit;
  end;
  ExtractTemporaryFile('Qingyan-Preview.exe');
  if not Exec(ExpandConstant('{tmp}\Qingyan-Preview.exe'), '--inno-preflight',
     ExpandConstant('{tmp}'), SW_HIDE, ewWaitUntilTerminated, Code) then
    Result := '无法运行安装前检查。'
  else if Code <> 0 then
    Result := '程序正在运行、备份失败或新版本试启动失败。请退出轻延并核对本机资料。';
end;
