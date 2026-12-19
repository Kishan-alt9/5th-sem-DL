@echo off
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
 echo Create .venv first using the README.
 pause
 exit /b 1
)
if not exist "frontend\node_modules\esbuild" (
  call npm.cmd --prefix frontend ci --no-audit --no-fund
  if errorlevel 1 goto builderror
)
call npm.cmd --prefix frontend run build
if errorlevel 1 goto builderror
if not defined PHISHVISION_OFFLINE start "PhishVision list refresh" /b "%PY%" -m training.update_threats
echo React dashboard: http://127.0.0.1:8000/
"%PY%" -m uvicorn src.api:app --host 127.0.0.1 --port 8000 --no-access-log
if errorlevel 1 pause
exit /b
:builderror
echo Could not build React. Check that Node.js and npm are installed.
pause
exit /b 1
