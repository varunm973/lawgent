# Quick Test Script for LawGent
# ==============================
# Tests the system with one command

Write-Host ""
Write-Host "🧪 Testing LawGent System..." -ForegroundColor Cyan
Write-Host ""

# Check if services are running
$backendOk = $false
$frontendOk = $false
$ollamaOk = $false

try {
    $health = Invoke-RestMethod -Uri "http://localhost:8000/health" -TimeoutSec 3
    $backendOk = $true
    Write-Host "✅ Backend running" -ForegroundColor Green
} catch {
    Write-Host "❌ Backend not running. Start with: cd D:\lawgent\backend; python dev_server.py" -ForegroundColor Red
}

try {
    Invoke-WebRequest -Uri "http://localhost:3000" -TimeoutSec 3 -UseBasicParsing | Out-Null
    $frontendOk = $true
    Write-Host "✅ Frontend running" -ForegroundColor Green
} catch {
    Write-Host "❌ Frontend not running. Start with: cd D:\lawgent\frontend; npm run dev" -ForegroundColor Red
}

try {
    Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -TimeoutSec 3 | Out-Null
    $ollamaOk = $true
    Write-Host "✅ Ollama running" -ForegroundColor Green
} catch {
    Write-Host "⚠️  Ollama not running. AI will use mock responses." -ForegroundColor Yellow
}

Write-Host ""

if ($backendOk) {
    Write-Host "Running automated test with 5 legal cases..." -ForegroundColor Cyan
    Write-Host ""
    
    cd D:\lawgent\backend
    python tests\test_5_legal_cases.py
    
    Write-Host ""
    Write-Host "Test complete! Check output above for results." -ForegroundColor Green
} else {
    Write-Host "Cannot run test - backend not started." -ForegroundColor Red
    Write-Host ""
    Write-Host "Start services first:" -ForegroundColor Yellow
    Write-Host "  .\start-lawgent.ps1" -ForegroundColor Cyan
}

Write-Host ""
