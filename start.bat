@echo off
REM Guroro launcher: start backend + frontend, then open the browser.
setlocal

set "ROOT=%~dp0"
set "BACKEND=%ROOT%backend"
set "FRONTEND=%ROOT%frontend"
set "PY=%BACKEND%\.venv\Scripts\python.exe"

if not exist "%PY%" (
  echo [ERROR] Python venv not found: %PY%
  echo Please create the venv and install backend dependencies first.
  pause
  exit /b 1
)

if not exist "%FRONTEND%\node_modules" (
  echo [ERROR] Frontend dependencies not found: %FRONTEND%\node_modules
  echo Please run "npm install" in the frontend folder first.
  pause
  exit /b 1
)

echo Starting backend on http://127.0.0.1:8000 ...
start "Guroro Backend" /D "%BACKEND%" cmd /k ".\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

echo Starting frontend on http://localhost:3000 ...
start "Guroro Frontend" /D "%FRONTEND%" cmd /k "npm run dev"

echo Waiting for the frontend to be ready, then opening the browser ...
powershell -NoProfile -WindowStyle Hidden -Command "1..120 | %% { try { (New-Object Net.Sockets.TcpClient('127.0.0.1',3000)).Close(); Start-Process 'http://localhost:3000'; break } catch { Start-Sleep -Milliseconds 500 } }"

exit /b 0
