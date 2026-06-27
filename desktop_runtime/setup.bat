@echo off
setlocal EnableDelayedExpansion
title PixelMate Setup

echo ============================================
echo   PixelMate Desktop Companion - Setup
echo ============================================
echo.

rem -- Locate this script's own folder (so setup works no matter where the
rem    PixelMate folder is copied to) --------------------------------------
set "SCRIPT_DIR=%~dp0"
set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"
rem ROOT = one level up from desktop_runtime (the extracted zip root where config.json lives)
for %%I in ("%SCRIPT_DIR%") do set "ROOT=%%~dpI"
set "ROOT=%ROOT:~0,-1%"

rem -- Step 1: Make sure Python is installed -----------------------------
where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python was not found on this computer.
    echo.
    echo Please install Python 3.10 or newer from:
    echo     https://www.python.org/downloads/
    echo.
    echo IMPORTANT: During install, check the box that says
    echo "Add python.exe to PATH" - then run this setup again.
    echo.
    pause
    exit /b 1
)

echo [1/5] Python found.

rem -- Step 2: Create a virtual environment (only if a WORKING one doesn't
rem    already exist) --------------------------------------------------------
rem A venv's python.exe is a small launcher that internally points back at
rem the Python installation it was created from (recorded in
rem venv\pyvenv.cfg). If that original Python install is later
rem uninstalled, moved, or replaced by a different version, the launcher
rem file itself still exists on disk -- so a plain "if exist" check would
rem wrongly treat the venv as fine -- but it can no longer actually run.
rem We test it for real by running --version and checking the exit code,
rem and rebuild from scratch if that fails.
set "NEED_NEW_VENV=0"
if not exist "%ROOT%\venv\Scripts\python.exe" (
    set "NEED_NEW_VENV=1"
) else (
    "%ROOT%\venv\Scripts\python.exe" --version >nul 2>&1
    if errorlevel 1 (
        echo [2/5] Existing virtual environment is broken ^(its Python install was likely removed/changed^) - rebuilding it...
        rmdir /s /q "%ROOT%\venv" >nul 2>&1
        set "NEED_NEW_VENV=1"
    )
)

if "!NEED_NEW_VENV!"=="1" (
    echo [2/5] Creating a virtual environment...
    python -m venv "%ROOT%\venv"
    if errorlevel 1 (
        echo [ERROR] Could not create the virtual environment.
        pause
        exit /b 1
    )
) else (
    echo [2/5] Virtual environment already exists, skipping.
)

rem -- Step 3: Install dependencies into the venv -------------------------
echo [3/5] Installing dependencies (this can take a minute)...
"%ROOT%\venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
"%ROOT%\venv\Scripts\python.exe" -m pip install -r "%SCRIPT_DIR%\requirements.txt" --quiet
if errorlevel 1 (
    echo [ERROR] Dependency installation failed. Check your internet connection and try again.
    pause
    exit /b 1
)

rem -- Step 4: Build a silent launcher using pythonw (no console window) ----
echo [4/5] Building the silent launcher...

> "%ROOT%\launch_silent.vbs" (
    echo Set objShell = CreateObject^("WScript.Shell"^)
    echo objShell.CurrentDirectory = "%ROOT%"
    echo pythonExe = "%ROOT%\venv\Scripts\pythonw.exe"
    echo scriptPath = "%ROOT%\launcher.py"
    echo objShell.Run Chr^(34^) ^& pythonExe ^& Chr^(34^) ^& " " ^& Chr^(34^) ^& scriptPath ^& Chr^(34^), 0, False
)

rem -- Also write a debug launcher that shows errors in a console window ----
> "%ROOT%\launch_debug.bat" (
    echo @echo off
    echo cd /d "%ROOT%"
    echo "%ROOT%\venv\Scripts\python.exe" "%ROOT%\launcher.py"
    echo pause
)

rem -- Step 5: Register PixelMate to start automatically at login by
rem    placing a shortcut to the silent launcher in the user's Startup
rem    folder. Anything in this folder runs automatically every time the
rem    user logs into Windows - this is the standard, supported way to
rem    auto-start an app (no registry editing required). -----------------
echo [5/5] Adding PixelMate to Windows startup...

set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "SHORTCUT=%STARTUP_DIR%\PixelMate.lnk"

> "%TEMP%\pixelmate_make_shortcut.vbs" (
    echo Set oWS = WScript.CreateObject^("WScript.Shell"^)
    echo sLinkFile = "%SHORTCUT%"
    echo Set oLink = oWS.CreateShortcut^(sLinkFile^)
    echo oLink.TargetPath = "%ROOT%\launch_silent.vbs"
    echo oLink.WorkingDirectory = "%ROOT%"
    echo oLink.WindowStyle = 7
    echo oLink.Description = "PixelMate Desktop Companion"
    echo oLink.IconLocation = "%ROOT%\venv\Scripts\pythonw.exe, 0"
    echo oLink.Save
)
cscript //nologo "%TEMP%\pixelmate_make_shortcut.vbs"
del "%TEMP%\pixelmate_make_shortcut.vbs" >nul 2>&1

echo.
echo ============================================
echo   Setup complete!
echo ============================================
echo.
echo PixelMate will now start automatically every time you log in.
echo.
echo Starting PixelMate now for the first time...
wscript "%ROOT%\launch_silent.vbs"

echo.
echo PixelMate is running! Look for it on your screen.
echo.
echo HOW TO CLOSE PIXELMATE:
echo   Look at the bottom-right corner of your screen, near the clock
echo   (where Wi-Fi / Bluetooth / battery icons are shown).
echo   You may need to click the small up-arrow (^^) to see hidden icons.
echo   Right-click the PixelMate icon there and choose "Quit PixelMate".
echo.
echo To stop PixelMate from starting automatically in the future, delete:
echo   %SHORTCUT%
echo.
pause
