@echo off
chcp 65001 >nul
setlocal
title {{GAME_NAME}} VR Mod - One-Click Uninstaller
echo ============================================================
echo   {{GAME_NAME}} VR Mod (v{{MOD_VERSION}})
echo   One-Click Uninstaller / 一键卸载程序
echo ============================================================
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\uninstall.ps1" %*
set "EXIT_CODE=%ERRORLEVEL%"
echo.
if "%EXIT_CODE%"=="0" (
    echo [OK] Uninstall finished cleanly. / 卸载已完成。
) else (
    echo [ERROR] Uninstaller exited with code %EXIT_CODE%. / 卸载未完成（错误码：%EXIT_CODE%）。
)
echo.
pause
exit /b %EXIT_CODE%
