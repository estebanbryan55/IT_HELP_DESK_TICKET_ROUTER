@echo off
rem Week 16: starts the Laravel API (port 8016), the automation scheduler, and the
rem Flutter Web app (port 5016) in three windows. Ports differ from Weeks 14/15
rem (8000/5000, 8015/5015) so the weeks can run side by side.
cd /d "%~dp0"

start "Week 16 Help Desk API (keep open)" cmd /k "cd /d "%~dp0backend" && php artisan serve --port=8016"

start "Week 16 Scheduler - SLA scan, notifications, summary (keep open)" cmd /k "cd /d "%~dp0backend" && php artisan schedule:work"

timeout /t 3 /nobreak >nul

start "Week 16 Help Desk Web App (keep open)" cmd /k "cd /d "%~dp0frontend" && flutter run -d chrome --web-port 5016 --dart-define=API_BASE_URL=http://127.0.0.1:8016/api/v1"

echo.
echo Three windows were opened. Chrome will open at http://localhost:5016 in about a minute.
echo Login: supervisor@example.test   Password: Demo-Pass-2026!   (Operations icon in the top bar)
echo Readiness: http://127.0.0.1:8016/api/v1/health     Liveness: http://127.0.0.1:8016/api/v1/health/live
echo.
echo Note: "php artisan serve" is environment A (development). For performance numbers use
echo environment B: bash tools/env-b.sh start 4   (see docs/deployment-evaluation.md)
echo.
pause
