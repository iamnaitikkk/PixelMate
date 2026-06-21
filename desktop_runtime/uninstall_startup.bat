@echo off
title PixelMate - Remove from Startup

set "SHORTCUT=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\PixelMate.lnk"

echo ============================================
echo   PixelMate - Remove from Startup
echo ============================================
echo.

if exist "%SHORTCUT%" (
    del "%SHORTCUT%"
    echo PixelMate has been removed from Windows startup.
    echo It will no longer start automatically when you log in.
) else (
    echo PixelMate was not set to start automatically ^(nothing to remove^).
)

echo.
echo Note: this only stops PixelMate from auto-starting.
echo If PixelMate is currently running, right-click its icon in the
echo notification area ^(bottom-right, near the clock^) and choose
echo "Quit PixelMate" to close it right now.
echo.
pause
