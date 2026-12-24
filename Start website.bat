@echo off
title 3D BMW M2 - close this window to stop the website
cd /d "%~dp0"
set URL=http://localhost:8001

rem Already running? Then just open it.
curl -s -m 3 %URL%/audio/v8.js | findstr /c:"liftOff" >nul && (start "" %URL% & exit /b)

where python >nul 2>nul || (echo Python was not found. Install it from python.org, then try again. & pause & exit /b 1)

echo The website is running at %URL%
echo Keep this window open. Close it to stop the website.
echo.
rem Open the browser a second after the server starts.
start "" /b cmd /c "ping -n 2 127.0.0.1 >nul & start %URL%"
python -m http.server 8001 --bind 127.0.0.1
echo.
echo The website stopped. If you see an error above, something else may be using port 8001.
pause
