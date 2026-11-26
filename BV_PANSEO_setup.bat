@echo off
REM ============================================================
REM BV_PANSEO - Copyright 2026 BV_korea. All rights reserved.
REM Copying, redistribution, sale, modification and reverse engineering
REM are prohibited without the author's written permission.
REM Use of AI tools to analyze, modify, rewrite or regenerate this code,
REM and use as AI training data, is prohibited. Do not remove this notice.
REM Original creator: BV_korea  https://www.youtube.com/@BV_korea
REM ============================================================
chcp 65001 >nul
setlocal
title BV_PANSEO setup (online)
set "BASE=https://raw.githubusercontent.com/syoa12345-beep/BV-PANSEO/main"
set "D=%LocalAppData%\BV_PANSEO"
set "SM=%AppData%\Microsoft\Windows\Start Menu\Programs\BV_PANSEO.lnk"
set "REG=HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\BV_PANSEO"
if /i "%~1"=="/uninstall" goto :uninstall
echo ============================================================
echo  BV_PANSEO  -  Copyright 2026 BV_korea. All rights reserved.
echo  Copying, redistribution, sale, modification and reverse engineering
echo  are prohibited without written permission.
echo  Use of AI tools to analyze, modify, rewrite or regenerate this code,
echo  and use as AI training data, is prohibited.
echo  Original creator: BV_korea  https://www.youtube.com/@BV_korea
echo ============================================================

:: ---- 1) Find Python ----
set "PY="
:: Check that Python really RUNS (Windows has an empty "python" Store shortcut that exists but does nothing)
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY ( python -c "import sys" >nul 2>nul && set "PY=python" )
if defined PY goto :havepy

echo [1/4] Python not found. Installing Python automatically...
winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
if errorlevel 1 (
  echo.
  echo Automatic Python install failed. Please install Python from https://www.python.org/downloads/
  echo and CHECK "Add python.exe to PATH", then run this file again.
  pause & exit /b 1
)
set "PATH=%LocalAppData%\Programs\Python\Python312;%LocalAppData%\Programs\Python\Python312\Scripts;%PATH%"
set "PY=python"
python -c "import sys" >nul 2>nul
if errorlevel 1 (
  echo.
  echo Python was installed but cannot be started yet. Close this window and run this file again.
  echo If it still fails, install Python from https://www.python.org/downloads/ and CHECK "Add python.exe to PATH".
  pause & exit /b 1
)

:havepy
echo Using Python:
%PY% --version
:: ---- 2) Create program folder and files ----
echo [2/4] Installing BV_PANSEO to %D% ...
echo Closing the running BV_PANSEO (if any) ...
powershell -NoProfile -Command "$k='BV_PAN'+'SEO'; Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.Name -notmatch '^(powershell|pwsh|cmd|conhost)\.exe$' -and $_.CommandLine -like ('*'+$k+'*.pyw*') -and $_.CommandLine -notlike '*GITHUB*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>nul
ping -n 3 127.0.0.1 >nul
if not exist "%D%" mkdir "%D%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "try{[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri '%BASE%/BV_PANSEO.pyw' -OutFile '%D%\BV_PANSEO.pyw.dl'; Move-Item -Force '%D%\BV_PANSEO.pyw.dl' '%D%\BV_PANSEO.pyw'}catch{exit 1}"
if errorlevel 1 ( echo Download failed: BV_PANSEO.pyw - check internet connection and the GitHub address. & pause & exit /b 1 )
powershell -NoProfile -ExecutionPolicy Bypass -Command "try{[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri '%BASE%/BV_PANSEO.ico' -OutFile '%D%\BV_PANSEO.ico.dl'; Move-Item -Force '%D%\BV_PANSEO.ico.dl' '%D%\BV_PANSEO.ico'}catch{exit 1}"
if errorlevel 1 ( echo Download failed: BV_PANSEO.ico - check internet connection and the GitHub address. & pause & exit /b 1 )
powershell -NoProfile -ExecutionPolicy Bypass -Command "try{[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri '%BASE%/BV_PANSEO_manual.pdf' -OutFile '%D%\BV_PANSEO_manual.pdf.dl'; Move-Item -Force '%D%\BV_PANSEO_manual.pdf.dl' '%D%\BV_PANSEO_manual.pdf'}catch{exit 1}" >nul 2>nul
if not exist "%D%\BV_PANSEO.pyw" ( echo Failed to create BV_PANSEO.pyw & pause & exit /b 1 )
if /i not "%~dp0"=="%D%\" copy /y "%~f0" "%D%\BV_PANSEO_setup.bat" >nul

:: ---- 3) Install packages (first time only) ----
if exist "%D%\.ready3" goto :register
echo [3/4] Installing required packages (first time only, 1-3 min)...
%PY% -m pip install --upgrade pip
%PY% -m pip install PySide6 opencv-python "mss<10.1" numpy
if errorlevel 1 (
  echo.
  echo Package install failed. Check your internet connection and run again.
  echo If it keeps failing, take a screenshot of this window and send it. Python used: %PY%
  pause & exit /b 1
)
%PY% -m pip install pyaudiowpatch imageio-ffmpeg
if errorlevel 1 echo Audio packages failed - sound recording will be unavailable.
echo ok> "%D%\.ready3"

:register
:: ---- 4) Start menu / desktop shortcut + Windows "Installed apps" entry ----
echo [4/4] Registering in Windows...
for /f "delims=" %%i in ('%PY% -c "import sys,os;print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))"') do set "PYWEXE=%%i"
set "PSC=$s=New-Object -ComObject WScript.Shell; $d=[Environment]::GetFolderPath('Desktop'); foreach($p in @($env:SM,(Join-Path $d 'BV_PANSEO.lnk'))){ $l=$s.CreateShortcut($p); $l.TargetPath=$env:PYWEXE; $l.Arguments='\"'+$env:D+'\BV_PANSEO.pyw\"'; $l.WorkingDirectory=$env:D; $l.IconLocation=$env:D+'\BV_PANSEO.ico'; $l.Description='BV_PANSEO'; $l.Save() }"
powershell -NoProfile -ExecutionPolicy Bypass -Command "%PSC%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$m=Join-Path $env:D 'BV_PANSEO_manual.pdf'; if(Test-Path $m){ $n='BV_PANSEO '+(-join [char[]](0xC0AC,0xC6A9,0xC124,0xBA85,0xC11C)); $s=New-Object -ComObject WScript.Shell; $l=$s.CreateShortcut((Join-Path (Split-Path $env:SM) ($n+'.lnk'))); $l.TargetPath=$m; $l.IconLocation=$env:D+'\BV_PANSEO.ico'; $l.Save() }"
reg add "%REG%" /v DisplayName /d "BV_PANSEO" /f >nul
reg add "%REG%" /v DisplayIcon /d "%D%\BV_PANSEO.ico" /f >nul
reg add "%REG%" /v Publisher /d "BV_korea" /f >nul
reg add "%REG%" /v Comments /d "Copyright 2026 BV_korea. All rights reserved." /f >nul
reg add "%REG%" /v URLInfoAbout /d "https://www.youtube.com/@BV_korea" /f >nul
reg add "%REG%" /v InstallLocation /d "%D%" /f >nul
reg add "%REG%" /v UninstallString /d "\"%D%\BV_PANSEO_setup.bat\" /uninstall" /f >nul
reg add "%REG%" /v NoModify /t REG_DWORD /d 1 /f >nul
reg add "%REG%" /v NoRepair /t REG_DWORD /d 1 /f >nul

start "" "%PYWEXE%" "%D%\BV_PANSEO.pyw"
exit /b 0

:uninstall
powershell -NoProfile -Command "$k='BV_PAN'+'SEO'; Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.Name -notmatch '^(powershell|pwsh|cmd|conhost)\.exe$' -and $_.CommandLine -like ('*'+$k+'*.pyw*') -and $_.CommandLine -notlike '*GITHUB*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>nul
ping -n 3 127.0.0.1 >nul
del /q "%SM%" >nul 2>nul
for /f "delims=" %%i in ('powershell -NoProfile -Command "[Environment]::GetFolderPath('Desktop')"') do del /q "%%i\BV_PANSEO.lnk" >nul 2>nul
reg delete "%REG%" /f >nul 2>nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "$n='BV_PANSEO '+(-join [char[]](0xC0AC,0xC6A9,0xC124,0xBA85,0xC11C)); Remove-Item -ErrorAction SilentlyContinue -LiteralPath (Join-Path (Split-Path $env:SM) ($n+'.lnk'))" >nul 2>nul
start "" /min cmd /c "ping -n 3 127.0.0.1 >nul & rmdir /s /q "%D%""
exit /b 0

