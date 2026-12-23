; 轻延 Qingyan Windows 安装向导（Inno Setup 6）
; 简体中文语言文件随仓库打包（installer/ChineseSimplified.isl，官方 6.5.0+ 版），不依赖本机 Inno 安装。
; 编译：ISCC.exe /DMyAppVersion=3.0.16 installer\qingyan.iss
; 可选：/DSourceExe=<clipmini.exe 路径> /DOutputDir=<输出目录>
; 设计约束（勿改）：数据与程序同目录、自动更新原地替换 exe，
; 因此默认装到当前用户目录且免管理员，保证目录可写。

#ifndef MyAppVersion
  #error 请用 /DMyAppVersion=x.y.z 传入版本号，不要在脚本里写死
#endif
#ifndef SourceExe
  #define SourceExe "..\dist\clipmini.exe"
#endif
#ifndef OutputDir
  #define OutputDir "..\dist"
#endif

#define MyAppName "轻延"
#define MyAppExeName "clipmini.exe"
#define MyAppPublisher "YNZYF"
#define MyAppURL "https://github.com/YNZYF/clipmini"

[Setup]
AppId={{D732A180-D77C-4C9B-9EED-287CF183D7D4}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
VersionInfoVersion={#MyAppVersion}.0
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}.0
VersionInfoDescription={#MyAppName} 安装程序
; 默认当前用户目录：免管理员、目录可写，自动更新才能原地替换 exe
DefaultDirName={localappdata}\Programs\Qingyan
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
LicenseFile=许可说明.txt
InfoBeforeFile=安全说明.txt
OutputDir={#OutputDir}
OutputBaseFilename=Qingyan-v{#MyAppVersion}-Setup
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName} {#MyAppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
CloseApplicationsFilter={#MyAppExeName}
RestartApplications=no
ShowLanguageDialog=no

[Languages]
Name: "chinesesimplified"; MessagesFile: "ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "快捷方式："
Name: "startmenuicon"; Description: "创建开始菜单快捷方式"; GroupDescription: "快捷方式："
Name: "autostart"; Description: "开机自动启动（之后可在软件设置里开关）"; GroupDescription: "启动选项："; Flags: unchecked

[Files]
Source: "{#SourceExe}"; DestDir: "{app}"; DestName: "{#MyAppExeName}"; Flags: ignoreversion
Source: "安全说明.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "许可说明.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: startmenuicon
Name: "{group}\卸载{#MyAppName}"; Filename: "{uninstallexe}"; Tasks: startmenuicon
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Description: "立即运行{#MyAppName}"; Flags: nowait postinstall skipifsilent

[Code]
const
  RunKey = 'Software\Microsoft\Windows\CurrentVersion\Run';
  RunValueName = 'LennyQt';

function IsQingyanRunning: Boolean;
var
  Locator, Services, Processes: Variant;
begin
  Result := False;
  try
    Locator := CreateOleObject('WbemScripting.SWbemLocator');
    Services := Locator.ConnectServer('.', 'root\CIMV2');
    Processes := Services.ExecQuery(
      'SELECT Name FROM Win32_Process WHERE Name = ''{#MyAppExeName}''');
    Result := Processes.Count > 0;
  except
    Result := False;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  while IsQingyanRunning do
  begin
    if MsgBox('检测到轻延正在运行。安装前请先从系统托盘退出轻延，' +
              '然后点“重试”；点“取消”将中止安装。',
              mbConfirmation, MB_RETRYCANCEL) = IDCANCEL then
    begin
      Result := '用户取消：轻延仍在运行。';
      Exit;
    end;
  end;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Dir, PF, PF86: String;
begin
  Result := True;
  if CurPageID = wpSelectDir then
  begin
    Dir := Lowercase(WizardDirValue);
    PF := Lowercase(ExpandConstant('{commonpf}'));
    PF86 := Lowercase(ExpandConstant('{commonpf32}'));
    if (Pos(PF, Dir) = 1) or (Pos(PF86, Dir) = 1) then
      Result := MsgBox(
        '你选择了 Program Files 目录。轻延的数据与程序同目录，自动更新也' +
        '需要直接替换程序文件；装在这里可能因权限不足导致更新和数据写入失败。' +
        #13#10#13#10 + '推荐保持默认目录（当前用户目录，免管理员）。' +
        #13#10 + '仍要安装到这里吗？',
        mbConfirmation, MB_YESNO) = IDYES;
  end;
end;

function QuoteIfNeeded(const S: String): String;
begin
  { 与软件内 autostart 的命令格式保持一致，设置页才能正确识别状态 }
  if Pos(' ', S) > 0 then
    Result := '"' + S + '"'
  else
    Result := S;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ExePath, AppDir: String;
begin
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('autostart') then
  begin
    AppDir := ExpandConstant('{app}');
    ExePath := AppDir + '\{#MyAppExeName}';
    RegWriteStringValue(HKEY_CURRENT_USER, RunKey, RunValueName,
      QuoteIfNeeded(ExePath) + ' --data-dir ' + QuoteIfNeeded(AppDir));
  end;
end;

procedure RemoveAutostartIfOurs;
var
  Value: String;
begin
  if RegQueryStringValue(HKEY_CURRENT_USER, RunKey, RunValueName, Value) then
    if Pos(Lowercase(ExpandConstant('{app}')), Lowercase(Value)) > 0 then
      RegDeleteValue(HKEY_CURRENT_USER, RunKey, RunValueName);
end;

procedure DeleteUserData;
var
  AppDir: String;
begin
  AppDir := ExpandConstant('{app}');
  DeleteFile(AppDir + '\clipmini-v3.sqlite');
  DeleteFile(AppDir + '\clipmini-v3.sqlite-wal');
  DeleteFile(AppDir + '\clipmini-v3.sqlite-shm');
  DeleteFile(AppDir + '\clipmini.json');
  DeleteFile(AppDir + '\clipmini-v3.lock');
  DelTree(AppDir + '\clipmini-v3-images', True, True, True);
  DelTree(AppDir + '\clipmini-images', True, True, True);
  DelTree(AppDir + '\.clipmini-update-*', True, True, True);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    RemoveAutostartIfOurs;
    if not UninstallSilent then
      if MsgBox('是否一并删除轻延的数据（剪贴板历史、待办、图片等）？' +
                #13#10#13#10 + '选“否”将保留数据，重装后可继续使用；' +
                '选“是”将永久删除，无法恢复。',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DeleteUserData;
  end;
end;
