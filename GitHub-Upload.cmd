@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (python scripts\publish.py --public) else (py -3.12 scripts\publish.py --public)
pause
