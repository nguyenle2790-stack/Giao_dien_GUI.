@echo off
setlocal
cd /d "%~dp0"
title Smart Home - Python
if exist ".venv\Scripts\python.exe" goto check
for %%V in (3.13 3.12 3.11) do (
  py -%%V -c "import sys;sys.exit(sys.maxsize<2**32)" >nul 2>&1
  if not errorlevel 1 (
    py -%%V -m venv .venv
    goto check
  )
)
python -c "import sys;sys.exit(sys.version_info[:2] not in [(3,11),(3,12),(3,13)] or sys.maxsize<2**32)" >nul 2>&1
if errorlevel 1 goto missing
python -m venv .venv
:check
if not exist ".venv\Scripts\python.exe" goto failed
if not exist ".venv\qt-ready.txt" goto install
fc /b requirements.txt .venv\qt-ready.txt >nul 2>&1
if errorlevel 1 goto install
if not exist ".venv\Scripts\pyuic5.exe" goto install
if not exist ".venv\Scripts\pyrcc5.exe" goto install
".venv\Scripts\python.exe" -c "import pandas,numpy,requests,sklearn,PyQt5.QtWidgets,pyqtgraph" >nul 2>&1
if not errorlevel 1 exit /b 0
:install
echo Dang cai thu vien vao .venv. Lan dau can Internet...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
if errorlevel 1 goto failed
copy /y requirements.txt .venv\qt-ready.txt >nul
exit /b 0
:missing
echo Hay cai Python 3.13 hoac 3.12 ban 64-bit, chon Add python.exe to PATH.
exit /b 1
:failed
echo Khong the cai thu vien. Kiem tra ket noi va thong bao loi o tren.
exit /b 1
