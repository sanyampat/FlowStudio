; Compile with Inno Setup 6.3 or later. Source paths relative to this file.
#define AppVersion "1.0.2"
[Setup]
AppId={{D1249473-99E1-472B-A05C-B3ED99AD70D4}
AppName=FLOW Studio
AppVersion={#AppVersion}
AppVerName=FLOW Studio {#AppVersion}
AppPublisher=FLOW Studio
DefaultDirName={localappdata}\Programs\FLOW Studio
DefaultGroupName=FLOW Studio
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible and not arm64
ArchitecturesInstallIn64BitMode=x64compatible and not arm64
MinVersion=10.0
AppMutex=Local\FlowStudio.XSSeries.InstallGuard
CloseApplications=no
RestartApplications=no
OutputDir=..\release
OutputBaseFilename=FLOW_Studio_1.0.2_Setup_x64
SetupIconFile=..\assets\flow.ico
UninstallDisplayIcon={app}\FlowStudio.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
VersionInfoVersion=1.0.2.0
InfoBeforeFile=INSTALL_NOTICE.txt
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked
[Files]
Source: "..\dist\FlowStudio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{userprograms}\FLOW Studio\FLOW Studio"; Filename: "{app}\FlowStudio.exe"; WorkingDir: "{app}"
Name: "{userprograms}\FLOW Studio\Driver setup guide"; Filename: "{app}\SETUP_DRIVER.md"
Name: "{userdesktop}\FLOW Studio"; Filename: "{app}\FlowStudio.exe"; WorkingDir: "{app}"; Tasks: desktopicon
[Run]
Filename: "{app}\FlowStudio.exe"; Description: "Launch FLOW Studio and set up required components"; Flags: nowait postinstall skipifsilent
[Code]
// Never remove a startup entry belonging to an older/source installation.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Command, ExePath: String;
begin
  if CurUninstallStep = usUninstall then begin
    ExePath := ExpandConstant('{app}\FlowStudio.exe');
    if RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'FLOW Studio', Command) then begin
      if (CompareText(Command, '"' + ExePath + '" --autostart') = 0) or
         (CompareText(Command, ExePath + ' --autostart') = 0) then
        RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'FLOW Studio');
    end;
  end;
end;
