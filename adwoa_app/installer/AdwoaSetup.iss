; Adwoa installer script — compile this with Inno Setup (free, jrsoftware.org) to get
; a real AdwoaSetup.exe. See INSTALLER.md in this same folder for the one-time steps.
;
; What it does: copies the whole adwoa_app folder to the chosen machine, creates a
; Desktop + Start Menu shortcut called "Adwoa", and offers to run the one-time setup
; (install.bat) right after installing.

#define MyAppName "Adwoa"
#define MyAppVersion "1.0"

[Setup]
AppName={#MyAppName}
AppVersion={#MyAppVersion}
; Installs under the current user's own folder — no admin rights needed, since this is a
; personal tool, not something that needs to be shared across every user on the machine.
DefaultDirName={userappdata}\Adwoa
DefaultGroupName=Adwoa
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=AdwoaSetup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; model\adwoa_lora is tens of MB of real weights, not source code — still fine to bundle,
; just means this .exe itself will be a similarly sized file once compiled.
ArchitecturesAllowed=x64

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
; Everything one level up (server.py, requirements.txt, model\adwoa_lora\, install.bat,
; run.bat, README.md) gets bundled, except this installer folder itself.
Source: "..\*"; DestDir: "{app}"; Excludes: "installer\*,.venv\*"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Adwoa"; Filename: "{app}\run.bat"; WorkingDir: "{app}"; IconFilename: "{sys}\shell32.dll"; IconIndex: 13
Name: "{userdesktop}\Adwoa"; Filename: "{app}\run.bat"; WorkingDir: "{app}"; IconFilename: "{sys}\shell32.dll"; IconIndex: 13

[Run]
; Offers one-time setup right after install finishes — opens its own window so you can
; watch it install packages (needs internet, downloads the ~3 GB base model later on first run).
Filename: "{app}\install.bat"; WorkingDir: "{app}"; Description: "Set up Adwoa now (first time only, needs internet)"; Flags: postinstall shellexec skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\.venv"
