@echo off
title Instinct Tunnel
cd /d %~dp0
if not exist cloudflared.exe (
  echo cloudflared.exe is not in this folder.
  echo Download it from https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe
  pause
  exit /b
)
echo Opening a temporary public link to the bridge...
cloudflared.exe tunnel --url http://127.0.0.1:8787
pause
