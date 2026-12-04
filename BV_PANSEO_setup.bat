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
set "ZIPURL=https://github.com/syoa12345-beep/BV-PANSEO/releases/latest/download/BV_PANSEO_win.zip"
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

echo [2/3] Downloading (please wait) ...
set "ZIP=%D%\_dl.zip"
del /q "%ZIP%" >nul 2>nul
if /i "%~dp0"=="%D%\" goto :download
if not exist "%~dp0BV_PANSEO_win.zip" goto :download
echo Using BV_PANSEO_win.zip next to this file.
copy /y "%~dp0BV_PANSEO_win.zip" "%ZIP%" >nul
goto :unpack
:download
curl.exe -L --fail --retry 3 --retry-delay 2 -o "%ZIP%" "%ZIPURL%"
if errorlevel 1 ( echo Download failed - check internet connection and the GitHub release. & pause & exit /b 1 )
:unpack
echo Unpacking ...
if exist "%D%\_new" rmdir /s /q "%D%\_new"
powershell -NoProfile -ExecutionPolicy Bypass -Command "try{$ProgressPreference='SilentlyContinue'; Expand-Archive -LiteralPath $env:ZIP -DestinationPath ($env:D+'\_new') -Force}catch{ Write-Host $_.Exception.Message; exit 1 }"
if errorlevel 1 ( echo Unpack failed. & pause & exit /b 1 )
if not exist "%D%\_new\BV_PANSEO.exe" ( echo The zip file is not correct. & pause & exit /b 1 )
if not exist "%D%\_new\_internal" ( echo The zip file is not correct. & pause & exit /b 1 )
if exist "%D%\_internal" rmdir /s /q "%D%\_internal"
if exist "%D%\_internal" ( echo Could not replace the old files. Close BV_PANSEO and run again. & pause & exit /b 1 )
move /y "%D%\_new\_internal" "%D%\_internal" >nul
move /y "%D%\_new\BV_PANSEO.exe" "%D%\BV_PANSEO.exe" >nul
if errorlevel 1 ( echo Could not replace BV_PANSEO.exe & pause & exit /b 1 )
rmdir /s /q "%D%\_new"
del /q "%ZIP%" >nul 2>nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "try{[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri '%BASE%/BV_PANSEO.ico' -OutFile '%D%\BV_PANSEO.ico'}catch{}" >nul 2>nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "try{[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri '%BASE%/BV_PANSEO_manual.pdf' -OutFile '%D%\BV_PANSEO_manual.pdf'}catch{}" >nul 2>nul
if /i not "%~dp0"=="%D%\" copy /y "%~f0" "%D%\BV_PANSEO_setup.bat" >nul

echo [3/3] Registering in Windows... (a save-folder window will open, please choose a folder)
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

REM choose save folder (only the first time)
powershell -NoProfile -ExecutionPolicy Bypass -Command "Add-Type -AssemblyName System.Windows.Forms; $k='HKCU:\Software\panseo\rec'; $o=(Get-ItemProperty -Path $k -ErrorAction SilentlyContinue).out_set; if(-not $o){ $f=New-Object System.Windows.Forms.FolderBrowserDialog; $f.Description=-join [char[]](0xB179,0xD654,0xB7,0xCEA1,0xCCD0,0xB7,0xD310,0xC11C,0x20,0xD30C,0xC77C,0xC744,0x20,0xC800,0xC7A5,0xD560,0x20,0xD3F4,0xB354,0xB97C,0x20,0xC120,0xD0DD,0xD558,0xC138,0xC694,0x20,0x28,0xC548,0xC5D0,0x20,0xCEA1,0xCCD0,0x2F,0xB179,0xD654,0x2F,0xD310,0xC11C,0x20,0xD3F4,0xB354,0xAC00,0x20,0xC790,0xB3D9,0xC73C,0xB85C,0x20,0xB9CC,0xB4E4,0xC5B4,0xC9D1,0xB2C8,0xB2E4,0x29); $f.ShowNewFolderButton=$true; $f.SelectedPath=[Environment]::GetFolderPath('MyVideos'); $t=New-Object System.Windows.Forms.Form; $t.TopMost=$true; $t.ShowInTaskbar=$false; $t.StartPosition='CenterScreen'; $t.Size=New-Object System.Drawing.Size(1,1); $t.Show(); if($f.ShowDialog($t) -eq 'OK'){ New-Item -Path $k -Force | Out-Null; Set-ItemProperty -Path $k -Name out -Value $f.SelectedPath; Set-ItemProperty -Path $k -Name out_set -Value 1 } }" >nul 2>nul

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
