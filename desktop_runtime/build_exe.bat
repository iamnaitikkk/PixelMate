@echo off
title PixelMate - Build .exe

echo ============================================
echo   PixelMate - Build companion.exe
echo ============================================
echo.
echo This builds companion.py into a single standalone PixelMate.exe
echo using PyInstaller, bundling Python itself so end users never need
echo to install Python separately.
echo.
echo This step only needs to be run by YOU (the developer) once, on a
echo Windows machine with your venv set up. End users just run the
echo installer this produces - they never see this script.
echo.

set "ROOT=%~dp0"
set "ROOT=%ROOT:~0,-1%"

if not exist "%ROOT%\venv\Scripts\python.exe" (
    echo [ERROR] No virtual environment found at venv\
    echo Run setup.bat first to create it and install dependencies.
    echo.
    pause
    exit /b 1
)

echo [1/3] Installing PyInstaller and Pillow into the venv...
"%ROOT%\venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
"%ROOT%\venv\Scripts\python.exe" -m pip install pyinstaller --quiet
"%ROOT%\venv\Scripts\python.exe" -m pip install -r "%ROOT%\requirements.txt" --quiet
if errorlevel 1 (
    echo [ERROR] Failed to install build dependencies.
    pause
    exit /b 1
)

echo [2/3] Generating the app icon...
"%ROOT%\venv\Scripts\python.exe" -m pip install Pillow --quiet
"%ROOT%\venv\Scripts\python.exe" "%ROOT%\make_icon.py"
if errorlevel 1 (
    echo [ERROR] Icon generation failed.
    pause
    exit /b 1
)

echo [3/3] Building PixelMate.exe (this can take a couple of minutes)...
rmdir /s /q "%ROOT%\build" >nul 2>&1
rmdir /s /q "%ROOT%\dist" >nul 2>&1
"%ROOT%\venv\Scripts\pyinstaller.exe" "%ROOT%\PixelMate.spec" --noconfirm --clean
if errorlevel 1 (
    echo.
    echo [ERROR] Build failed - scroll up to see what PyInstaller reported.
    pause
    exit /b 1
)

echo.
echo ============================================
echo   Build complete!
echo ============================================
echo.
echo   dist\PixelMate.exe  has been created.
echo.
echo Next step: run build_installer.bat to wrap this into a proper
echo PixelMateSetup.exe installer (requires Inno Setup - see that
echo script for a download link if you don't have it yet).
echo.
pause
