@echo off
chcp 65001 >nul
title AuraOB - My Clinic
cd /d "%~dp0"

set PY=
where py >nul 2>nul && set PY=py
if "%PY%"=="" (where python >nul 2>nul && set PY=python)

if "%PY%"=="" (
  echo.
  echo   Python is not installed on this computer.
  echo   برنامج بايثون مش متسطب على الجهاز.
  echo.
  echo   Read README-ar.txt in this folder first - it is in Arabic.
echo   Install Python 3 from https://www.python.org/downloads/windows/
  echo   Tick "Add python.exe to PATH" in the installer, then run this file again.
  echo   نزّل بايثون من الرابط فوق، وعلّم على "Add python.exe to PATH" وانت بتسطبه.
  echo.
  start "" https://www.python.org/downloads/windows/
  pause
  exit /b 1
)

echo Starting AuraOB ... / جاري تشغيل البرنامج ...
start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:8770"
%PY% server.py
echo.
echo The program stopped. / البرنامج وقف.
echo If this was not on purpose, take a photo of this window and send it.
pause
