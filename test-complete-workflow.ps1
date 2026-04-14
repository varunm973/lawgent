#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Complete LawGent User Workflow Test
    
.DESCRIPTION
    Tests the entire user journey from registration to AI interaction
    
.EXAMPLE
    .\test-complete-workflow.ps1
#>

$ErrorActionPreference = "Continue"

# ANSI Colors
function Write-Title { param($Text) Write-Host "`n$('='*60)" -ForegroundColor Cyan; Write-Host $Text -ForegroundColor Cyan; Write-Host $('='*60) -ForegroundColor Cyan }
function Write-Success { param($Text) Write-Host "[OK] $Text" -ForegroundColor Green }
function Write-Failure { param($Text) Write-Host "[FAIL] $Text" -ForegroundColor Red }
function Write-Info { param($Text) Write-Host "[INFO] $Text" -ForegroundColor Yellow }

# Test Results
$script:results = @{
    Total = 0
    Passed = 0
    Failed = 0
    Tests = @()
}

function Add-TestResult {
    param(
        [string]$Name,
        [bool]$Passed,
        [string]$Message = ""
    )
    
    $script:results.Total++
    if ($Passed) {
        $script:results.Passed++
        Write-Success "$Name - $Message"
    } else {
        $script:results.Failed++
        Write-Failure "$Name - $Message"
    }
    
    $script:results.Tests += @{
        Name = $Name
        Passed = $Passed
        Message = $Message
        Timestamp = Get-Date
    }
}

Write-Title "[START] LAWGENT COMPLETE WORKFLOW TEST"
Write-Info "Starting comprehensive system test..."

# Configuration
$baseUrl = "http://localhost:8000"
$frontendUrl = "http://localhost:3001"
$testEmail = "test_$(Get-Random)@lawgent.com"
$testPassword = "TestPass123!"

# 1. Test Backend Health
Write-Title "1. BACKEND HEALTH CHECK"
try {
    $health = Invoke-RestMethod -Uri "$baseUrl/health" -Method Get -TimeoutSec 5
    Add-TestResult "Backend Health" $true "Server is running"
} catch {
    Add-TestResult "Backend Health" $false "Server not responding: $_"
    exit 1
}

# 2. Test User Registration
Write-Title "2. USER REGISTRATION"
$registerBody = @{
    email = $testEmail
    password = $testPassword
    full_name = "Test User $(Get-Random)"
    firm_name = "Test Law Firm"
} | ConvertTo-Json

try {
    $registerResponse = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/auth/register" `
        -Method Post `
        -Body $registerBody `
        -ContentType "application/json"
    
    $userId = $registerResponse.user_id
    Add-TestResult "User Registration" $true "User ID: $userId"
} catch {
    Add-TestResult "User Registration" $false "Failed: $_"
    exit 1
}

# 3. Test User Login
Write-Title "3. USER LOGIN"
$loginBody = "username=$testEmail" + "&" + "password=$testPassword"

try {
    $loginResponse = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/auth/login" `
        -Method Post `
        -Body $loginBody `
        -ContentType "application/x-www-form-urlencoded"
    
    $accessToken = $loginResponse.access_token
    $headers = @{ Authorization = "Bearer $accessToken" }
    Add-TestResult "User Login" $true "Token received"
} catch {
    Add-TestResult "User Login" $false "Failed: $_"
    exit 1
}

# 4. Test Get User Profile
Write-Title "4. USER PROFILE RETRIEVAL"
try {
    $profile = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/auth/me" `
        -Method Get `
        -Headers $headers
    
    Add-TestResult "Get Profile" $true "Email: $($profile.email)"
} catch {
    Add-TestResult "Get Profile" $false "Failed: $_"
}

# 5. Test Create Case
Write-Title "5. CASE CREATION"
$caseBody = @{
    title = "Property Dispute - Unauthorized Construction"
    case_number = "CIV/2024/$(Get-Random -Minimum 10000 -Maximum 99999)"
    case_type = "civil"
    court_type = "district"
    court_name = "District Court, South Delhi"
    client_name = "Rajesh Kumar"
    opposite_party = "Suresh Sharma and Ors"
} | ConvertTo-Json

try {
    $case = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/case-chats/" `
        -Method Post `
        -Body $caseBody `
        -ContentType "application/json" `
        -Headers $headers
    
    $caseId = $case.id
    Add-TestResult "Create Case" $true "Case ID: $caseId"
} catch {
    Add-TestResult "Create Case" $false "Failed: $_"
}

# 6. Test Get Cases List
Write-Title "6. GET CASES LIST"
try {
    $cases = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/case-chats/" `
        -Method Get `
        -Headers $headers
    
    Add-TestResult "Get Cases" $true "Retrieved case list"
} catch {
    Add-TestResult "Get Cases" $false "Failed: $_"
}

# 7. Test Get Case Details
Write-Title "7. GET CASE DETAILS"
try {
    $caseDetails = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/case-chats/$caseId" `
        -Method Get `
        -Headers $headers
    
    Add-TestResult "Get Case Details" $true "Case: $($caseDetails.title)"
} catch {
    Add-TestResult "Get Case Details" $false "Failed: $_"
}

# 8. Test AI Chat (with longer timeout)
Write-Title "8. AI CHAT INTERACTION"
$messageBody = @{
    content = "What are the key legal provisions for property disputes in India?"
} | ConvertTo-Json

try {
    Write-Info "Sending message to AI (this may take 30-60 seconds)..."
    $messageResponse = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/case-chats/$caseId/messages" `
        -Method Post `
        -Body $messageBody `
        -ContentType "application/json" `
        -Headers $headers `
        -TimeoutSec 90
    
    $aiResponseLength = $messageResponse.ai_response.content.Length
    Add-TestResult "AI Chat" $true "Response length: $aiResponseLength chars"
    Write-Host "`nAI Response Preview:" -ForegroundColor Magenta
    Write-Host $messageResponse.ai_response.content.Substring(0, [Math]::Min(200, $aiResponseLength)) -ForegroundColor White
} catch {
    if ($_.Exception.Message -like "*timed out*") {
        Add-TestResult "AI Chat" $false "Timeout - Ollama may be slow or unavailable"
    } else {
        Add-TestResult "AI Chat" $false "Failed: $_"
    }
}

# 9. Test Document Endpoints
Write-Title "9. DOCUMENT MANAGEMENT"
try {
    $documents = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/documents/" `
        -Method Get `
        -Headers $headers
    
    Add-TestResult "Get Documents" $true "Document list retrieved"
} catch {
    Add-TestResult "Get Documents" $false "Failed: $_"
}

# 10. Test Frontend Accessibility
Write-Title "10. FRONTEND ACCESSIBILITY"
try {
    $frontend = Invoke-WebRequest -Uri $frontendUrl -Method Get -TimeoutSec 5 -UseBasicParsing
    if ($frontend.StatusCode -eq 200) {
        Add-TestResult "Frontend Access" $true "Frontend is accessible"
    } else {
        Add-TestResult "Frontend Access" $false "Unexpected status: $($frontend.StatusCode)"
    }
} catch {
    Add-TestResult "Frontend Access" $false "Failed: $_"
}

# Test Summary
Write-Title "[SUMMARY] TEST RESULTS"
Write-Host ""
Write-Host "Total Tests: $($script:results.Total)" -ForegroundColor Cyan
Write-Host "Passed: $($script:results.Passed)" -ForegroundColor Green
Write-Host "Failed: $($script:results.Failed)" -ForegroundColor Red
Write-Host "Success Rate: $([Math]::Round(($script:results.Passed / $script:results.Total) * 100, 2))%" -ForegroundColor Yellow
Write-Host ""

if ($script:results.Failed -eq 0) {
    Write-Host "[SUCCESS] ALL TESTS PASSED!" -ForegroundColor Green
} else {
    Write-Host "[WARNING] SOME TESTS FAILED" -ForegroundColor Yellow
    Write-Host "`nFailed Tests:" -ForegroundColor Red
    $script:results.Tests | Where-Object { -not $_.Passed } | ForEach-Object {
        Write-Host "  - $($_.Name): $($_.Message)" -ForegroundColor Red
    }
}

Write-Host "`n$('='*60)" -ForegroundColor Cyan
$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
Write-Host "Test completed at $timestamp" -ForegroundColor Cyan
Write-Host $('='*60) -ForegroundColor Cyan
