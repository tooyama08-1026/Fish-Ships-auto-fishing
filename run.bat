@echo off
chcp 65001 >nul
cd /d "%~dp0"
title FishShips auto fishing

rem ===== 1. Find a Python that really works =====
call :findpython
if not defined PY goto nopython

rem ===== 2. Install the libraries if they are missing =====
:checklibs
%PY% -c "import cv2, mss, numpy, pydirectinput, pynput" >nul 2>&1
if errorlevel 1 goto install

rem ===== 3. Start the script =====
:run
%PY% FishShips_auto_fishing.py
echo.
pause
exit /b


rem ------------------------------------------------------------------
rem Find Python. The "python" that comes with Windows is only a shortcut to the
rem Microsoft Store: without a real Python it does nothing and prints nothing,
rem so every candidate is tested by really running it.
rem Order: python, then the py launcher, then the default install folders
rem (works even if "Add python.exe to PATH" was not checked).
rem ------------------------------------------------------------------
:findpython
set "PY="
python -c "import sys" >nul 2>&1 && set "PY=python"
if not defined PY py -3 -c "import sys" >nul 2>&1 && set "PY=py -3"
if not defined PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do if exist "%%~D\python.exe" set PY="%%~D\python.exe"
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
echo [简体中文] 找不到 Python。
echo [繁體中文] 找不到 Python。
echo [日本語] Python が見つかりません。
echo.
where winget >nul 2>&1
if errorlevel 1 goto manualpython
echo [English] Install Python 3.14 automatically now? Press Y for yes, N for no.
echo [简体中文] 要现在自动安装 Python 3.14 吗？按 Y 安装，按 N 不安装。
echo [繁體中文] 要現在自動安裝 Python 3.14 嗎？按 Y 安裝，按 N 不安裝。
echo [日本語] Python 3.14 を今すぐ自動でインストールしますか？Y でインストール、N でキャンセル。
choice /c YN /n /m "[Y/N] "
if errorlevel 2 goto manualpython
echo.
echo [English] Installing Python 3.14. If Windows asks for permission, click Yes...
echo [简体中文] 正在安装 Python 3.14。如果 Windows 弹出权限确认，请点「是」……
echo [繁體中文] 正在安裝 Python 3.14。如果 Windows 跳出權限確認，請按「是」……
echo [日本語] Python 3.14 をインストールしています。Windows の確認画面が出たら「はい」を押してください……
echo.
winget install -e --id Python.Python.3.14 --accept-package-agreements --accept-source-agreements
echo.
call :findpython
if defined PY goto checklibs
echo [English] Python was installed. Close this window and double-click run.bat again.
echo [简体中文] Python 已安装。请关闭这个窗口，然后重新双击 run.bat。
echo [繁體中文] Python 已安裝。請關閉這個視窗，然後重新雙擊 run.bat。
echo [日本語] Python をインストールしました。このウィンドウを閉じて、もう一度 run.bat をダブルクリックしてください。
echo.
pause
exit /b

:manualpython
echo.
echo [English] Please install Python 3 by hand from https://www.python.org/downloads/
echo     During installation, check "Add python.exe to PATH". Then double-click run.bat again.
echo.
echo [简体中文] 请从 https://www.python.org/downloads/ 手动安装 Python 3，
echo     安装时勾选「Add python.exe to PATH」，然后重新双击 run.bat。
echo.
echo [繁體中文] 請從 https://www.python.org/downloads/ 手動安裝 Python 3，
echo     安裝時勾選「Add python.exe to PATH」，然後重新雙擊 run.bat。
echo.
echo [日本語] https://www.python.org/downloads/ から Python 3 を手動でインストールしてください。
echo     インストール時に「Add python.exe to PATH」にチェックを入れてから、もう一度 run.bat をダブルクリックしてください。
echo.
pause
exit /b
