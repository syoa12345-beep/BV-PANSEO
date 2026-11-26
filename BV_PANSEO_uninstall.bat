@echo off
REM ============================================================
REM BV_PANSEO uninstall - Copyright 2026 BV_korea. All rights reserved.
REM ============================================================
chcp 65001 >nul
setlocal
title BV_PANSEO uninstall
set "D=%LocalAppData%\BV_PANSEO"
set "PROG=%AppData%\Microsoft\Windows\Start Menu\Programs"
set "REG=HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\BV_PANSEO"
echo ============================================================
echo  BV_PANSEO will be removed from this PC.
echo  (Your saved recordings and captures are NOT deleted.)
echo ============================================================
choice /c YN /m "Remove BV_PANSEO now"
if errorlevel 2 ( echo Cancelled. & pause & exit /b 0 )

echo Closing BV_PANSEO ...
powershell -NoProfile -Command "$k='BV_PAN'+'SEO'; Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.Name -notmatch '^(powershell|pwsh|cmd|conhost)\.exe$' -and $_.CommandLine -like ('*'+$k+'*.pyw*') -and $_.CommandLine -notlike '*GITHUB*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>nul
ping -n 3 127.0.0.1 >nul

echo Removing shortcuts ...
del /q "%PROG%\BV_PANSEO.lnk" >nul 2>nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "$n='BV_PANSEO '+(-join [char[]](0xC0AC,0xC6A9,0xC124,0xBA85,0xC11C)); Remove-Item -ErrorAction SilentlyContinue -LiteralPath (Join-Path $env:PROG ($n+'.lnk')); Remove-Item -ErrorAction SilentlyContinue -LiteralPath (Join-Path ([Environment]::GetFolderPath('Desktop')) 'BV_PANSEO.lnk')" >nul 2>nul

echo Removing Windows entries ...
reg delete "%REG%" /f >nul 2>nul
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v BV_PANSEO /f >nul 2>nul

echo Removing program files ...
if exist "%D%" rmdir /s /q "%D%"
if exist "%D%" (
  echo Some files could not be removed. Close BV_PANSEO and run this file again.
) else (
  echo.
  echo BV_PANSEO has been removed.
)
pause
exit /b 0
