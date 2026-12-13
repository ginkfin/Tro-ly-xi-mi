@echo off
rem Tat: bam Ctrl+C MOT lan, hien "Terminate batch job (Y/N)?" thi go Y roi Enter.
rem Chay Tro ly Tieu thuong tren may (laptop demo). Lan dau can Internet de cai thu vien.
rem Moi truong Python dat ngoai thu muc du an de khong lo dua len GitHub.
setlocal
cd /d "%~dp0"
set "VENV=%USERPROFILE%\.tro_ly_tieu_thuong_venv"
set "PY=%VENV%\Scripts\python.exe"
set PYTHONUTF8=1
rem OpenBLAS (numpy/scikit-learn) mac dinh tao luong cho moi nhan CPU va xin bo nho dem cho tung luong;
rem may it RAM trong se bao "Memory allocation still failed". Bot khong can tinh nang -> 1 luong.
set OPENBLAS_NUM_THREADS=1
set OMP_NUM_THREADS=1
set MKL_NUM_THREADS=1

if not exist "%PY%" (
  echo [Lan dau] Tao moi truong Python tai %VENV% ...
  py -3.12 -m venv "%VENV%" 2>nul || python -m venv "%VENV%" || (
    echo Loi: chua cai Python 3.12. Cai tu python.org hoac: winget install Python.Python.3.12
    pause
    exit /b 1
  )
)
"%PY%" -m pip install -q --disable-pip-version-check -r requirements.txt || echo [Canh bao] Khong cai/kiem tra duoc thu vien. Neu da cai truoc do thi van chay binh thuong.

if /i "%~1"=="test" (
  "%PY%" kiem_thu_tu_dong.py --ui
  pause
  exit /b 0
)

echo Mo trinh duyet tai http://localhost:8501  (Ctrl+C de dung)
"%PY%" -m streamlit run app.py --server.port 8501 --browser.gatherUsageStats false
exit /b 0
