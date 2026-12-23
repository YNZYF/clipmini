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
DisableWelcomePage=no
DisableDirPage=no
DisableReadyPage=no
AlwaysShowDirOnReadyPage=yes
AllowRootDirectory=no
SetupIconFile=..\icon.ico
LicenseFile=许可说明.txt
InfoBeforeFile=安全说明.txt
WizardSizePercent=110
WizardResizable=yes
OutputDir={#OutputDir}
OutputBaseFilename=Qingyan-v{#MyAppVersion}-Setup
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName} {#MyAppVersion}
Compression=lzma2/normal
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

[Messages]
WelcomeLabel1=欢迎安装轻延
WelcomeLabel2=随手速记，整理剪贴板，安排待办。%n%n将为当前用户安装轻延 {#MyAppVersion}。你可以选择存放程序和本地记录的文件夹，并决定是否创建快捷方式。%n%n已有便携版？请从托盘退出并备份原文件夹。安装到新目录不会自动迁移原记录。
WizardInfoBefore=安全与隐私
InfoBeforeLabel=安装前，请先了解剪贴板记录、联网功能和数据保存方式。
WizardSelectDir=安装位置与本地数据
SelectDirDesc=选择一个只有你使用、可写入的文件夹。
SelectDirLabel3=点击“浏览”更改位置。请核对下方最终路径。
SelectDirBrowseLabel=程序、记录和图片将保存在一起。建议使用默认目录或其他磁盘上的专用空文件夹。
WizardSelectTasks=快捷方式与启动
SelectTasksDesc=开机启动可以稍后在轻延设置里更改。
ReadyMemoDir=程序与本地数据将保存在
FinishedHeadingLabel=轻延已安装
FinishedLabel=默认快捷键%n%nCtrl + Alt + V    唤起或收起主窗%nCtrl + Alt + M   迷你速记%nAlt + V               剪贴板悬浮窗%n%n要完全退出，请使用任务栏托盘菜单。
FinishedLabelNoIcons=可从安装目录打开 clipmini.exe。%n%nCtrl + Alt + V    唤起或收起主窗%nCtrl + Alt + M   迷你速记%nAlt + V               剪贴板悬浮窗

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "快捷方式："
Name: "startmenuicon"; Description: "创建开始菜单快捷方式"; GroupDescription: "快捷方式："
Name: "autostart"; Description: "开机自动启动（之后可在软件设置里开关）"; GroupDescription: "启动选项："; Flags: unchecked

[Files]
Source: "{#SourceExe}"; DestDir: "{app}"; DestName: "{#MyAppExeName}"; Flags: replacesameversion
Source: "安全说明.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "许可说明.txt"; DestDir: "{app}"; Flags: ignoreversion

[INI]
Filename: "{app}\.qingyan-install"; Section: "Qingyan"; Key: "Version"; String: "{#MyAppVersion}"

[UninstallDelete]
Type: files; Name: "{app}\.qingyan-install"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: startmenuicon
Name: "{group}\卸载{#MyAppName}"; Filename: "{uninstallexe}"; Tasks: startmenuicon
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Description: "立即运行{#MyAppName}"; Flags: nowait postinstall skipifsilent runasoriginaluser

[Code]
const
  RunKey = 'Software\Microsoft\Windows\CurrentVersion\Run';
  RunValueName = 'LennyQt';

function TempFile(Path, Prefix: String; Unique: Cardinal; Buffer: String): Cardinal;
  external 'GetTempFileNameW@kernel32.dll stdcall';

function CheckFolder(Dir: String; Probe: Boolean): String;
var
  F: TFindRec;
  IsNew, Occupied: Boolean;
  Temp, Target: String;
  Existing, Incoming: Int64;
begin
  Result := '';
  Dir := RemoveBackslashUnlessRoot(ExpandFileName(Dir));
  Target := AddBackslash(Dir) + '{#MyAppExeName}';
  if (Length(Dir) <= 3) or (Copy(Dir,1,2) = '\\') or
     (Pos(Lowercase(AddBackslash(ExpandConstant('{win}'))), Lowercase(AddBackslash(Dir))) = 1) or
     (Pos(Lowercase(AddBackslash(ExpandConstant('{commonpf}'))), Lowercase(AddBackslash(Dir))) = 1) or
     (Pos(Lowercase(AddBackslash(ExpandConstant('{commonpf32}'))), Lowercase(AddBackslash(Dir))) = 1) then
  begin
    Result := '请选择本机的专用文件夹，例如 D:\Qingyan。系统目录、磁盘根目录和网络共享不适合存放轻延记录。';
    Exit;
  end;
  IsNew := not DirExists(Dir);
  if FileExists(Target) then
  begin
    if not FileExists(AddBackslash(Dir) + '.qingyan-install') then
    begin
      Result := '这里已有程序。请勿直接覆盖便携版，请另选空文件夹，或先备份并移出原程序。';
      Exit;
    end;
    if GetPackedVersion(Target, Existing) and StrToVersion('{#MyAppVersion}.0', Incoming) then
      if Existing > Incoming then
      begin
        Result := '此目录已安装更新的轻延版本，不能降级覆盖。';
        Exit;
      end;
  end
  else if not IsNew and not FileExists(AddBackslash(Dir)+'.qingyan-install') and not FileExists(AddBackslash(Dir)+'clipmini-v3.sqlite') then
  begin
    Occupied := False;
    if FindFirst(AddBackslash(Dir)+'*', F) then
    try
      repeat
        if (F.Name <> '.') and (F.Name <> '..') then Occupied := True;
      until Occupied or not FindNext(F);
    finally
      FindClose(F);
    end;
    if Occupied then
    begin
      Result := '此文件夹已有其他文件。请新建专用子文件夹，避免与现有文件混放。';
      Exit;
    end;
  end;
  if not Probe then Exit;
  Result := '无法写入所选目录。请检查磁盘空间与权限，或改用默认目录。';
  if IsNew and not ForceDirectories(Dir) then Exit;
  try
    SetLength(Temp, 1024);
    if TempFile(Dir, 'qyn', 0, Temp) <> 0 then
    begin
      Temp := Copy(Temp, 1, Pos(#0, Temp)-1);
      if DeleteFile(Temp) then Result := '';
    end;
  finally
    if IsNew then RemoveDir(Dir);
  end;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Problem: String;
begin
  Result := True;
  if CurPageID = wpSelectDir then
  begin
    Problem := CheckFolder(WizardDirValue, False);
    Result := Problem = '';
    if not Result and not WizardSilent then MsgBox(Problem, mbError, MB_OK);
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := CheckFolder(ExpandConstant('{app}'), True);
end;

function QuoteIfNeeded(const S: String): String;
begin
  { 与软件内 autostart 的命令格式保持一致，设置页才能正确识别状态 }
  if Pos(' ', S) > 0 then
    Result := '"' + S + '"'
  else
    Result := S;
end;

function StartupCommand: String;
begin
  Result := QuoteIfNeeded(ExpandConstant('{app}\{#MyAppExeName}')) +
            ' --data-dir ' + QuoteIfNeeded(ExpandConstant('{app}'));
end;

procedure RemoveAutostartIfOurs;
var
  Value: String;
begin
  if RegQueryStringValue(HKEY_CURRENT_USER, RunKey, RunValueName, Value) then
    if CompareText(StartupCommand, Value) = 0 then
      RegDeleteValue(HKEY_CURRENT_USER, RunKey, RunValueName);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    if WizardIsTaskSelected('autostart') then
      RegWriteStringValue(HKEY_CURRENT_USER, RunKey, RunValueName, StartupCommand)
    else RemoveAutostartIfOurs;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then RemoveAutostartIfOurs;
end;
