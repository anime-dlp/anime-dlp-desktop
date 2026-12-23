; Скрипт Inno Setup 6 для Anime Downloader Desktop (GTK4 + libadwaita + libmpv + ffmpeg)
; Параметры передаются из CI/локальной сборки через /D:
;   ISCC.exe /DMyAppVersion=1.0.36 /DSourceDir=dist\AnimeDlpDesktop ^
;            /DOutputDir=dist /DOutputBaseFilename=AnimeDlp-Desktop-Windows-1.0.36-x64-Setup ^
;            /DIconFile=build\windows\AnimeDlpDesktop.ico packaging\windows\installer.iss

#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif

#ifndef SourceDir
  #define SourceDir "..\..\dist\AnimeDlpDesktop"
#endif

#ifndef OutputDir
  #define OutputDir "..\..\dist"
#endif

#ifndef OutputBaseFilename
  #define OutputBaseFilename "AnimeDlp-Desktop-Windows-" + MyAppVersion + "-x64-Setup"
#endif

#ifndef IconFile
  #define IconFile "..\..\build\windows\AnimeDlpDesktop.ico"
#endif

#define MyAppName "Anime Downloader"
#define MyAppPublisher "alttux"
#define MyAppURL "https://github.com/anime-dlp/anime-dlp-desktop"
#define MyAppExeRel "bin\AnimeDlpDesktop.exe"

[Setup]
AppId={{6D2F7A4E-8B1A-4D53-9C41-3C8C5B8B4F2A}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
DisableProgramGroupPage=yes
; Устанавливается без прав администратора в %LOCALAPPDATA%\Programs\Anime Downloader,
; но при желании пользователь может выбрать установку «Для всех пользователей» в Program Files.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutputDir}
OutputBaseFilename={#OutputBaseFilename}
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\{#MyAppExeRel}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
VersionInfoVersion={#MyAppVersion}.0
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
VersionInfoDescription={#MyAppName} Setup

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Очищаем старые бинарники/ресурсы при обновлении поверх прошлой версии
; (пользовательские данные хранятся в %APPDATA% и не затрагиваются).
Type: filesandordirs; Name: "{app}\bin"
Type: filesandordirs; Name: "{app}\lib"
Type: filesandordirs; Name: "{app}\share"
Type: filesandordirs; Name: "{app}\etc"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeRel}"; WorkingDir: "{app}\bin"; Comment: "Просмотр и скачивание аниме (GTK4 + libmpv)"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeRel}"; WorkingDir: "{app}\bin"; Tasks: desktopicon; Comment: "Просмотр и скачивание аниме (GTK4 + libmpv)"

[Run]
Filename: "{app}\{#MyAppExeRel}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
