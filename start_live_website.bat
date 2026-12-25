@echo off
title Learning Platform BD — Live Server & Fast Cloudflare Web Address
cd /d "%~dp0"
echo ============================================================
echo   Learning Platform BD — Starting Production Web Server
echo ============================================================
echo Local PC:    http://127.0.0.1:8000
echo Local Wi-Fi: http://10.130.54.90:8000
echo.
start "LPBD-Waitress-Server" cmd /k "venv\Scripts\waitress-serve.exe --host=0.0.0.0 --port=8000 --threads=8 learning_platform.wsgi:application"
timeout /t 3 /nobreak >nul
if exist "bin\cloudflared.exe" (
    echo Starting Fast Public HTTPS Web Address (Cloudflare Tunnel)...
    bin\cloudflared.exe tunnel --url http://127.0.0.1:8000
) else (
    echo Starting Public HTTPS Web Address...
    ssh -o StrictHostKeyChecking=no -o ServerAliveInterval=30 -R 80:127.0.0.1:8000 nokey@localhost.run
)
pause
