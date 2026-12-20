@echo off
setlocal EnableExtensions
chcp 65001 >nul 2>&1

title SZU AI (IEEE Honors) Class Affairs Platform Launcher

set "SCRIPT_DIR=%~dp0"
set "PS_SCRIPT=%SCRIPT_DIR%start_windows.ps1"

if not exist "%PS_SCRIPT%" (
    echo [ERROR] Launcher script not found: "%PS_SCRIPT%"
    pause
    exit /b 1
)

where powershell >nul 2>&1
if errorlevel 1 (
    where pwsh >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] PowerShell was not found in PATH.
        echo         Please install PowerShell or run: python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
        pause
        exit /b 1
    )
    pwsh -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%" %*
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%" %*
)

set "EXIT_CODE=%ERRORLEVEL%"
if not "%EXIT_CODE%"=="0" (
    echo.
    echo [WARN] Launcher exited with code %EXIT_CODE%. Please review the output above.
    echo %CMDCMDLINE% | find /I "/c" >nul 2>&1
    if not errorlevel 1 pause
)

endlocal & exit /b %EXIT_CODE%
