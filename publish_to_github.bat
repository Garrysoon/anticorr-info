@echo off
cd /d "%~dp0"
echo [1/2] Building static site into docs\ ...
python build_static.py
if errorlevel 1 (
    py build_static.py
    if errorlevel 1 (
        echo Build failed! Make sure Python 3 is installed.
        pause
        exit /b 1
    )
)
echo [2/2] Publishing to GitHub (anticorr.info) ...
git add -A
git commit -m "Update AntiCorr.info"
git pull --rebase origin main
git push origin main
echo Done! Changes will appear on https://anticorr.info within 1-2 minutes.
pause
