@echo off
chcp 65001 >nul 2>nul
title Gemini Jewelry Auto
cd /d "%~dp0"

echo ==========================================
echo   Gemini Jewelry Design Automation
echo ==========================================
echo.

:: Check Chrome debug port
netstat -ano 2>nul | findstr ":9222" >nul 2>&1
if %errorlevel% neq 0 goto START_CHROME
echo [OK] Chrome debug port 9222 detected.
goto RUN_SCRIPT

:START_CHROME
echo [INFO] Chrome debug port not found, launching Chrome...
echo.

set "CHROME_PATH="
if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" set "CHROME_PATH=C:\Program Files\Google\Chrome\Application\chrome.exe"
if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" set "CHROME_PATH=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"

if "%CHROME_PATH%"=="" (
    echo [ERROR] Chrome not found! Please start Chrome manually:
    echo   chrome.exe --remote-debugging-port=9222
    echo   Then visit gemini.google.com and login.
    echo.
    pause
    exit /b 1
)

start "" "%CHROME_PATH%" --remote-debugging-port=9222 --user-data-dir="%TEMP%\chrome_gemini_debug" https://gemini.google.com/app
echo [INFO] Chrome launched. Please login to Google and open Gemini.
echo [INFO] Press any key when ready...
echo.
pause

:RUN_SCRIPT
echo.
echo Starting automation...
echo.
python "%~dp0gemini_auto.py" %*
echo.
echo Done. Press any key to exit.
pause
