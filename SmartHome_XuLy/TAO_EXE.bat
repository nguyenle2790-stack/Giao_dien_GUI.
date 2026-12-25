@echo off
setlocal
cd /d "%~dp0"
if not exist "giaodien.py" (
  echo Hay copy file giaodien.py cua ban vao cung thu muc voi main.py.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
 echo Chay CHAY_UNG_DUNG.bat truoc, dong ung dung roi chay lai tep nay.
 pause
 exit /b 1
)
call CAI_DAT.bat
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install "pyinstaller>=6.14,<7"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m PyInstaller --clean --noconfirm --windowed --onedir --name SmartHome --add-data "assets;assets" --add-data "samples;samples" --collect-data tzdata --collect-data pyqtgraph --hidden-import PyQt5.QtSvg --hidden-import sklearn.utils._cython_blas --collect-submodules sklearn.utils main.py
if errorlevel 1 goto failed
echo Xong. Giu nguyen thu muc dist\SmartHome va mo SmartHome.exe.
pause
exit /b 0
:failed
echo Khong dong goi duoc. Kiem tra loi phia tren.
pause
exit /b 1
