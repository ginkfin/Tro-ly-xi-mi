@echo off
rem Tao file khoa .streamlit\secrets.toml cho may nay.
rem Chay mot lan, truoc khi dung chay_demo_zalo.bat / chay_zalo_bot.bat.
rem File tao ra KHONG BAO GIO dua len GitHub hay gui cho ai (da co trong .gitignore).
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ================================================================
echo   TAO FILE KHOA cho Tro ly Tieu thuong
echo ================================================================
echo.
echo File se tao: %CD%\.streamlit\secrets.toml
echo.
echo Luu y: dung chia se man hinh luc go khoa.
echo.

if not exist ".streamlit\secrets.toml" goto HOI_TOKEN
echo [!] File khoa DA CO SAN.
set "GHIDE="
set /p GHIDE="Ghi de len file cu? (y/N): "
if /i "!GHIDE!"=="y" goto HOI_TOKEN
echo Khong thay doi gi. Dong cua so nay.
pause
exit /b 0

:HOI_TOKEN
echo.
echo ---------------------------------------------------------------
echo  1/3  TOKEN BOT ZALO
echo ---------------------------------------------------------------
echo  Cach lay: mo Zalo, tim tai khoan "Zalo Bot Manager" -^> Tao bot.
echo  Ten bot PHAI bat dau bang chu "Bot", vd: Bot Tro ly Tieu thuong Demo
echo  (dung dat ten ngan hang that). Zalo nhan token ve, copy token do.
echo.
echo  TU TAO BOT RIENG, dung xin token cua nguoi khac:
echo  mot token chi chay duoc MOT ban bot cung luc, hai may cung token
echo  thi hai bot gianh tin nhan nhau, ca hai deu loi.
echo.
echo  (Khong co cung duoc - bo trong roi Enter. Luc do van xem duoc
echo   app ngan hang va ban web, chi la khong chay duoc tren Zalo.)
echo.
set "ZTOKEN="
set /p ZTOKEN="Dan token bot Zalo vao day: "

echo.
echo ---------------------------------------------------------------
echo  2/3  KHOA GEMINI API
echo ---------------------------------------------------------------
echo  Cach lay (mien phi):
echo    1. Mo https://aistudio.google.com/apikey
echo    2. Dang nhap bang tai khoan Google
echo    3. Bam "Create API key" -^> "Create API key in new project"
echo    4. Bam bieu tuong copy de chep khoa (khoa bat dau bang AIza...)
echo.
echo  Goi mien phi khoang 20 luot/ngay cho moi mo hinh, tinh theo khoa,
echo  nen moi nguoi dung khoa rieng.
echo.
echo  (Khong co cung chay duoc - bo trong roi Enter, bot hieu y dinh
echo   bang quy tac. Luc chay go: chay_demo_zalo.bat du-phong)
echo.
set "GKEY="
set /p GKEY="Dan khoa Gemini vao day: "

echo.
echo ---------------------------------------------------------------
echo  3/3  KHOA VIETTEL AI (tuy chon)
echo ---------------------------------------------------------------
echo  Mo hinh VAI-1.3 cua Viettel, xu ly trong nuoc. Cach lay:
echo    1. Mo https://platform.viettelai.vn, bam "Trai nghiem ngay"
echo    2. Dang ky tai khoan (tang 60.000 credits)
echo    3. Tao API key trong trang quan ly, chep khoa
echo  Co nhieu khoa thi bot tu chuyen sang khoa khac khi mot cai loi.
echo.
echo  (Khong co thi bo trong roi Enter.)
echo.
set "VKEY="
set /p VKEY="Dan khoa Viettel AI vao day: "

if not exist ".streamlit" mkdir ".streamlit"
> ".streamlit\secrets.toml" echo # File khoa rieng cua may nay - KHONG dua len GitHub, KHONG gui cho ai.
>> ".streamlit\secrets.toml" echo ZALO_BOT_TOKEN = "!ZTOKEN!"
>> ".streamlit\secrets.toml" echo GEMINI_API_KEY = "!GKEY!"
if not "!VKEY!"=="" >> ".streamlit\secrets.toml" echo VIETTEL_API_KEY = "!VKEY!"

echo.
echo ================================================================
echo  XONG. Da tao: %CD%\.streamlit\secrets.toml
echo ================================================================
echo.
if "!ZTOKEN!"=="" goto KHONG_TOKEN
if "!GKEY!!VKEY!"=="" goto CO_TOKEN_KHONG_KHOA
echo  Buoc tiep: bam dup chay_demo_zalo.bat
goto XONG

:CO_TOKEN_KHONG_KHOA
echo  Chua co khoa AI -^> buoc tiep: chay_demo_zalo.bat du-phong
goto XONG

:KHONG_TOKEN
echo  [!] Chua co token Zalo -^> chay chay_app_ngan_hang.bat hoac
echo      chay_local.bat de xem truoc, chua chay duoc tren Zalo.
echo      Co token roi thi mo lai file nay.

:XONG
echo.
pause
exit /b 0
