@echo off
chcp 65001 >nul
cd /d "%~dp0"
python FishShips_auto_fishing.py
pause
