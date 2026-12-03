@echo off
cd /d "%~dp0"
if not exist .env copy .env.example .env >nul
where docker >nul 2>&1
if errorlevel 1 (
  echo Docker not found. Install Docker Desktop first.
  pause
  exit /b 1
)
docker compose up --build -d
if errorlevel 1 (
  echo Docker Compose returned an error. Check Docker Desktop.
  pause
  exit /b 1
)
echo.
echo SportStat: http://localhost:5173
echo FastAPI docs: http://localhost:8000/docs
echo Demo login: demo@sportstat.example.com / Demo12345!
pause
