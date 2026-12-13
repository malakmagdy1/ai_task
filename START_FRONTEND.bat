@echo off
cd /d "%~dp0frontend"
if not exist "node_modules" (
  echo Node packages not installed. Run npm install in the frontend folder first.
  pause
  exit /b 1
)
npm run dev
pause
