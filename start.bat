@echo off
cd /d "%~dp0"
echo Starting StopHap.tv on http://127.0.0.1:8080 ...
echo Admin panel: http://127.0.0.1:8080/admin (default password: admin123)
python server.py
pause
