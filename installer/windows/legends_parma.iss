; Установщик «Легенды Пармы» для Windows (Inno Setup 6.x).
; Сборка: ISCC.exe installer\windows\legends_parma.iss
; Исходная папка: release\legends_parma\ (создаётся build.py, сборка --onedir).
; Установка без прав администратора в профиль пользователя.
; Тихая установка: legends_parma_setup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
; Тихое удаление: unins000.exe /VERYSILENT /SUPPRESSMSGBOXES

#define AppName "Легенды Пармы"
#define AppExeName "legends_parma.exe"
#define AppVersion "1.0.0"
#define AppPublisher "Легенды Пармы"

[Setup]
AppId={{B4E7C2A1-5D3F-4C8E-9A61-7F2D0E9B1C35}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={userpf}\LegendsParma
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\release
OutputBaseFilename=legends_parma_setup
SetupIconFile=..\..\icons\logo.ico
UninstallDisplayIcon={app}\{#AppExeName}
UninstallDisplayName={#AppName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать значок на рабочем столе"; GroupDescription: "Дополнительно:"; Flags: unchecked

[Files]
Source: "..\..\release\legends_parma\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{group}\Удалить {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Запустить {#AppName}"; Flags: nowait postinstall skipifsilent
