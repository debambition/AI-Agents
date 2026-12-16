@echo off
setlocal
title Dutch-CoEducator
cd /d "%~dp0"
echo Copilot sign-in runs automatically when needed. Use start.bat --login to sign in again.
where py >nul 2>&1
if not errorlevel 1 (
    py -3 "scripts\start_project.py" %*
) else (
    where python >nul 2>&1
    if errorlevel 1 (
        echo ERROR: Python 3.11 or newer is required. Install it from https://www.python.org/downloads/windows/
        pause
        exit /b 1
    )
    python "scripts\start_project.py" %*
)
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" (
    echo.
    echo Dutch-CoEducator startup failed. See the error above.
    pause
)
exit /b %RESULT%
