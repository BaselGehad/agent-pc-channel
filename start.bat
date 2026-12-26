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
echo This window opens the page first, and you pick the agent there.
echo It only asks about a download after your pick needs one, and
echo nothing is installed or downloaded without asking you first.
echo.
echo Pick the agent in the page and it opens its tunnel by itself.
echo.

rem ==========================================================
rem  1 of 4 - Python
rem ==========================================================
echo [1/4] Looking for Python 3 on this computer...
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
rem  2 of 4 - the tunnel programs (looked for, never asked about here)
rem ==========================================================
echo.
echo [2/4] Looking for the tunnel programs...
call :find_tool ngrok
if defined TOOLPATH (
  set "AGENT_PC_NGROK=!TOOLPATH!"
  echo       ngrok is here: "!TOOLPATH!"
) else (
  echo       ngrok is not on this computer yet.
)
call :find_tool cloudflared
if defined TOOLPATH (
  set "AGENT_PC_CLOUDFLARED=!TOOLPATH!"
  echo       cloudflared is here: "!TOOLPATH!"
) else (
  echo       cloudflared is not on this computer yet.
)
echo.
echo       Nothing is downloaded here. Pick the agent in the page that
echo       opens next; if your pick needs a program that is not on this
echo       computer, this window asks you about it right then.
set "NGCFG="
set "NGCFG_CANDIDATE=%LOCALAPPDATA%\ngrok\ngrok.yml"
if exist "!NGCFG_CANDIDATE!" (
  findstr /i /c:"authtoken:" "!NGCFG_CANDIDATE!" >nul 2>nul
  if not errorlevel 1 set "NGCFG=!NGCFG_CANDIDATE!"
)
if not defined NGCFG for %%F in ("%LOCALAPPDATA%\Packages\ngrok.ngrok_*\LocalCache\Local\ngrok\ngrok.yml") do (
  if exist "%%~fF" (
    findstr /i /c:"authtoken:" "%%~fF" >nul 2>nul
    if not errorlevel 1 if not defined NGCFG set "NGCFG=%%~fF"
  )
)
if defined AGENT_PC_NGROK if not defined NGCFG (
  echo.
  echo       ngrok has no account token yet. The page asks for it once,
  echo       or run this in this folder:
  echo           ngrok config add-authtoken YOUR_TOKEN
)

rem ==========================================================
rem  3 of 4 - bridge
rem ==========================================================
echo.
echo [3/4] Starting the bridge...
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
rem  4 of 4 - open the page, then wait for the pick
rem ==========================================================
echo.
echo [4/4] Opening the page...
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
echo Waiting for your pick in the page. If the pick needs a program
echo that is not on this computer, this window asks you about it here.
echo.
set "NEEDFILE=%TEMP%\agent-pc-channel-needs.txt"
if exist "!NEEDFILE!" del "!NEEDFILE!" >nul 2>&1

:waitpick
if exist "!NEEDFILE!" goto :readneed
timeout /t 3 >nul
goto :waitpick

:readneed
set "NEEDAGENT="
set "NEEDTOOL="
set "NEEDNAME="
for /f "usebackq tokens=1,2 delims=," %%a in ("!NEEDFILE!") do (
  set "NEEDAGENT=%%a"
  set "NEEDTOOL=%%b"
)
del "!NEEDFILE!" >nul 2>&1
set "NEEDNAME=!NEEDAGENT!"
if /i "!NEEDAGENT!"=="instinct" set "NEEDNAME=Instinct"
if /i "!NEEDAGENT!"=="muse" set "NEEDNAME=Muse"
if /i "!NEEDTOOL!"=="ngrok" goto :need_ngrok
if /i "!NEEDTOOL!"=="cloudflare" goto :need_cloudflared
goto :waitpick

:need_cloudflared
echo.
echo ==========================================================
echo    The !NEEDNAME! channel needs cloudflared, and it is not
echo    on this computer.
echo ==========================================================
echo.
echo       cloudflared is the Cloudflare tunnel program. It is about
echo       55 MB, it is downloaded once, and it stays in this folder
echo       after that.
echo.
choice /c YN /n /m "      Download it now?  [Y]es / [N]o: "
if errorlevel 2 goto :need_cloudflared_no
echo.
echo       Downloading cloudflared, one time, please wait...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; try { Invoke-WebRequest -Uri 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe' -OutFile 'cloudflared.exe' -UseBasicParsing; exit 0 } catch { exit 1 }"
if not exist cloudflared.exe goto :need_cloudflared_fail
echo       Downloaded. Press the agent in the page again and it opens.
echo.
goto :waitpick

:need_cloudflared_no
echo.
echo       Fine, nothing was downloaded.
echo.
echo       Without cloudflared the Instinct channel has no tunnel unless
echo       ngrok is there. You can download it yourself and put it in this
echo       folder with the name cloudflared.exe:
echo       https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe
echo       Then press the agent in the page again.
echo.
goto :waitpick

:need_cloudflared_fail
echo.
echo       The download did not finish. Either the internet is down or
echo       something blocked it. You can download it yourself and put it
echo       in this folder with the name cloudflared.exe:
echo       https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe
echo       Then press the agent in the page again.
echo.
goto :waitpick

:need_ngrok
echo.
echo ==========================================================
echo    The !NEEDNAME! channel needs ngrok, and it is not on this
echo    computer.
echo ==========================================================
echo.
echo       ngrok is about 12 MB, it is downloaded once, and it stays in
echo       this folder after that. It also needs a free ngrok account and
echo       its authtoken; the page asks for the token once.
echo.
choice /c YN /n /m "      Download ngrok now?  [Y]es / [N]o: "
if errorlevel 2 goto :need_ngrok_no
echo.
echo       Downloading ngrok, one time, please wait...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; try { Invoke-WebRequest -Uri 'https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-windows-amd64.zip' -OutFile 'ngrok.zip' -UseBasicParsing; Expand-Archive -Path 'ngrok.zip' -DestinationPath '.' -Force; Remove-Item 'ngrok.zip' -Force; exit 0 } catch { exit 1 }"
if not exist ngrok.exe goto :need_ngrok_fail
echo       Downloaded. Press the agent in the page again and it opens.
echo.
goto :waitpick

:need_ngrok_no
echo.
echo       Fine, nothing was downloaded.
echo.
echo       Without ngrok the Muse channel has no tunnel, and the Instinct
echo       channel has none unless cloudflared is there. You can download
echo       ngrok yourself and put ngrok.exe in this folder:
echo       https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-windows-amd64.zip
echo       Then press the agent in the page again.
echo.
goto :waitpick

:need_ngrok_fail
echo.
echo       The ngrok download did not finish. Either the internet is down
echo       or something blocked it. You can download ngrok yourself and
echo       put ngrok.exe in this folder:
echo       https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-windows-amd64.zip
echo       Then press the agent in the page again.
echo.
goto :waitpick

exit /b 0

rem ==========================================================
rem  helpers
rem ==========================================================

:find_tool
rem  %1 is the tool name without .exe: ngrok or cloudflared.
rem  Sets TOOLPATH to the first copy found, and leaves it empty when
rem  there is none. Nothing here depends on a program being started:
rem  the installed file itself is what counts. This folder wins, then
rem  PATH, then the usual install folders, then folders used before
rem  (next to this one, and on the other drives), then a copy that is
rem  already running, then one folder deeper inside the usual folders.
set "TOOLPATH="
set "TOOLNAME=%~1.exe"
set "PF86=%ProgramFiles(x86)%"
if exist "%~dp0%TOOLNAME%" (
  set "TOOLPATH=%~dp0%TOOLNAME%"
  exit /b
)
for /f "delims=" %%p in ('where %TOOLNAME% 2^>nul') do (
  if not defined TOOLPATH set "TOOLPATH=%%p"
)
if defined TOOLPATH exit /b
for %%d in (
  "%LOCALAPPDATA%\Microsoft\WindowsApps"
  "%LOCALAPPDATA%\Programs"
  "%LOCALAPPDATA%\Microsoft\WinGet\Packages"
  "%ProgramFiles%"
  "%PF86%"
  "%ProgramData%\chocolatey\bin"
  "%USERPROFILE%\scoop\shims"
  "%USERPROFILE%\ngrok"
  "%USERPROFILE%\Downloads"
) do (
  if not defined TOOLPATH if exist "%%~d\%TOOLNAME%" set "TOOLPATH=%%~d\%TOOLNAME%"
)
if defined TOOLPATH exit /b
rem  folders next to this one: an older copy of the channel keeps its own
rem  tools in its own folder, and those are just as good
for /f "delims=" %%s in ('dir /b /ad "%~dp0.." 2^>nul') do (
  if not defined TOOLPATH if exist "%~dp0..\%%s\%TOOLNAME%" set "TOOLPATH=%~dp0..\%%s\%TOOLNAME%"
)
if defined TOOLPATH exit /b
rem  top-level folders on each fixed drive whose name looks like this project
for %%r in (C D E F) do (
  if exist "%%r:\" (
    for /f "delims=" %%s in ('dir /b /ad "%%r:\" 2^>nul ^| findstr /i /c:"bridge" /c:"pc-channel"') do (
      if not defined TOOLPATH if exist "%%r:\%%s\%TOOLNAME%" set "TOOLPATH=%%r:\%%s\%TOOLNAME%"
    )
  )
)
if defined TOOLPATH exit /b
rem  a copy that is running right now, when there is one
for /f "delims=" %%p in ('powershell -NoProfile -Command "(Get-Process -Name %~1 -ErrorAction SilentlyContinue | Select-Object -First 1).Path" 2^>nul') do (
  if not defined TOOLPATH if exist "%%p" set "TOOLPATH=%%p"
)
if defined TOOLPATH exit /b
for %%d in (
  "%LOCALAPPDATA%\Programs"
  "%LOCALAPPDATA%\Microsoft\WinGet\Packages"
  "%ProgramFiles%"
  "%PF86%"
  "%ProgramFiles%\WindowsApps"
  "%USERPROFILE%\Downloads"
) do (
  if not defined TOOLPATH for /f "delims=" %%s in ('dir /b /ad "%%~d" 2^>nul') do (
    if not defined TOOLPATH if exist "%%~d\%%s\%TOOLNAME%" set "TOOLPATH=%%~d\%%s\%TOOLNAME%"
  )
)
exit /b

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
