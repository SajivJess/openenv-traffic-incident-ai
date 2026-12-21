@echo off
echo ============================================
echo   CityGrid Traffic AI - Starting Services
echo ============================================
echo.

echo [1/2] Starting Backend (port 8000)...
start "CityGrid-Backend" cmd /k "cd /d %~dp0 && python -m server.app"

echo Waiting for backend to initialize...
timeout /t 3 /nobreak >nul

echo [2/2] Starting Streamlit Dashboard (port 8501)...
start "CityGrid-Dashboard" cmd /k "cd /d %~dp0 && streamlit run dashboard.py --server.port 8501"

echo.
echo ============================================
echo   Both services starting...
echo   Backend:   http://localhost:8000
echo   Dashboard: http://localhost:8501
echo ============================================
echo.
echo Opening dashboard in browser...
timeout /t 4 /nobreak >nul
start http://localhost:8501
