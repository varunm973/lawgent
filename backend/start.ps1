#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Start LawGent Backend Development Server
    
.DESCRIPTION
    Starts the LawGent backend server with proper error handling
    
.EXAMPLE
    .\start.ps1
#>

$ErrorActionPreference = "Stop"

Write-Host "🚀 Starting LawGent Backend Server..." -ForegroundColor Cyan
Write-Host ""

# Change to backend directory
Set-Location $PSScriptRoot

# Check if Python is available
try {
    $pythonVersion = python --version 2>&1
    Write-Host "✅ Python: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "❌ Python not found. Please install Python 3.10+" -ForegroundColor Red
    exit 1
}

# Check if dev_server.py exists
if (-not (Test-Path "dev_server.py")) {
    Write-Host "❌ dev_server.py not found in current directory" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "============================================================" -ForegroundColor Yellow
Write-Host " Starting LawGent Development Server" -ForegroundColor Yellow
Write-Host " API: http://localhost:8000" -ForegroundColor Yellow
Write-Host " Docs: http://localhost:8000/docs" -ForegroundColor Yellow
Write-Host " Press CTRL+C to stop" -ForegroundColor Yellow
Write-Host "============================================================" -ForegroundColor Yellow
Write-Host ""

# Start the server
try {
    python dev_server.py
} catch {
    Write-Host ""
    Write-Host "❌ Server stopped with error" -ForegroundColor Red
    exit 1
}
