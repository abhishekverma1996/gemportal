@echo off
cd /d "%~dp0"
echo Starting GeM Bid Automated Scanner...
python public\python\scheduled_scanner.py
pause