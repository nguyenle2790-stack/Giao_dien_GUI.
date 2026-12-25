@echo off
setlocal
cd /d "%~dp0"
if not exist "giaodien.py" (
  echo Hay copy file giaodien.py cua ban vao cung thu muc voi main.py.
  pause
  exit /b 1
)
call CAI_DAT.bat
if errorlevel 1 goto fail
".venv\Scripts\python.exe" main.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Kiem tra loi o tren va HUONG_DAN.txt
pause
exit /b 1
