; bisect minimal
#ifndef MyAppVersion
  #error need version
#endif
#ifndef OutputDir
  #define OutputDir ..\dist
#endif
[Setup]
AppId={{D732A180-D77C-4C9B-9EED-287CF183D7D4}
AppName=Qingyan
AppVersion={#MyAppVersion}
DefaultDirName={localappdata}\Programs\Qingyan
DefaultGroupName=Qingyan
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#OutputDir}
OutputBaseFilename=Qingyan-v{#MyAppVersion}-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
[Languages]
Name: "chinesesimplified"; MessagesFile: "ChineseSimplified.isl"
[Files]
Source: "..\dist\clipmini.exe"; DestDir: "{app}"; Flags: ignoreversion
