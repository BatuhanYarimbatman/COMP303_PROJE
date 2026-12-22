@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"

rem Anaconda kuruluysa onu, yoksa normal python'u kullan
if exist "%USERPROFILE%\anaconda3\Scripts\activate.bat" (
  call "%USERPROFILE%\anaconda3\Scripts\activate.bat"
) else if exist "%ProgramData%\anaconda3\Scripts\activate.bat" (
  call "%ProgramData%\anaconda3\Scripts\activate.bat"
)

python -c "import requests, sklearn, pandas" 2>nul
if errorlevel 1 python -m pip install -r requirements.txt

python baslat.py
pause
