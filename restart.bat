@echo off
title BeatForge - Restarting...
cd /d "%~dp0"
python stop_server.py
timeout /t 1 >nul
python start_server.py
pause
