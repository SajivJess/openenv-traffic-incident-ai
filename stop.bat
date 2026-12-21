@echo off
echo ============================================
echo   CityGrid Traffic AI - Stopping Services
echo ============================================
echo.

echo Stopping Backend (uvicorn)...
taskkill /F /FI "WINDOWTITLE eq CityGrid-Backend*" >nul 2>&1
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8000 ^| findstr LISTENING') do (
    taskkill /F /PID %%a >nul 2>&1
)

echo Stopping Dashboard (streamlit)...
taskkill /F /FI "WINDOWTITLE eq CityGrid-Dashboard*" >nul 2>&1
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8501 ^| findstr LISTENING') do (
    taskkill /F /PID %%a >nul 2>&1
)

echo.
echo All services stopped.
echo ============================================
