@echo off
setlocal
cd /d "%~dp0"
if exist .venv\Scripts\python.exe goto install
where py >nul 2>nul
if errorlevel 1 (python -m venv .venv) else (py -3.12 -m venv .venv)
if errorlevel 1 goto failed
:install
.venv\Scripts\python.exe -m pip install -r locks\core.txt
if errorlevel 1 goto failed
set PT_MODE=demo
set PT_ALLOW_CLOUD=false
set PT_ENCODER=hash
set PT_GENERATOR=extractive
set PT_BACKEND=numpy
set PT_PIPELINE=native
echo PraxisTrace AI  http://127.0.0.1:8040/
.venv\Scripts\python.exe -m praxistrace serve
if not errorlevel 1 exit /b 0
:failed
echo Python 3.12 und Internet fuer die Erstinstallation erforderlich.
pause
exit /b 1
