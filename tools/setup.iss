; The installer. Compiled by tools/build.py, which passes Version and Source.
[Setup]
AppId={{7B0C3B0E-5B0B-4F0B-9C55-3E1B6A2D91F4}
AppName=ScreenTune
AppVersion={#Version}
AppVerName=ScreenTune {#Version}
AppPublisher=Golthan
AppPublisherURL=https://github.com/golthan/ScreenColorAdjustmentApp
VersionInfoVersion={#Version}
AppMutex=Golthan.ScreenTune
PrivilegesRequired=lowest
MinVersion=10.0
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DefaultDirName={autopf}\ScreenTune
DisableProgramGroupPage=yes
OutputBaseFilename=ScreenTune-{#Version}-setup
SetupIconFile=..\app\icon.ico
UninstallDisplayIcon={app}\ScreenTune.exe
WizardStyle=modern
SolidCompression=yes

[Tasks]
Name: startmenu; Description: "Add to the Start menu"
Name: desktop; Description: "Add to the desktop"; Flags: unchecked

[InstallDelete]
; An update must not leave parts of the old version behind.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
; The same names as in app/shortcuts.py, so the tick boxes in the app show and switch these.
Name: "{autoprograms}\ScreenTune"; Filename: "{app}\ScreenTune.exe"; Tasks: startmenu
Name: "{autodesktop}\ScreenTune"; Filename: "{app}\ScreenTune.exe"; Tasks: desktop

[Run]
Filename: "{app}\ScreenTune.exe"; Description: "Open ScreenTune"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  Code: Integer;
begin
  if Step <> usUninstall then exit;
  if Exec(ExpandConstant('{app}\ScreenTune.exe'), '--uninstall', '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0) then exit;
  if SuppressibleMsgBox('The original colors could not be restored on every display. Remove ScreenTune anyway?',
                        mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDYES) = IDNO then Abort;
end;
