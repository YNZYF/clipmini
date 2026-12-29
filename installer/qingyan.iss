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
WelcomeLabel2=随手速记，整理剪贴板，安排待办。%n%n将为当前用户安装轻延 {#MyAppVersion}。你可以选择存放程序和本地记录的文件夹，并决定是否创建快捷方式。%n%n请从托盘退出旧版。默认保留原记录并自动备份。便携版用户可手动选择原文件夹。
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
Source: "..\dist\QingyanMigration.exe"; Flags: dontcopy
Source: "{#SourceExe}"; DestDir: "{app}"; DestName: "{#MyAppExeName}"; Flags: replacesameversion
Source: "安全说明.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "许可说明.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\conversion_deps\*"; DestDir: "{app}\conversion_deps"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist
Source: "..\dist\conversion_tools\*"; DestDir: "{app}\conversion_tools"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist
Source: "..\docs\format-conversion.md"; DestDir: "{app}"; DestName: "格式转换说明.md"; Flags: ignoreversion

[INI]
Filename: "{app}\.qingyan-install"; Section: "Qingyan"; Key: "Version"; String: "{#MyAppVersion}"

[UninstallDelete]
Type: files; Name: "{app}\.qingyan-install"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: startmenuicon
Name: "{group}\卸载{#MyAppName}"; Filename: "{uninstallexe}"; Tasks: startmenuicon
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Description: "立即运行{#MyAppName}"; Flags: nowait postinstall skipifsilent runasoriginaluser; Check: PrivacyReady

[Code]
const
  RunKey = 'Software\Microsoft\Windows\CurrentVersion\Run';
  RunValueName = 'LennyQt';


var
  ModePage, PrivacyPage: TInputOptionWizardPage;
  SourcePage: TInputDirWizardPage;
  SavedAt, MigratedTo, OriginalSource, OldRun, RunFolder: String;
  Completed, Multiple, PrivacySaved: Boolean;

function HasData(const Dir: String): Boolean;
begin
  Result := (Dir <> '') and (FileExists(AddBackslash(Dir)+'clipmini-v3.sqlite') or
    FileExists(AddBackslash(Dir)+'clipmini.json') or FileExists(AddBackslash(Dir)+'clipmini.json.bak'));
end;

function NormalDir(const Dir: String): String;
begin
  Result := RemoveBackslashUnlessRoot(ExpandFileName(Dir));
end;

procedure Consider(Dir: String);
begin
  if not HasData(Dir) then Exit;
  Dir := NormalDir(Dir);
  if SourcePage.Values[0] = '' then SourcePage.Values[0] := Dir
  else if CompareText(SourcePage.Values[0], Dir) <> 0 then Multiple := True;
end;

procedure InspectShortcut(Path: String);
var
  Shell, Link: Variant;
  Target: String;
begin
  if not FileExists(Path) then Exit;
  try
    Shell := CreateOleObject('WScript.Shell');
    Link := Shell.CreateShortcut(Path);
    Target := Link.TargetPath;
    Consider(ExtractFileDir(Target));
  except
    Log('Shortcut unavailable');
  end;
end;

function PrivacyValue: String;
begin
  case PrivacyPage.SelectedValueIndex of
    1: Result := 'offline';
    2: Result := 'sync';
  else
    Result := 'local';
  end;
end;

function PrivacyName: String;
begin
  case PrivacyPage.SelectedValueIndex of
    1: Result := '离线版';
    2: Result := '同步版';
  else
    Result := '本机版';
  end;
end;

procedure InitializeWizard;
var
  Previous, Spec: String;
  P: Integer;
begin
  ModePage := CreateInputOptionPage(wpSelectDir, '旧版数据与备份',
    '升级前请从托盘退出旧版轻延。', '请确认数据来源。'+#13#10+'升级前自动备份。原记录不会被删除或合并。', True, False);
  ModePage.Add('保留数据升级（推荐）');
  ModePage.Add('全新安装（使用空目录，不导入旧记录）');
  ModePage.Add('自定义迁移（手动选择原数据目录）');
  ModePage.SelectedValueIndex := 0;
  SourcePage := CreateInputDirPage(ModePage.ID, '确认原数据目录',
    '选择存放数据库的文件夹，无需选择程序文件。',
    '保留原文件，先备份并校验，再迁移到安装位置。'+#13#10+
    '备份可能含私人记录，请妥善保管。'+#13#10+
    '备份位置：'+ExpandConstant('{localappdata}\Qingyan\Backups'), False, '');
  SourcePage.Add('原文件夹（含 clipmini-v3.sqlite 或 clipmini.json）');
  PrivacyPage := CreateInputOptionPage(SourcePage.ID, '选择使用模式',
    '安装后可随时在“设置 → 隐私与联网”中切换，无需重装。',
    '三种模式都能使用本地速记、剪贴板和待办。'+#13#10+
    '使用在线 AI 时，所选内容会发送给你配置的服务商。', True, False);
  PrivacyPage.Add('本机版（默认）　记录仅存本机，可用在线 AI、翻译和更新检查。');
  PrivacyPage.Add('离线版　记录仅存本机，关闭在线 AI、翻译和更新检查。');
  PrivacyPage.Add('同步版　包含本机版功能，配对后同步记录、页面和待办。');
  PrivacyPage.SelectedValueIndex := 0;
  Spec := Lowercase(ExpandConstant('{param:PRIVACY|local}'));
  if Spec = 'offline' then PrivacyPage.SelectedValueIndex := 1
  else if Spec = 'sync' then PrivacyPage.SelectedValueIndex := 2;
  if RegQueryStringValue(HKEY_CURRENT_USER, 'Software\Qingyan', 'LastDataDir', Previous) then Consider(Previous);
  Consider(WizardDirValue);
  if RegQueryStringValue(HKEY_CURRENT_USER, RunKey, RunValueName, OldRun) then
  begin
    P := Pos(' --data-dir ', OldRun);
    if P > 0 then
    begin
      RunFolder := RemoveQuotes(Copy(OldRun,P+12,Length(OldRun)));
      Consider(RunFolder);
    end;
  end;
  InspectShortcut(ExpandConstant('{userdesktop}\轻延.lnk'));
  InspectShortcut(ExpandConstant('{userdesktop}\Lenny 轻记.lnk'));
  InspectShortcut(ExpandConstant('{userprograms}\轻延\轻延.lnk'));
  Consider(ExpandConstant('{localappdata}\Programs\Qingyan'));
  Consider(ExpandConstant('{localappdata}\Programs\Lenny'));
  Consider(ExpandConstant('{localappdata}\ClipMini'));
  Consider(ExpandConstant('{src}'));
  Consider(ExpandConstant('{userdesktop}\轻延'));
  Consider(ExpandConstant('{userdesktop}\Lenny'));
  Consider(ExpandConstant('{userdesktop}\ClipMini'));
  Consider(ExpandConstant('{userdesktop}\Lenny 轻记'));
  Consider(ExpandConstant('{userdesktop}'));
  Consider(ExpandConstant('{%USERPROFILE}\Downloads\轻延'));
  Spec := ExpandConstant('{param:MIGRATE|}');
  if Spec <> '' then
  begin
    SourcePage.Values[0] := Spec;
    ModePage.SelectedValueIndex := 2;
  end;
  if ExpandConstant('{param:FRESH|0}') = '1' then ModePage.SelectedValueIndex := 1;
end;

function SelectedSource: String;
begin
  Result := '';
  if ModePage.SelectedValueIndex = 1 then Exit;
  if (ModePage.SelectedValueIndex = 0) and HasData(WizardDirValue) then Result := WizardDirValue
  else Result := SourcePage.Values[0];
  if Result <> '' then Result := NormalDir(Result);
end;

procedure CurPageChanged(CurPageID: Integer);
var
  Hint: String;
begin
  if CurPageID = ModePage.ID then
  begin
    if HasData(WizardDirValue) then Hint := '当前目录已有轻延数据，默认原地升级。'
    else if SourcePage.Values[0] = '' then Hint := '未发现旧数据，将创建新资料库。若用过便携版，请选自定义迁移。'
    else if Multiple then Hint := '检测到多处旧数据，请在下一步核对来源。'
    else Hint := '已发现旧数据，下一步可核对来源。';
    ModePage.SubCaptionLabel.Caption := Hint + #13#10 + '升级前自动备份。原记录不会被删除或合并。';
  end;
  if CurPageID = wpFinished then WizardForm.FinishedHeadingLabel.Caption := '轻延已安装 · ' + PrivacyName;
  if (CurPageID = wpFinished) and (SavedAt <> '') then
    WizardForm.FinishedLabel.Caption := '已保留旧记录。备份保存在：'+#13#10+SavedAt+#13#10+#13#10+
      '主窗  Ctrl + Alt + V     速记  Ctrl + Alt + M'+#13#10+'剪贴板  Alt + V';
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = SourcePage.ID) and (ModePage.SelectedValueIndex <> 2) and
    ((ModePage.SelectedValueIndex = 1) or HasData(WizardDirValue) or (SourcePage.Values[0] = ''));
end;

function UpdateReadyMemo(Space, NewLine, UserInfo, DirInfo, TypeInfo, Components, GroupInfo, TasksInfo: String): String;
var
  Summary: String;
begin
  if SelectedSource = '' then Summary := '新建资料库，不导入旧记录'
  else Summary := '备份并保留数据：' + NewLine + Space + SelectedSource;
  Result := DirInfo + NewLine + NewLine + Summary + NewLine + NewLine +
    '使用模式：' + PrivacyName + NewLine + Space + '可在设置中的“隐私与联网”切换。' +
    NewLine + NewLine + TasksInfo;
end;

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
  if (CurPageID = PrivacyPage.ID) and (PrivacyValue = 'sync') and not WizardSilent then
  begin
    Result := MsgBox('确认开启同步版？' + #13#10 + #13#10 +
      '已有匹配的配对时，启动后将自动同步已有和新增的记录、标签、页面及待办。未配对时请先在设置中导入配对文件。' +
      (#13#10 + #13#10) + '剪贴板和 API 密钥留在本机。停止同步不会删除已上传的数据。',
      mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES;
    Exit;
  end;
  if (CurPageID = SourcePage.ID) and not HasData(SourcePage.Values[0]) then
  begin
    Result := False;
    if not WizardSilent then MsgBox('未找到轻延数据，请检查原文件夹。', mbError, MB_OK);
    Exit;
  end;
  if CurPageID = wpSelectDir then
  begin
    Problem := CheckFolder(WizardDirValue, False);
    Result := Problem = '';
    if not Result and not WizardSilent then MsgBox(Problem, mbError, MB_OK);
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Src, Dest, Params, Stamp: String;
  Code: Integer;
begin
  Dest := NormalDir(ExpandConstant('{app}'));
  if MigratedTo <> '' then
  begin
    Result := '已生成迁移副本。请取消安装后重试。';
    Exit;
  end;
  Result := CheckFolder(Dest, True);
  if Result <> '' then Exit;
  Src := SelectedSource;
  OriginalSource := Src;
  if HasData(Dest) and (CompareText(Src,Dest) <> 0) then
  begin
    Result := '安装位置已有记录。请返回选择保留数据升级，或改用新的空目录。';
    Exit;
  end;
  if (Src = '') and (ModePage.SelectedValueIndex <> 2) then Exit;
  if not HasData(Src) or (Copy(Src,1,2) = '\\') or (Length(Src) <= 3) then
  begin
    Result := '未找到本机旧数据，请返回并选择正确的原文件夹。';
    Exit;
  end;
  Stamp := GetDateTimeString('yyyymmdd-hhnnss','-','-') + '-' + IntToStr(Random(1000000));
  SavedAt := ExpandConstant('{localappdata}\Qingyan\Backups\') + Stamp;
  if not FileExists(ExpandConstant('{tmp}\QingyanMigration.exe')) then ExtractTemporaryFile('QingyanMigration.exe');
  Params := '"' + Src + '" "' + Dest + '" "' + SavedAt + '"';
  if not Exec(ExpandConstant('{tmp}\QingyanMigration.exe'), Params, ExpandConstant('{tmp}'),
              SW_HIDE, ewWaitUntilTerminated, Code) then Code := 14;
  case Code of
    0: if CompareText(Src,Dest) <> 0 then MigratedTo := Dest;
    11: Result := '旧数据被占用或正在变化。请从托盘退出旧版，再重试。';
    12: Result := '目标文件夹不为空，请选择新的空文件夹。';
    13: Result := '旧数据库损坏或版本不支持，已停止安装。原文件未改动。';
  else
    Result := '无法完成备份或迁移。请检查可用空间、权限和目录，原数据未改动。';
  end;
end;

procedure DeinitializeSetup;
var
  Recovery: String;
begin
  if not Completed and (MigratedTo <> '') and DirExists(MigratedTo) then
  begin
    Recovery := MigratedTo + '.partial-' + ExtractFileName(SavedAt);
    if not RenameFile(MigratedTo,Recovery) then
      SuppressibleMsgBox('旧版与备份仍保留。请检查未完成的迁移副本：' + MigratedTo, mbError, MB_OK, IDOK);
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

function PrivacyReady: Boolean;
begin
  Result := PrivacySaved;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
  Helper: String;
begin
  if CurStep = ssPostInstall then
  begin
    Helper := ExpandConstant('{tmp}\QingyanMigration.exe');
    if not FileExists(Helper) then ExtractTemporaryFile('QingyanMigration.exe');
    if not Exec(Helper, '--privacy "' + ExpandConstant('{app}') + '" ' + PrivacyValue,
                ExpandConstant('{tmp}'), SW_HIDE, ewWaitUntilTerminated, Code) then Code := 14;
    if Code <> 0 then
      RaiseException('无法保存使用模式，轻延不会自动启动。请退出旧版并检查目录写入权限后重试。');
    PrivacySaved := True;
    Completed := True;
    RegWriteStringValue(HKEY_CURRENT_USER, 'Software\Qingyan', 'LastDataDir', ExpandConstant('{app}'));
    if WizardIsTaskSelected('autostart') then
      RegWriteStringValue(HKEY_CURRENT_USER, RunKey, RunValueName, StartupCommand)
    else if (MigratedTo <> '') and (RunFolder <> '') and (CompareText(RunFolder,OriginalSource) = 0) then
      RegDeleteValue(HKEY_CURRENT_USER,RunKey,RunValueName)
    else RemoveAutostartIfOurs;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var Owner: String;
begin
  if CurUninstallStep = usUninstall then begin
    RemoveAutostartIfOurs;
    if RegQueryStringValue(HKEY_CURRENT_USER, 'Software\Classes\*\shell\QingyanConvert', 'QingyanOwner', Owner)
      and (CompareText(Owner, ExpandConstant('{app}\{#MyAppExeName}')) = 0) then
      RegDeleteKeyIncludingSubkeys(HKEY_CURRENT_USER,'Software\Classes\*\shell\QingyanConvert');
  end;
end;
