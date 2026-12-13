@echo off
rem Tat: bam Ctrl+C MOT lan, hien "Terminate batch job (Y/N)?" thi go Y roi Enter.
rem KIEM THU GEMINI THAT (ton luot goi Gemini - goi mien phi co gioi han moi ngay, bot Zalo dung chung so luot nay).
rem TAT BOT ZALO truoc khi chay. Khong chay ngay truoc buoi demo.
rem   chay_kiem_thu_gemini.bat            : 24 cau chon loc
rem   chay_kiem_thu_gemini.bat --tiep     : chay tiep cac cau con thieu (vd hom truoc het luot)
rem   chay_kiem_thu_gemini.bat --tat-ca   : toan bo ~170 cau (can nhieu ngay neu dung goi mien phi)
rem Bao cao: du_lieu_zalo\kiem_thu_gemini\bao_cao.md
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
"%PY%" kiem_thu_gemini.py %*
pause
exit /b 0
