@echo off
setlocal
set "ROOT=%~dp0"

echo ===================================================
echo   Bellad Accounts V3 - Starting Demo Servers
echo ===================================================
echo.

if not exist "%ROOT%backend\.venv\Scripts\uvicorn.exe" (
    echo [ERROR] Python venv not found at backend\.venv
    echo Please create it and install requirements first.
    pause
    exit /b 1
)

if not exist "%ROOT%frontend\node_modules" (
    echo [ERROR] node_modules not found in frontend
    echo Please run npm install in frontend first.
    pause
    exit /b 1
)

echo [1/2] Starting FastAPI Backend on http://127.0.0.1:8000 ...
start "Bellad-API" cmd /k "cd /d ""%ROOT%backend"" && .venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload"

echo [2/2] Starting Next.js Frontend on http://localhost:3000 ...
start "Bellad-Web" cmd /k "cd /d ""%ROOT%frontend"" && npm run dev -- --port 3000"

timeout /t 4 /nobreak >nul
echo.
echo Servers are starting!
echo   Frontend : http://localhost:3000
echo   API Docs : http://127.0.0.1:8000/docs
echo.
echo Run stop.bat anytime to stop both servers.
start "" http://localhost:3000
endlocal
