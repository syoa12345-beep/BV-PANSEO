@echo off
REM ============================================================
REM BV_PANSEO (exe setup) - Copyright 2026 BV_korea. All rights reserved.
REM Copying, redistribution, sale, modification and reverse engineering
REM are prohibited without the author's written permission.
REM Original creator: BV_korea  https://www.youtube.com/@BV_korea
REM ============================================================
chcp 65001 >nul
setlocal
title BV_PANSEO setup (exe)
set "EXEURL=https://github.com/syoa12345-beep/BV-PANSEO/releases/latest/download/BV_PANSEO.exe"
set "BASE=https://raw.githubusercontent.com/syoa12345-beep/BV-PANSEO/main"
set "D=%LocalAppData%\BV_PANSEO"
set "SM=%AppData%\Microsoft\Windows\Start Menu\Programs\BV_PANSEO.lnk"
set "REG=HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\BV_PANSEO"
if /i "%~1"=="/uninstall" goto :uninstall
echo ============================================================
echo  BV_PANSEO  -  Copyright 2026 BV_korea. All rights reserved.
echo  No Python needed. Installs to %D%
echo ============================================================

echo [1/3] Closing the running BV_PANSEO (if any) ...
taskkill /f /im BV_PANSEO.exe >nul 2>nul
ping -n 3 127.0.0.1 >nul
if not exist "%D%" mkdir "%D%"

echo [2/3] Downloading (the exe is large, please wait) ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "try{[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri '%EXEURL%' -OutFile '%D%\BV_PANSEO.exe.dl'; Move-Item -Force '%D%\BV_PANSEO.exe.dl' '%D%\BV_PANSEO.exe'}catch{ Write-Host $_.Exception.Message; exit 1 }"
if errorlevel 1 ( echo Download failed: BV_PANSEO.exe - check internet connection and the GitHub release. & pause & exit /b 1 )
if not exist "%D%\BV_PANSEO.exe" ( echo Failed to create BV_PANSEO.exe & pause & exit /b 1 )
powershell -NoProfile -ExecutionPolicy Bypass -Command "try{[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri '%BASE%/BV_PANSEO.ico' -OutFile '%D%\BV_PANSEO.ico'}catch{}" >nul 2>nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "try{[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri '%BASE%/BV_PANSEO_manual.pdf' -OutFile '%D%\BV_PANSEO_manual.pdf'}catch{}" >nul 2>nul
if /i not "%~dp0"=="%D%\" copy /y "%~f0" "%D%\BV_PANSEO_setup.bat" >nul

echo [3/3] Registering in Windows...
set "PSC=$s=New-Object -ComObject WScript.Shell; $d=[Environment]::GetFolderPath('Desktop'); foreach($p in @($env:SM,(Join-Path $d 'BV_PANSEO.lnk'))){ $l=$s.CreateShortcut($p); $l.TargetPath=$env:D+'\BV_PANSEO.exe'; $l.WorkingDirectory=$env:D; $l.IconLocation=$env:D+'\BV_PANSEO.exe,0'; $l.Save() }"
powershell -NoProfile -ExecutionPolicy Bypass -Command "%PSC%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$m=Join-Path $env:D 'BV_PANSEO_manual.pdf'; if(Test-Path $m){ $n='BV_PANSEO '+(-join [char[]](0xC0AC,0xC6A9,0xC124,0xBA85,0xC11C)); $s=New-Object -ComObject WScript.Shell; $l=$s.CreateShortcut((Join-Path (Split-Path $env:SM) ($n+'.lnk'))); $l.TargetPath=$m; $l.Save() }"
reg add "%REG%" /v DisplayName /d "BV_PANSEO" /f >nul
reg add "%REG%" /v DisplayIcon /d "%D%\BV_PANSEO.exe" /f >nul
reg add "%REG%" /v Publisher /d "BV_korea" /f >nul
reg add "%REG%" /v Comments /d "Copyright 2026 BV_korea. All rights reserved." /f >nul
reg add "%REG%" /v URLInfoAbout /d "https://www.youtube.com/@BV_korea" /f >nul
reg add "%REG%" /v InstallLocation /d "%D%" /f >nul
reg add "%REG%" /v UninstallString /d "\"%D%\BV_PANSEO_setup.bat\" /uninstall" /f >nul
reg add "%REG%" /v NoModify /t REG_DWORD /d 1 /f >nul
reg add "%REG%" /v NoRepair /t REG_DWORD /d 1 /f >nul

start "" "%D%\BV_PANSEO.exe"
exit /b 0

:uninstall
taskkill /f /im BV_PANSEO.exe >nul 2>nul
ping -n 3 127.0.0.1 >nul
del /q "%SM%" >nul 2>nul
for /f "delims=" %%i in ('powershell -NoProfile -Command "[Environment]::GetFolderPath('Desktop')"') do del /q "%%i\BV_PANSEO.lnk" >nul 2>nul
reg delete "%REG%" /f >nul 2>nul
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v BV_PANSEO /f >nul 2>nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "$n='BV_PANSEO '+(-join [char[]](0xC0AC,0xC6A9,0xC124,0xBA85,0xC11C)); Remove-Item -ErrorAction SilentlyContinue -LiteralPath (Join-Path (Split-Path $env:SM) ($n+'.lnk'))" >nul 2>nul
start "" /min cmd /c "ping -n 3 127.0.0.1 >nul & rmdir /s /q "%D%""
exit /b 0
