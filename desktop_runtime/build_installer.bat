@echo off
title PixelMate - Build Installer

echo ============================================
echo   PixelMate - Build PixelMateSetup.exe
echo ============================================
echo.
echo This wraps dist\PixelMate.exe (built by build_exe.bat) into a full
echo Windows installer wizard using Inno Setup.
echo.
echo This step only needs to be run by YOU (the developer) once, on a
echo Windows machine. End users only ever see the PixelMateSetup.exe this
echo produces - they never see this script or Inno Setup itself.
echo.

set "ROOT=%~dp0"
set "ROOT=%ROOT:~0,-1%"

if not exist "%ROOT%\dist\PixelMate.exe" (
    echo [ERROR] dist\PixelMate.exe was not found.
    echo Run build_exe.bat first to build it.
    echo.
    pause
    exit /b 1
)

rem Locate the Inno Setup command-line compiler (ISCC.exe). Checks the
rem two standard install locations before giving up and asking the
rem user to install it.
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"

if "%ISCC%"=="" (
    echo [ERROR] Inno Setup was not found on this computer.
    echo.
    echo Please install it (free) from:
    echo     https://jrsoftware.org/isdl.php
    echo.
    echo Then run this script again.
    echo.
    pause
    exit /b 1
)

echo [1/1] Compiling the installer (this takes a few seconds)...
"%ISCC%" "%ROOT%\installer.iss"
if errorlevel 1 (
    echo.
    echo [ERROR] Inno Setup reported a build failure - scroll up to see why.
    pause
    exit /b 1
)

echo.
echo ============================================
echo   Installer built successfully!
echo ============================================
echo.
echo   installer_output\PixelMateSetup.exe
echo.
echo This is the ONLY file you need to share with users. Double-clicking
echo it walks them through a normal install wizard - no Python, no
echo console window, no manual steps.
echo.
pause
