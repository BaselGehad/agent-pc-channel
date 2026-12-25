@echo off
title Tunnels (manual)
cd /d %~dp0
echo The page opens the tunnel by itself when you pick an agent.
echo This file is only for opening the tunnels by hand.
echo.
if not exist cloudflared.exe (
  echo cloudflared.exe is not in this folder.
  echo Download it from https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe
  echo.
)
if not exist ngrok.exe (
  echo ngrok.exe is not in this folder.
  echo Download it from https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-windows-amd64.zip
  echo and run "ngrok config add-authtoken YOUR_TOKEN" once.
  echo.
)
if not exist cloudflared.exe if not exist ngrok.exe (
  pause
  exit /b
)

if exist cloudflared.exe (
  echo Opening a temporary Cloudflare link to the bridge...
  start "Cloudflare tunnel" cmd /c "cloudflared.exe tunnel --url http://127.0.0.1:8787 --no-autoupdate --logfile tunnel.log & pause"
)
if exist ngrok.exe (
  echo Opening a temporary ngrok link to the bridge...
  start "ngrok tunnel" cmd /c "ngrok.exe http 127.0.0.1:8787 --log ngrok.log --log-format=json & pause"
)
pause
