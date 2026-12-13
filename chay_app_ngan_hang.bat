@echo off
rem Tat: bam Ctrl+C MOT lan, hien "Terminate batch job (Y/N)?" thi go Y roi Enter.
rem Chi mo App Ngan hang Demo (app rieng, cong 8502). Bot Zalo chay rieng bang chay_zalo_bot.bat chi-bot
rem (hoac dung chay_demo_zalo.bat de mo ca hai cung luc).
setlocal
cd /d "%~dp0"
set "VENV=%USERPROFILE%\.tro_ly_tieu_thuong_venv"
set "PY=%VENV%\Scripts\python.exe"
set PYTHONUTF8=1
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

echo App Ngan hang Demo: http://localhost:8502   (dang nhap 0900 000 001 / Demo@2026)
start "App Ngan hang Demo" "%PY%" -m streamlit run app_ngan_hang.py --server.port 8502 --server.headless true --browser.gatherUsageStats false
ping -n 7 127.0.0.1 >nul
start "" http://localhost:8502
echo Da mo. Tat app: dong cua so "App Ngan hang Demo".
exit /b 0
