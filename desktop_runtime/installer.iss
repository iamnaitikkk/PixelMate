; installer.iss - Inno Setup script for PixelMate.
;
; This produces a single, double-clickable PixelMateSetup.exe with a
; standard Windows installer wizard (Welcome -> License -> Choose folder
; -> Choose options -> Install -> Finish). End users never see Python,
; pip, or a console window at any point.
;
; HOW TO BUILD (do this once, on your own Windows machine):
;   1. Run build_exe.bat first - it produces dist\PixelMate.exe
;   2. Install Inno Setup (free): https://jrsoftware.org/isdl.php
;   3. Right-click this file -> "Compile" (or open it in the Inno Setup
;      Compiler and press Ctrl+F9)
;   4. The finished installer appears at: installer_output\PixelMateSetup.exe
;
; That PixelMateSetup.exe is the only file you need to share with users.

#define MyAppName "PixelMate"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "PixelMate"
#define MyAppExeName "PixelMate.exe"

[Setup]
; A fixed GUID that uniquely identifies this app to Windows (lets the
; installer detect/upgrade a previous install instead of duplicating it).
; Generated once for this project - do not reuse it for a different app.
AppId={{7C6F3E1A-9B2D-4E5C-8F6A-2D4B7C9E1F30}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
; No admin rights required - installs to the current user's own Program
; Files-equivalent folder (AppData\Local\Programs) rather than the
; system-wide Program Files, so no UAC prompt is needed.
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=installer_output
OutputBaseFilename=PixelMateSetup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=assets\pixelmate.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
; Unchecked by default so installing PixelMate never silently changes
; Windows startup behavior without the user explicitly opting in.
Name: "startupicon"; Description: "Start {#MyAppName} automatically when I log into Windows"; Flags: unchecked
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
; The single bundled .exe produced by build_exe.bat / PyInstaller - this
; already contains Python itself and every dependency, so this is the
; only file that needs to ship.
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
; The Startup folder is the same "run automatically at login" mechanism
; setup.bat used previously - Inno Setup has a built-in constant for it,
; so no manual VBScript shortcut-generation is needed here.
Name: "{userstartup}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: startupicon

[Run]
; Offers a checkbox on the final wizard page to launch PixelMate
; immediately after Install finishes - standard Windows installer
; behavior, and skipped automatically for silent/unattended installs.
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName} now"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Removes the startup shortcut on uninstall even if the "startupicon"
; task's own cleanup somehow doesn't catch it (belt-and-braces - Inno
; Setup normally removes [Icons] entries automatically, but this makes
; the intent explicit and survives manual edits to this script later).
Type: files; Name: "{userstartup}\{#MyAppName}.lnk"
