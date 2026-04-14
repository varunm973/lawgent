# LawGent Quick Start Script
# ==========================
# Starts all services needed for LawGent

Write-Host ""
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  🏛️  LawGent - Starting All Services" -ForegroundColor Green
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""

$services = @()

# Check if Ollama is running
Write-Host "[1/3] Checking AI Engine (Ollama)..." -ForegroundColor Yellow
try {
    $ollamaCheck = Invoke-WebRequest -Uri "http://localhost:11434/api/tags" -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
    Write-Host "      ✅ Ollama is running" -ForegroundColor Green
    $services += "Ollama: Running"
} catch {
    Write-Host "      ⚠️  Ollama not running. Starting..." -ForegroundColor Yellow
    Write-Host "      Run in separate terminal: ollama serve" -ForegroundColor Cyan
    $services += "Ollama: Manual start needed"
}

Write-Host ""
Write-Host "[2/3] Starting Backend API..." -ForegroundColor Yellow

# Check if backend is already running
try {
    $backendCheck = Invoke-WebRequest -Uri "http://localhost:8000/health" -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
    Write-Host "      ⚠️  Backend already running on port 8000" -ForegroundColor Yellow
} catch {
    # Start backend in new window
    Start-Process powershell -ArgumentList @(
        "-NoExit",
        "-Command",
        "cd D:\lawgent\backend; Write-Host 'Starting Backend API...' -ForegroundColor Green; python dev_server.py"
    )
    Write-Host "      ✅ Backend starting in new window" -ForegroundColor Green
    $services += "Backend: http://localhost:8000"
    Start-Sleep -Seconds 3
}

Write-Host ""
Write-Host "[3/3] Starting Frontend..." -ForegroundColor Yellow

# Check if frontend is already running
try {
    $frontendCheck = Invoke-WebRequest -Uri "http://localhost:3000" -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
    Write-Host "      ⚠️  Frontend already running on port 3000" -ForegroundColor Yellow
} catch {
    # Start frontend in new window
    Start-Process powershell -ArgumentList @(
        "-NoExit",
        "-Command",
        "cd D:\lawgent\frontend; Write-Host 'Starting Frontend...' -ForegroundColor Green; npm run dev"
    )
    Write-Host "      ✅ Frontend starting in new window" -ForegroundColor Green
    $services += "Frontend: http://localhost:3000"
    Start-Sleep -Seconds 5
}

Write-Host ""
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  🚀 LawGent Services Status" -ForegroundColor Green
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""

# Final health check
Write-Host "Performing health checks..." -ForegroundColor Yellow
Write-Host ""

# Check Backend
try {
    $health = Invoke-RestMethod -Uri "http://localhost:8000/health" -TimeoutSec 5
    Write-Host "  ✅ Backend API:  http://localhost:8000" -ForegroundColor Green
    Write-Host "     Status: $($health.status)" -ForegroundColor White
} catch {
    Write-Host "  ❌ Backend API:  Not responding (may still be starting)" -ForegroundColor Red
}

# Check Frontend
try {
    $frontendCheck = Invoke-WebRequest -Uri "http://localhost:3000" -TimeoutSec 5 -UseBasicParsing
    Write-Host "  ✅ Frontend:     http://localhost:3000" -ForegroundColor Green
} catch {
    Write-Host "  ⚠️  Frontend:     Not responding yet (may still be starting)" -ForegroundColor Yellow
}

# Check Ollama
try {
    $ollama = Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -TimeoutSec 3
    Write-Host "  ✅ AI Engine:    http://localhost:11434" -ForegroundColor Green
    if ($ollama.models) {
        Write-Host "     Models: $($ollama.models.Length) available" -ForegroundColor White
    }
} catch {
    Write-Host "  ❌ AI Engine:    Not running" -ForegroundColor Red
    Write-Host "     Run: ollama serve" -ForegroundColor Cyan
}

Write-Host ""
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  📚 Quick Links" -ForegroundColor Green
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Application:    http://localhost:3000" -ForegroundColor White
Write-Host "  API Docs:       http://localhost:8000/docs" -ForegroundColor White
Write-Host "  API Health:     http://localhost:8000/health" -ForegroundColor White
Write-Host ""
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  🧪 Test the System" -ForegroundColor Green
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "  1. Open browser: http://localhost:3000" -ForegroundColor White
Write-Host "  2. Register account" -ForegroundColor White
Write-Host "  3. Create new case" -ForegroundColor White
Write-Host "  4. Ask: 'What is Section 302 IPC?'" -ForegroundColor White
Write-Host "  5. Generate strategy" -ForegroundColor White
Write-Host ""
Write-Host "  Or run automated test:" -ForegroundColor Yellow
Write-Host "  cd D:\lawgent\backend" -ForegroundColor Cyan
Write-Host "  python tests\test_5_legal_cases.py" -ForegroundColor Cyan
Write-Host ""
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  Press Ctrl+C in service windows to stop" -ForegroundColor Yellow
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""
