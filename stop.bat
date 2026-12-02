@echo off
setlocal

echo ===================================================
echo   Bellad Accounts V3 - Stopping Demo Servers
echo ===================================================
echo.

echo Stopping processes on ports 8000 (FastAPI) and 3000 (Next.js)...
powershell -NoProfile -Command "foreach ($port in 8000, 3000) { Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue } }"

echo Closing server terminal windows...
taskkill /FI "WINDOWTITLE eq Bellad-API*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Bellad-Web*" /T /F >nul 2>&1

echo.
echo Done. Both servers have been stopped.
endlocal
