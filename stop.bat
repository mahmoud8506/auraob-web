@echo off
chcp 65001 >nul
taskkill /IM AuraOB.exe /F >nul 2>nul
if errorlevel 1 (
  echo AuraOB is not running. / البرنامج مش شغال.
) else (
  echo AuraOB stopped. / تم إغلاق البرنامج.
)
timeout /t 2 >nul
