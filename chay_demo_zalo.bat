@echo off
rem Tat: bam Ctrl+C MOT lan, hien "Terminate batch job (Y/N)?" thi go Y roi Enter.
rem DEMO DAY DU: bot tro ly tren Zalo + App Ngan hang Demo, chay tren cung laptop, dung chung du_lieu_zalo\
rem (app cap ma lien ket -> go vao Zalo -> bot nhan; huy lien ket trong app -> bot ngung tra loi may do).
rem   chay_demo_zalo.bat            : bot + app ngan hang
rem   chay_demo_zalo.bat du-phong   : bot khong goi AI (hieu y dinh bang quy tac)
rem   chay_demo_zalo.bat ban-cu     : ban Vong 2 (tro ly cua mot ngan hang). Mac dinh: ben thu ba, 3 ngan hang A/B/C
rem   chay_demo_zalo.bat ngay-thi   : gia lap 17:45 ngay 28/12/2026 (so khop slide va kich ban demo; dong ho dung yen o 17:45)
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
set "NGAY_THI="
set "XI_MI_CHE_DO=ben_thu_ba"
for %%a in (%*) do (
  if /i "%%~a"=="du-phong" set "THAM_SO=--du-phong"
  if /i "%%~a"=="ban-cu" set "XI_MI_CHE_DO=ngan_hang"
  if /i "%%~a"=="ngay-thi" set "NGAY_THI=--ngay 28/12/2026 --gio 17:45"
)
echo Che do: %XI_MI_CHE_DO%
rem Ket noi ngan hang (luong chuyen huong): bot gui duong dan -> trang ngan hang (cong 8502) -> Dong y -> ngan hang chuyen
rem trinh duyet ve hom thu cua Xi Mi (cong 8503, bot tu mo). Mac dinh "localhost": chi bam duoc tren laptop nay.
rem Muon bam tu dien thoai cung Wi-Fi: bo "rem" o dong duoi, thay bang dia chi IPv4 cua laptop (xem bang ipconfig).
rem Windows hoi tuong lua thi chon "Allow" cho mang Private. Bot va app phai cung mot gia tri (file nay mo ca hai).
rem set "XI_MI_DIA_CHI=192.168.1.23"
echo Mo App Ngan hang Demo o cua so rieng: http://localhost:8502   (0900 000 001 / Demo@2026)
start "App Ngan hang Demo" "%PY%" -m streamlit run app_ngan_hang.py --server.port 8502 --server.headless true --browser.gatherUsageStats false
rem cho Streamlit khoi dong ~6 giay. Dung ping thay timeout: chay tu Git Bash thi "timeout" bi goi nham lenh cua Git.
ping -n 7 127.0.0.1 >nul
start "" http://localhost:8502
echo Bot Zalo chay o cua so nay. Tat bot: Ctrl+C. Tat app: dong cua so "App Ngan hang Demo".
if defined NGAY_THI echo Gia lap ngay thi: 17:45 ngay 28/12/2026
"%PY%" kenh_zalo.py %THAM_SO% %NGAY_THI%
pause
exit /b 0
