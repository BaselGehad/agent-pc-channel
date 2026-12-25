@echo off
setlocal EnableDelayedExpansion
title Agent PC Channel
cd /d "%~dp0"

set "PY="
set "PYVER="
set "PYINST=%TEMP%\agent-pc-channel-python-setup.exe"
set "HAVENG=0"

cls
echo ==========================================================
echo    Agent PC Channel
echo ==========================================================
echo.
echo This window checks what the channel needs, one step at a time,
echo and tells you what it is doing. Nothing is installed or
echo downloaded without asking you first.
echo.
echo When it is done, the page opens on its own. Pick the agent
echo there and the page opens its tunnel by itself.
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
rem  2 of 5 - cloudflared (the first tunnel)
rem ==========================================================
echo.
echo [2/5] Checking the first tunnel program (cloudflared)...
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
echo       Without cloudflared the Instinct tab cannot open a tunnel.
echo       You can download it yourself and put it in this folder with
echo       the name cloudflared.exe:
echo       https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe
echo       Then run start.bat again.
echo.
goto :have_cf_skip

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
goto :have_cf_skip

:have_cf
set "HAVECF=1"
goto :ask_ngrok

:have_cf_skip
set "HAVECF=0"

rem ==========================================================
rem  3 of 5 - ngrok (the second tunnel, optional)
rem ==========================================================
:ask_ngrok
echo.
echo [3/5] Checking the second tunnel program (ngrok)...
if not exist ngrok.exe goto :ask_ngrok_dl
echo       Found ngrok.exe.
goto :check_ngtoken

:ask_ngrok_dl
echo       ngrok.exe is not here yet. It is about 12 MB, it is
echo       downloaded once, and it stays in this folder after that.
echo       ngrok needs a free ngrok account and its authtoken before
echo       it can open a tunnel.
echo.
choice /c YN /n /m "      Download ngrok now?  [Y]es / [N]o: "
if errorlevel 2 goto :no_ngrok

echo.
echo       Downloading ngrok, one time, please wait...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; try { Invoke-WebRequest -Uri 'https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-windows-amd64.zip' -OutFile 'ngrok.zip' -UseBasicParsing; Expand-Archive -Path 'ngrok.zip' -DestinationPath '.' -Force; Remove-Item 'ngrok.zip' -Force; exit 0 } catch { exit 1 }"
if not exist ngrok.exe goto :ng_fail
echo       Downloaded.
goto :check_ngtoken

:ng_fail
echo.
echo       The ngrok download did not finish, so the Muse tab will not
echo       have a tunnel. The Instinct tab still works.
echo.
goto :no_ngrok

:check_ngtoken
set "NGCFG=%LOCALAPPDATA%\ngrok\ngrok.yml"
if exist "!NGCFG!" (
  set "HAVENG=1"
  echo       ngrok is set up.
  goto :have_ng
)
echo.
echo       ngrok is here, but it has no account token yet. Create a
echo       free account at https://dashboard.ngrok.com and copy your
echo       authtoken, then run this once in this folder:
echo.
echo           ngrok config add-authtoken YOUR_TOKEN
echo.
echo       Until then the Muse tab has no tunnel, and the Instinct
echo       tab still works.
echo.
goto :no_ngrok

:no_ngrok
echo       ngrok tunnel: not available.

:have_ng

rem ==========================================================
rem  4 of 5 - bridge
rem ==========================================================
echo.
echo [4/5] Starting the bridge...
netstat -ano | findstr /r /c:":8787 .*LISTENING" >nul 2>nul
if not errorlevel 1 (
  echo       Port 8787 is already busy, so an older copy of the bridge
  echo       is probably still running. Close its window, then run
  echo       start.bat again.
  echo.
  pause
  exit /b 1
)

start "Agent Bridge" cmd /c "!PY! agent_bridge.py & echo. & echo The bridge window stopped. & pause"

echo       Waiting for the bridge to answer.
set /a tries=0
:waittoken
if exist panel.key goto :have_key
set /a tries+=1
if !tries! geq 25 (
  echo.
  echo       The bridge did not start. Look at the "Agent Bridge"
  echo       window: it shows the error in plain words.
  echo.
  pause
  exit /b 1
)
<nul set /p "=."
timeout /t 1 >nul
goto waittoken

:have_key
set "PKEY="
set /p PKEY=<panel.key
echo.
echo       The bridge is running.

rem ==========================================================
rem  5 of 5 - hand it over
rem ==========================================================
echo.
echo [5/5] Opening the page...
echo.
echo ==========================================================
echo    Pick the agent in the page. It opens the tunnel for you,
echo    then shows the link and the token.
echo ==========================================================
echo.
echo Keep this window open while you use the channel.
echo To stop one channel: press "close channel" in the page.
echo To stop everything: close the "Agent Bridge" window.
echo.
if defined PKEY (
  start "" "http://127.0.0.1:8787/?k=!PKEY!"
) else (
  echo       The panel key was not written yet. Look at the "Agent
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
    if exist "%%~d\python.exe" call :check_exe "%%~d\python.exe" ""
  )
)
exit /b

:probe
if defined PY exit /b
set "EXE=%~1"
set "ARG=%~2"
where %EXE% >nul 2>nul || exit /b
for /f "delims=" %%p in ('where %EXE% 2^>nul') do call :check_exe "%%p" "%ARG%"
exit /b

:check_exe
if defined PY exit /b
set "CAND=%~1"
set "CARG=%~2"
echo "%CAND%" | find /i "WindowsApps" >nul
if not errorlevel 1 exit /b
set "CVER="
for /f "tokens=2" %%v in ('"%CAND%" %CARG% -V 2^>nul') do set "CVER=%%v"
if not defined CVER exit /b
echo %CVER% | findstr /b "3." >nul
if errorlevel 1 exit /b
set "PY="%CAND%" %CARG%"
set "PYVER=%CVER%"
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
