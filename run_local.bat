@echo off
echo =======================================================
echo   OmniProctor AI - Online Exam & Proctoring Suite
echo =======================================================
echo.

echo [1/3] Applying database migrations...
cd /d "%~dp0backend"
python manage.py migrate
python seed_demo_data.py

echo.
echo [2/3] Starting Django Backend on http://localhost:8000 ...
start "OmniProctor - Django Backend (Port 8000)" cmd /k "cd /d %~dp0backend && python manage.py runserver 0.0.0.0:8000"

echo.
echo [3/3] Starting FastAPI Proctoring Service on ws://localhost:8001 ...
start "OmniProctor - FastAPI Service (Port 8001)" cmd /k "cd /d %~dp0proctoring_service && python -m uvicorn main:app --host 0.0.0.0 --port 8001 --reload"

echo.
echo =======================================================
echo   Services are running!
echo   Open your browser at: http://localhost:8000/
echo   Demo Accounts:
echo     Student: student / student123
echo     Teacher: teacher / teacher123
echo     Admin:   admin   / admin123
echo =======================================================
pause
