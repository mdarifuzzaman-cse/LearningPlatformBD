@echo off
REM ==========================================================
REM LearningPlatformBD - Production launcher (waitress)
REM Serves the site on http://0.0.0.0:8000
REM Stop the server with Ctrl+C in this window.
REM ==========================================================

cd /d E:\Projects\LearningPlatformBD

venv\Scripts\waitress-serve.exe --listen=0.0.0.0:8000 learning_platform.wsgi:application

pause
