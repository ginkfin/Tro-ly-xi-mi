@echo off
rem SO SANH CAC AI dang co khoa trong .streamlit\secrets.toml (Claude, Viettel, Gemini) tren cung mot bo cau.
rem Moi AI goi khoang 18 lan, mat 1-2 phut. Ket qua: so_sanh_ai.md
rem   chay_so_sanh_ai.bat                  : do moi AI co khoa
rem   chay_so_sanh_ai.bat --chi viettel    : chi do mot AI
setlocal
cd /d "%~dp0"
set "VENV=%USERPROFILE%\.tro_ly_tieu_thuong_venv"
set "PY=%VENV%\Scripts\python.exe"
set PYTHONUTF8=1
set OPENBLAS_NUM_THREADS=1
set OMP_NUM_THREADS=1
set MKL_NUM_THREADS=1
if not exist "%PY%" (
  echo Chua co moi truong Python. Chay chay_demo_zalo.bat mot lan truoc.
  pause
  exit /b 1
)
"%PY%" so_sanh_ai.py %*
pause
exit /b 0