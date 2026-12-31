@echo off
title TinyWhisper Setup
echo.
echo Starting TinyWhisper easy setup...
echo Please wait a moment while we check everything on your PC.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1"
if errorlevel 1 (
    echo.
    echo Something went wrong. Please take a screenshot of this window and send it over.
    echo.
    pause
)
