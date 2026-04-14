# Start Backend in Background
Write-Host "Starting Backend Server..." -ForegroundColor Cyan
Start-Job -Name "LawGentBackend" -ScriptBlock {
    Set-Location "D:\lawgent\backend"
    python dev_server.py
} | Out-Null

# Wait for backend to start
Write-Host "Waiting for backend to start..." -ForegroundColor Cyan
Start-Sleep -Seconds 5

# Check if backend is running
$backendStatus = Get-Job -Name "LawGentBackend" -ErrorAction SilentlyContinue
if ($backendStatus.State -eq "Running") {
    Write-Host "✅ Backend started successfully" -ForegroundColor Green
} else {
    Write-Host "❌ Backend failed to start" -ForegroundColor Red
    exit 1
}

# Run the test
Write-Host "`nRunning Workflow Test..." -ForegroundColor Cyan
Set-Location "D:\lawgent"
python test_complete_upload.py

# Cleanup
Write-Host "`nCleaning up..." -ForegroundColor Cyan
Get-Job -Name "LawGentBackend" | Stop-Job
Get-Job -Name "LawGentBackend" | Remove-Job

Write-Host "`n✅ Test Complete" -ForegroundColor Green
