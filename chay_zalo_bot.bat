@echo off
rem Tat: bam Ctrl+C MOT lan, hien "Terminate batch job (Y/N)?" thi go Y roi Enter.
rem Chay tro ly tren Zalo Bot Platform (kenh demo). Can ZALO_BOT_TOKEN trong .streamlit\secrets.toml
rem   chay_zalo_bot.bat            : bot + mo Streamlit (tab "Zalo - phia sau man hinh" cho BGK)
rem   chay_zalo_bot.bat chi-bot    : chi chay bot (may luon bat cho BGK dung thu)
rem   chay_zalo_bot.bat du-phong   : khong goi Gemini (hieu y dinh bang quy tac)
rem CHI CHAY MOT BAN BOT cho moi token.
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

set "THAM_SO="
set "KEM_APP=1"
for %%a in (%*) do (
  if /i "%%~a"=="du-phong" set "THAM_SO=--du-phong"
  if /i "%%~a"=="chi-bot" set "KEM_APP="
)
if defined KEM_APP (
  echo Mo Streamlit o cua so rieng, sau do mo trinh duyet tai http://localhost:8501
  start "Tro ly - Streamlit" "%PY%" -m streamlit run app.py --server.port 8501 --server.headless true --browser.gatherUsageStats false
  rem cho Streamlit khoi dong ~6 giay. Dung ping thay timeout: chay tu Git Bash thi "timeout" bi goi nham lenh cua Git.
  ping -n 7 127.0.0.1 >nul
  start "" http://localhost:8501
)
"%PY%" kenh_zalo.py %THAM_SO%
pause
exit /b 0
