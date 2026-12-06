@echo off
echo ========================================================
echo   DARCA Defense SOC Console - Frontend Server (Port 5500)
echo ========================================================
cd /d "%~dp0frontend-react"
if exist node_modules (
    echo Starting Vite Dev Server on http://localhost:5500 ...
    call npm run dev
) else (
    echo Starting HTTP Static Server on http://localhost:5500 ...
    cd /d "%~dp0frontend"
    python -m http.server 5500
)
pause
