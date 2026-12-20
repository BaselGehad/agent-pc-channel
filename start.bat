@echo off
setlocal EnableDelayedExpansion
title Instinct PC Bridge
cd /d "%~dp0"

set "PY="
set "PYVER="
set "PYINST=%TEMP%\instinct-python-setup.exe"

cls
echo ==========================================================
echo    Instinct PC Bridge
echo ==========================================================
echo.
echo This window checks what the bridge needs, one step at a time,
echo and tells you what it is doing. Nothing is installed or
echo downloaded without asking you first.
echo.

rem ==========================================================
rem  1 of 5 - Python
rem ==========================================================
echo [1/5] Looking for Python 3 on this computer...
call :detect_python

if defined PY (
  echo       Found Python !PYVER!.
  goto :have_python
)

echo       Python 3 (3.7 or newer) was not found on this computer.
echo.
echo       The bridge is written in Python. Python is free, and
echo       installing it takes about two minutes.
echo.
choice /c YN /n /m "      Install Python 3 now?  [Y]es / [N]o: "
if errorlevel 2 goto :no_python

echo.
echo [1b]   Downloading the Python 3 installer from python.org...
call :install_python

if defined PY (
  echo       Python is ready: version !PYVER!.
  goto :have_python
)

echo.
echo       Python was installed but does not answer yet. Close this
echo       window, open it again and run start.bat a second time.
echo.
echo       If it still fails, install Python yourself from
echo       https://www.python.org/downloads/windows/
echo       and tick "Add python.exe to PATH" on the first screen.
echo.
pause
exit /b 1

:no_python
echo.
echo       Fine, nothing was installed.
echo.
echo       The bridge cannot run without Python 3. If you change your
echo       mind, run start.bat again, or install it from
echo       https://www.python.org/downloads/windows/
echo       and tick "Add python.exe to PATH" on the first screen.
echo.
pause
exit /b 1

:have_python

rem ==========================================================
rem  2 of 5 - cloudflared (the tunnel)
rem ==========================================================
echo.
echo [2/5] Checking the tunnel program (cloudflared)...
if exist cloudflared.exe (
  echo       Found cloudflared.exe, nothing to download.
  goto :have_cf
)

echo       cloudflared.exe is not here yet. It is about 55 MB, it is
echo       downloaded once, and it stays in this folder after that.
echo.
choice /c YN /n /m "      Download it now?  [Y]es / [N]o: "
if errorlevel 2 goto :no_cf

echo.
echo       Downloading cloudflared, one time, please wait...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; try { Invoke-WebRequest -Uri 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe' -OutFile 'cloudflared.exe' -UseBasicParsing; exit 0 } catch { exit 1 }"
if not exist cloudflared.exe goto :cf_fail
echo       Downloaded.
goto :have_cf

:no_cf
echo.
echo       Fine, nothing was downloaded.
echo.
echo       The bridge needs cloudflared to give you the public link.
echo       You can download it yourself and put it in this folder
echo       with the name cloudflared.exe:
echo       https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe
echo       Then run start.bat again.
echo.
pause
exit /b 1

:cf_fail
echo.
echo       The download did not finish. Either the internet is down or
echo       something blocked it.
echo.
echo       You can download it yourself and put it in this folder with
echo       the name cloudflared.exe:
echo       https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe
echo       Then run start.bat again.
echo.
pause
exit /b 1

:have_cf

rem ==========================================================
rem  3 of 5 - bridge
rem ==========================================================
echo.
echo [3/5] Starting the bridge...
netstat -ano | findstr /r /c:":8787 .*LISTENING" >nul 2>nul
if not errorlevel 1 (
  echo       Port 8787 is already busy, so an older copy of the bridge
  echo       is probably still running. Close its window, then run
  echo       start.bat again.
  echo.
  pause
  exit /b 1
)

del token.txt >nul 2>&1
start "Instinct Bridge" cmd /c "!PY! agent_bridge.py & echo. & echo The bridge window stopped. & pause"

echo       Waiting for the bridge to answer.
set /a tries=0
:waittoken
if exist token.txt goto :have_token
set /a tries+=1
if !tries! geq 25 (
  echo.
  echo       The bridge did not start. Look at the "Instinct Bridge"
  echo       window: it shows the error in plain words.
  echo.
  pause
  exit /b 1
)
<nul set /p "=."
timeout /t 1 >nul
goto waittoken

:have_token
set /p TOKEN=<token.txt
echo.
echo       The bridge is running, and its token is ready.

rem ==========================================================
rem  4 of 5 - tunnel
rem ==========================================================
echo.
echo [4/5] Opening the public link...
del tunnel.log >nul 2>&1
start "Instinct Tunnel" cmd /c "cloudflared.exe tunnel --url http://127.0.0.1:8787 --no-autoupdate --logfile tunnel.log & echo. & echo The tunnel window stopped. & pause"

echo       Waiting for Cloudflare to hand over the link.
set /a tries=0
:waiturl
set "URL="
for /f "usebackq delims=" %%u in (`powershell -NoProfile -Command "if (Test-Path tunnel.log) { $m = Select-String -Path tunnel.log -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' | Select-Object -First 1; if ($m) { $m.Matches[0].Value } }"`) do set "URL=%%u"
if defined URL goto :have_url
set /a tries+=1
if !tries! geq 60 (
  echo.
  echo       The link did not appear. Look in the "Instinct Tunnel"
  echo       window: the https link is usually printed there, and you
  echo       can copy it by hand. The token is in token.txt.
  echo.
  pause
  exit /b 1
)
<nul set /p "=."
timeout /t 1 >nul
goto waiturl

:have_url

rem ==========================================================
rem  5 of 5 - hand it over
rem ==========================================================
> ready.txt echo LINK: !URL!
>> ready.txt echo TOKEN: !TOKEN!
type ready.txt | clip

set "PKEY="
if exist panel.key set /p PKEY=<panel.key

echo.
echo ==========================================================
echo    Done. Send these two lines to your agent:
echo.
type ready.txt
echo ==========================================================
echo.
echo They are in your clipboard as well, so you can paste them.
echo The panel also has a ready message for your agent: press "copy the message" there.
echo.
echo Keep this window open while you use the bridge.
echo To stop everything: press the stop button in the panel,
echo or close the "Instinct Bridge" and "Instinct Tunnel" windows.
echo.
echo Opening the panel in your browser...
if defined PKEY (
  start "" "http://127.0.0.1:8787/?k=!PKEY!"
) else (
  echo.
  echo       The panel key was not written yet. Look at the "Instinct
  echo       Bridge" window: it prints the full panel link, open that one.
)
echo.
pause
exit /b 0

rem ==========================================================
rem  helpers
rem ==========================================================

:detect_python
set "PY="
set "PYVER="
call :probe "py" "-3"
if defined PY exit /b
call :probe "python" ""
if defined PY exit /b
call :probe "python3" ""
if defined PY exit /b
rem a fresh install may not be on PATH yet in this same window
for %%d in (
  "%LOCALAPPDATA%\Programs\Python\Python315"
  "%LOCALAPPDATA%\Programs\Python\Python314"
  "%LOCALAPPDATA%\Programs\Python\Python313"
  "%LOCALAPPDATA%\Programs\Python\Python312"
  "C:\Program Files\Python315"
  "C:\Program Files\Python314"
  "C:\Program Files\Python313"
) do (
  if not defined PY (
    if exist "%%~d\python.exe" (
      for /f "delims=" %%v in ('""%%~d\python.exe" -c "import sys;print(sys.version.split()[0])""') do (
        set PY="%%~d\python.exe"
        set "PYVER=%%v"
      )
    )
  )
)
exit /b

:probe
if defined PY exit /b
set "EXE=%~1"
set "ARG=%~2"
where %EXE% >nul 2>nul || exit /b
for /f "delims=" %%p in ('where %EXE% 2^>nul') do (
  echo %%p | find /i "WindowsApps" >nul
  if errorlevel 1 (
    set "TMPVER="
    for /f "delims=" %%v in ('%EXE% %ARG% -c "import sys;print(sys.version.split()[0] if sys.version_info>=(3,7) else '')" 2^>nul') do set "TMPVER=%%v"
    if defined TMPVER (
      echo !TMPVER! | findstr /b "3." >nul
      if not errorlevel 1 (
        set "PY=%EXE% %ARG%"
        set "PYVER=!TMPVER!"
      )
    )
  )
)
exit /b

:install_python
del "%PYINST%" >nul 2>&1
for %%u in (
  "https://www.python.org/ftp/python/3.15.3/python-3.15.3-amd64.exe"
  "https://www.python.org/ftp/python/3.14.11/python-3.14.11-amd64.exe"
  "https://www.python.org/ftp/python/3.13.9/python-3.13.9-amd64.exe"
) do (
  if not exist "%PYINST%" (
    echo       Trying %%~nxu ...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; try { Invoke-WebRequest -Uri %%~u -OutFile '%PYINST%' -UseBasicParsing; exit 0 } catch { exit 1 }"
    if not exist "%PYINST%" del "%PYINST%" >nul 2>&1
  )
)
if not exist "%PYINST%" (
  echo       Could not download the installer. Check the internet
  echo       connection, or install Python by hand from
  echo       https://www.python.org/downloads/windows/
  exit /b
)
echo       Installing Python, a minute or two, please wait...
"%PYINST%" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0
del "%PYINST%" >nul 2>&1
call :detect_python
exit /b
