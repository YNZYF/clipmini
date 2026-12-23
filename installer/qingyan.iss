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
  #define SourceExe ..\dist\clipmini.exe
#endif
#ifndef OutputDir
  #define OutputDir ..\dist
#endif

#define MyAppName 轻延
#define MyAppExeName clipmini.exe
#define MyAppPublisher YNZYF
#define MyAppURL https://github.com/YNZYF/clipmini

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
