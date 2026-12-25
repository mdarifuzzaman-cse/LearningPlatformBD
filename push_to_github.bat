@echo off
title Push LearningPlatformBD to GitHub (24/7 Cloud Deploy)
cd /d "%~dp0"
echo ============================================================
echo   Pushing LearningPlatformBD to GitHub:
echo   https://github.com/mdarifuzzaman-cse/LearningPlatformBD
echo ============================================================
echo.
echo NOTE: Make sure you created an empty repository named
echo       "LearningPlatformBD" at https://github.com/new first!
echo.
echo When a GitHub login window appears, click "Sign in with your browser".
echo.
git config credential.helper manager
git push -u origin main
echo.
if %ERRORLEVEL% EQU 0 (
    echo SUCCESS! Code pushed to GitHub!
    echo Next step: Open https://dashboard.render.com/blueprints
    echo Select "LearningPlatformBD" and click Apply!
) else (
    echo Push failed. Check that https://github.com/mdarifuzzaman-cse/LearningPlatformBD exists.
)
pause
