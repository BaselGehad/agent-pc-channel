@echo off
title Agent Bridge
cd /d %~dp0
echo Starting the bridge...
python agent_bridge.py
pause
