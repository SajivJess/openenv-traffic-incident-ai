@echo off
echo ============================================
echo   CityGrid Traffic AI - Starting Services
echo ============================================
echo.

echo [1/2] Starting Backend (port 8000)...
start "CityGrid-Backend" cmd /k "cd /d %~dp0 && python -m server.app"

echo Waiting for backend to initialize...
timeout /t 3 /nobreak >nul

echo [2/2] Starting Frontend (port 5173)...
start "CityGrid-Frontend" cmd /k "cd /d %~dp0\frontend && npm run dev"

echo.
echo ============================================
echo   Both services starting...
echo   Backend:  http://localhost:8000
echo   Frontend: http://localhost:5173
echo ============================================
echo.
echo Opening dashboard in browser...
timeout /t 4 /nobreak >nul
start http://localhost:5173
