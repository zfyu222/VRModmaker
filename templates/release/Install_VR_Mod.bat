@echo off
chcp 65001 >nul
setlocal
title {{GAME_NAME}} VR Mod - One-Click Installer
echo ============================================================
echo   {{GAME_NAME}} VR Mod (v{{MOD_VERSION}})
echo   One-Click Installer / 一键安装程序
echo ============================================================
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install.ps1" %*
set "EXIT_CODE=%ERRORLEVEL%"
echo.
if "%EXIT_CODE%"=="0" (
    echo [OK] Finished successfully. / 操作已完成。
) else (
    echo [ERROR] Installer exited with code %EXIT_CODE%. / 安装未完成（错误码：%EXIT_CODE%）。
)
echo.
pause
exit /b %EXIT_CODE%
