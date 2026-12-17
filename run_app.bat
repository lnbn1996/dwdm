@echo off
rem ============================================================
rem  Chay he thong du doan phuong tien di chuyen (Streamlit)
rem  Cach dung: nhap dup vao file nay, hoac go run_app.bat
rem  Dung he thong: bam Ctrl+C trong cua so nay (hoac dong cua so)
rem ============================================================
setlocal
chcp 65001 >nul
set PYTHONIOENCODING=utf-8

rem Thu muc chua file .bat (goc repo)
set "W1=%~dp0"
cd /d "%W1%"

rem Chon Python: .venv trong repo -> .venv o D:\CaoHoc\DWDM -> Python cai tren may
set "PY="
if exist "%W1%.venv\Scripts\python.exe" set "PY=%W1%.venv\Scripts\python.exe"
if not defined PY if exist "%W1%..\..\.venv\Scripts\python.exe" set "PY=%W1%..\..\.venv\Scripts\python.exe"
if not defined PY set "PY=python"

"%PY%" -c "import streamlit, sklearn, folium, streamlit_folium" >nul 2>&1
if errorlevel 1 (
    echo [LOI] Python "%PY%" chua co du thu vien hoac chua cai Python.
    echo Hay cai thu vien bang lenh sau, chay trong thu muc nay:
    echo     python -m pip install -r requirements.txt
    pause
    exit /b 1
)
echo Dung Python: %PY%

rem Chi huan luyen khi chua co mo hinh (khong chay lai neu da co,
rem vi so lieu trong bao cao lay tu artifacts hien tai)
if not exist "demo\artifacts\models.joblib" (
    echo Chua co mo hinh, dang huan luyen lan dau...
    "%PY%" demo\train.py || goto :loi
)
if not exist "demo\artifacts\bus.joblib" (
    echo Chua co du lieu xe buyt, dang chuan bi tu GTFS...
    "%PY%" demo\prepare_gtfs.py || goto :loi
)

echo.
echo Dang khoi dong he thong... Trinh duyet se tu mo.
echo Neu khong, mo dia chi "Local URL" in ben duoi (thuong la http://localhost:8501).
echo Bam Ctrl+C de dung.
echo.
"%PY%" -m streamlit run demo\app.py
goto :eof

:loi
echo [LOI] Buoc chuan bi bi loi, xem thong bao phia tren.
pause
exit /b 1
