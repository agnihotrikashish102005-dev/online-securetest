# OmniProctor AI - Windows PowerShell Startup Script

Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host "   OmniProctor AI - Online Exam & Proctoring Suite" -ForegroundColor Green
Write-Host "=======================================================" -ForegroundColor Cyan

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# 1. Database Migrations & Seeding
Write-Host "`n[1/3] Migrating Database & Seeding Accounts..." -ForegroundColor Yellow
Set-Location -Path "$ScriptDir\backend"
python manage.py migrate
python seed_demo_data.py

# 2. Launch Django
Write-Host "`n[2/3] Starting Django Backend on http://localhost:8000..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$ScriptDir\backend'; python manage.py runserver 0.0.0.0:8000"

# 3. Launch FastAPI
Write-Host "`n[3/3] Starting FastAPI Proctoring Microservice on http://localhost:8001..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$ScriptDir\proctoring_service'; python -m uvicorn main:app --host 0.0.0.0 --port 8001 --reload"

Write-Host "`n=======================================================" -ForegroundColor Cyan
Write-Host "  Services launched successfully!" -ForegroundColor Green
Write-Host "  Web App UI: http://localhost:8000/" -ForegroundColor White
Write-Host "  FastAPI Health: http://localhost:8001/health" -ForegroundColor White
Write-Host "  Demo Credentials:" -ForegroundColor Yellow
Write-Host "    Student : student / student123"
Write-Host "    Teacher : teacher / teacher123"
Write-Host "    Admin   : admin   / admin123"
Write-Host "=======================================================" -ForegroundColor Cyan
