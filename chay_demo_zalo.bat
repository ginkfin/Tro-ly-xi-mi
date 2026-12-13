@echo off
rem Tat: bam Ctrl+C MOT lan, hien "Terminate batch job (Y/N)?" thi go Y roi Enter.
rem DEMO DAY DU: bot tro ly tren Zalo + App Ngan hang Demo, chay tren cung laptop, dung chung du_lieu_zalo\
rem (app cap ma lien ket -> go vao Zalo -> bot nhan; huy lien ket trong app -> bot ngung tra loi may do).
rem   chay_demo_zalo.bat            : bot + app ngan hang
rem   chay_demo_zalo.bat du-phong   : bot khong goi AI (hieu y dinh bang quy tac)
rem CHI CHAY MOT BAN BOT cho moi token: tat chay_zalo_bot.bat truoc khi chay file nay.
setlocal
cd /d "%~dp0"
set "VENV=%USERPROFILE%\.tro_ly_tieu_thuong_venv"
set "PY=%VENV%\Scripts\python.exe"
set PYTHONUTF8=1
rem OpenBLAS (numpy/scikit-learn): 1 luong de khong bao "Memory allocation still failed" tren may it RAM.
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
for %%a in (%*) do (
  if /i "%%~a"=="du-phong" set "THAM_SO=--du-phong"
)
echo Mo App Ngan hang Demo o cua so rieng: http://localhost:8502   (0900 000 001 / Demo@2026)
start "App Ngan hang Demo" "%PY%" -m streamlit run app_ngan_hang.py --server.port 8502 --server.headless true --browser.gatherUsageStats false
rem cho Streamlit khoi dong ~6 giay. Dung ping thay timeout: chay tu Git Bash thi "timeout" bi goi nham lenh cua Git.
ping -n 7 127.0.0.1 >nul
start "" http://localhost:8502
echo Bot Zalo chay o cua so nay. Tat bot: Ctrl+C. Tat app: dong cua so "App Ngan hang Demo".
"%PY%" kenh_zalo.py %THAM_SO%
pause
exit /b 0
