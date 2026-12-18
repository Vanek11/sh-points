@echo off
chcp 65001 >nul
cd /d "%~dp0"
python prime_scanner.py %*
pause
