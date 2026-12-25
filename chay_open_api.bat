@echo off
rem Tat: bam Ctrl+C MOT lan, hien "Terminate batch job (Y/N)?" thi go Y roi Enter.
rem Open API gia lap cua 3 ngan hang (Demo, Sen, Lua) qua HTTP, co trang tai lieu /docs cho ban giam khao xem.
rem Dung chung du_lieu_zalo\ voi bot va app: yeu cau tao o day hien trong app ngan hang, va nguoc lai.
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
"%PY%" -m pip install -q --disable-pip-version-check -r requirements.txt -r requirements_api.txt || echo [Canh bao] Khong cai/kiem tra duoc thu vien. Neu da cai truoc do thi van chay binh thuong.

echo Open API gia lap: http://localhost:8600/docs
start "" cmd /c "ping -n 4 127.0.0.1 >nul & start http://localhost:8600/docs"
"%PY%" api_http.py
pause
exit /b 0
