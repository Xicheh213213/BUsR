[Setup]
AppName=BUsR
AppVersion=1.0
AppPublisher=BUsR
DefaultDirName={autopf}\BUsR
DefaultGroupName=BUsR
OutputBaseFilename=BUsR_Setup
OutputDir=installer_output
Compression=lzma
SolidCompression=yes
WizardStyle=modern
SetupIconFile=favicon.ico
UninstallDisplayIcon={app}\BUsR.exe
PrivilegesRequired=admin
DisableDirPage=no

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Desktop shortcut"

[Files]
Source: "dist\BUsR\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\BUsR"; Filename: "{app}\BUsR.exe"
Name: "{group}\Uninstall BUsR"; Filename: "{uninstallexe}"
Name: "{commondesktop}\BUsR"; Filename: "{app}\BUsR.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\BUsR.exe"; Description: "Launch BUsR"; Flags: nowait postinstall skipifsilent
