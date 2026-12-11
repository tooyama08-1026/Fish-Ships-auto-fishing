@echo off
chcp 65001 >nul
cd /d "%~dp0"
title FishShips auto fishing

rem ===== 1. Find a Python that really works =====
rem The "python" that comes with Windows is only a shortcut to the Microsoft Store:
rem without a real Python it does nothing and prints nothing. So test it first.
set "PY="
python -c "import sys" >nul 2>&1 && set "PY=python"
if not defined PY py -3 -c "import sys" >nul 2>&1 && set "PY=py -3"
if not defined PY goto nopython

rem ===== 2. Install the libraries if they are missing =====
%PY% -c "import cv2, mss, numpy, pydirectinput, pynput" >nul 2>&1
if errorlevel 1 goto install

:run
%PY% FishShips_auto_fishing.py
echo.
pause
exit /b

:install
echo [English] Some required libraries are missing. Installing them now, please wait...
echo [简体中文] 缺少需要的库，正在自动安装，请稍等……
echo [繁體中文] 缺少需要的套件，正在自動安裝，請稍候……
echo [日本語] 必要なライブラリが足りないので、インストールしています。しばらくお待ちください……
echo.
%PY% -m pip install -r requirements.txt
if errorlevel 1 goto installfail
echo.
goto run

:installfail
echo.
echo [English] Installing the libraries failed. Check your internet connection, then double-click run.bat again.
echo [简体中文] 库安装失败。请检查网络连接，然后重新双击 run.bat。
echo [繁體中文] 套件安裝失敗。請檢查網路連線，然後重新雙擊 run.bat。
echo [日本語] ライブラリのインストールに失敗しました。ネット接続を確認して、もう一度 run.bat をダブルクリックしてください。
echo.
pause
exit /b

:nopython
echo [English] Python was not found.
echo     Install Python 3 from https://www.python.org/downloads/
echo     During installation, check "Add python.exe to PATH". Then double-click run.bat again.
echo.
echo [简体中文] 找不到 Python。
echo     请从 https://www.python.org/downloads/ 安装 Python 3，
echo     安装时勾选「Add python.exe to PATH」，然后重新双击 run.bat。
echo.
echo [繁體中文] 找不到 Python。
echo     請從 https://www.python.org/downloads/ 安裝 Python 3，
echo     安裝時勾選「Add python.exe to PATH」，然後重新雙擊 run.bat。
echo.
echo [日本語] Python が見つかりません。
echo     https://www.python.org/downloads/ から Python 3 をインストールしてください。
echo     インストール時に「Add python.exe to PATH」にチェックを入れてから、もう一度 run.bat をダブルクリックしてください。
echo.
pause
exit /b
