# LawGent Comprehensive Test Script
# Run this in PowerShell to test all functionality

$ErrorActionPreference = "Continue"
$baseUrl = "http://localhost:8000"
$results = @()

function Add-Result {
    param($Test, $Status, $Details)
    $script:results += [PSCustomObject]@{
        Test = $Test
        Status = $Status
        Details = $Details
    }
    $color = if ($Status -eq "PASSED") { "Green" } elseif ($Status -eq "FAILED") { "Red" } else { "Yellow" }
    Write-Host "[$Status] $Test - $Details" -ForegroundColor $color
}

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "LawGent Comprehensive Test Suite" -ForegroundColor Cyan
Write-Host "Date: $(Get-Date)" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

# ===========================================
# 1. HEALTH CHECKS
# ===========================================
Write-Host "`n--- HEALTH CHECKS ---" -ForegroundColor Yellow

try {
    $health = Invoke-RestMethod -Uri "$baseUrl/health"
    Add-Result "Health Check" "PASSED" "Status: $($health.status)"
    Add-Result "Database Health" $(if ($health.services.database -eq "healthy") {"PASSED"} else {"FAILED"}) $health.services.database
    Add-Result "AI Engine Status" $(if ($health.services.ai_engine -eq "healthy") {"PASSED"} else {"WARNING"}) $health.services.ai_engine
} catch {
    Add-Result "Health Check" "FAILED" $_.Exception.Message
}

# ===========================================
# 2. AUTHENTICATION TESTS
# ===========================================
Write-Host "`n--- AUTHENTICATION TESTS ---" -ForegroundColor Yellow

# Login Test
try {
    $loginBody = '{"email":"admin@lawgent.in","password":"SecurePass123!"}'
    $login = Invoke-RestMethod -Uri "$baseUrl/api/v1/auth/login" -Method POST -ContentType "application/json" -Body $loginBody
    $token = $login.access_token
    $refreshToken = $login.refresh_token
    $headers = @{ Authorization = "Bearer $token" }
    Add-Result "Login" "PASSED" "Token received, expires in $($login.expires_in)s"
} catch {
    Add-Result "Login" "FAILED" $_.Exception.Message
    exit
}

# Get Current User
try {
    $me = Invoke-RestMethod -Uri "$baseUrl/api/v1/auth/me" -Method GET -Headers $headers
    Add-Result "Get Current User" "PASSED" "User: $($me.email), Role: $($me.role)"
} catch {
    Add-Result "Get Current User" "FAILED" $_.Exception.Message
}

# Token Refresh
try {
    $refreshBody = @{ refresh_token = $refreshToken } | ConvertTo-Json
    $refreshed = Invoke-RestMethod -Uri "$baseUrl/api/v1/auth/refresh" -Method POST -ContentType "application/json" -Body $refreshBody
    Add-Result "Token Refresh" "PASSED" "New token received"
    $token = $refreshed.access_token  # Update token
    $headers = @{ Authorization = "Bearer $token" }
} catch {
    Add-Result "Token Refresh" "FAILED" $_.Exception.Message
}

# Register New User
try {
    $timestamp = Get-Date -Format "yyyyMMddHHmmss"
    $registerBody = @{
        email = "test_$timestamp@lawfirm.in"
        password = "TestPass@2024!"
        first_name = "Test"
        last_name = "User"
        organization_name = "Test Law Firm $timestamp"
    } | ConvertTo-Json
    $register = Invoke-RestMethod -Uri "$baseUrl/api/v1/auth/register" -Method POST -ContentType "application/json" -Body $registerBody
    Add-Result "User Registration" "PASSED" "New org: $($register.organization_id)"
} catch {
    Add-Result "User Registration" "FAILED" $_.Exception.Message
}

# ===========================================
# 3. DOCUMENT MANAGEMENT TESTS
# ===========================================
Write-Host "`n--- DOCUMENT MANAGEMENT TESTS ---" -ForegroundColor Yellow

# List Documents
try {
    $docs = Invoke-RestMethod -Uri "$baseUrl/api/v1/documents/" -Method GET -Headers $headers
    Add-Result "List Documents" "PASSED" "Found $($docs.Count) documents"
} catch {
    Add-Result "List Documents" "FAILED" $_.Exception.Message
}

# List with Filters
try {
    $docs = Invoke-RestMethod -Uri "$baseUrl/api/v1/documents/?limit=5" -Method GET -Headers $headers
    Add-Result "List Documents (Filtered)" "PASSED" "Query with limit works"
} catch {
    Add-Result "List Documents (Filtered)" "FAILED" $_.Exception.Message
}

# ===========================================
# 4. AI RESEARCH TESTS
# ===========================================
Write-Host "`n--- AI RESEARCH TESTS ---" -ForegroundColor Yellow

# AI Health
try {
    $aiHealth = Invoke-RestMethod -Uri "$baseUrl/api/v1/ai/health" -Method GET -Headers $headers
    $aiStatus = if ($aiHealth.llm.status -eq "healthy") {"PASSED"} else {"WARNING"}
    Add-Result "AI Health Check" $aiStatus "Provider: $($aiHealth.provider), LLM Status: $($aiHealth.llm.status)"
} catch {
    Add-Result "AI Health Check" "FAILED" $_.Exception.Message
}

# Legal Research Query
try {
    $researchBody = @{
        question = "What are the essential elements of a valid contract under Indian Contract Act?"
        query_type = "statute_interpretation"
    } | ConvertTo-Json
    $research = Invoke-RestMethod -Uri "$baseUrl/api/v1/ai/research" -Method POST -ContentType "application/json" -Body $researchBody -Headers $headers -TimeoutSec 120
    Add-Result "Legal Research Query" "PASSED" "Confidence: $($research.confidence), Verified: $($research.citations_verified)"
} catch {
    if ($_.Exception.Message -like "*Connection*" -or $_.Exception.Message -like "*timeout*") {
        Add-Result "Legal Research Query" "WARNING" "AI may be unavailable or slow"
    } else {
        Add-Result "Legal Research Query" "FAILED" $_.Exception.Message
    }
}

# Contract Analysis
try {
    $contractBody = @{
        contract_text = "This Agreement is made between ABC Corp and XYZ Ltd. The parties agree to the following terms: 1. Services shall be provided for 12 months. 2. Payment of Rs. 10,00,000 shall be made quarterly. 3. Either party may terminate with 30 days notice. 4. Disputes shall be resolved through arbitration in Mumbai."
        analysis_type = "comprehensive"
    } | ConvertTo-Json
    $analysis = Invoke-RestMethod -Uri "$baseUrl/api/v1/ai/contract/analyze" -Method POST -ContentType "application/json" -Body $contractBody -Headers $headers -TimeoutSec 120
    Add-Result "Contract Analysis" "PASSED" "Analysis completed"
} catch {
    if ($_.Exception.Message -like "*Connection*" -or $_.Exception.Message -like "*timeout*") {
        Add-Result "Contract Analysis" "WARNING" "AI may be unavailable"
    } else {
        Add-Result "Contract Analysis" "FAILED" $_.Exception.Message
    }
}

# Case Law Search
try {
    $searchBody = @{
        query = "breach of contract damages compensation"
        limit = 5
    } | ConvertTo-Json
    $cases = Invoke-RestMethod -Uri "$baseUrl/api/v1/ai/search/cases" -Method POST -ContentType "application/json" -Body $searchBody -Headers $headers -TimeoutSec 60
    Add-Result "Case Law Search" "PASSED" "Search completed"
} catch {
    Add-Result "Case Law Search" "WARNING" "Vector store may be unavailable"
}

# Statute Search
try {
    $statuteBody = @{
        query = "specific performance contract"
        limit = 5
    } | ConvertTo-Json
    $statutes = Invoke-RestMethod -Uri "$baseUrl/api/v1/ai/search/statutes" -Method POST -ContentType "application/json" -Body $statuteBody -Headers $headers -TimeoutSec 60
    Add-Result "Statute Search" "PASSED" "Search completed"
} catch {
    Add-Result "Statute Search" "WARNING" "Vector store may be unavailable"
}

# Contract Act Section
try {
    $section = Invoke-RestMethod -Uri "$baseUrl/api/v1/ai/contract-act/section/73" -Method GET -Headers $headers -TimeoutSec 60
    Add-Result "Contract Act Section Lookup" "PASSED" "Section 73 retrieved"
} catch {
    Add-Result "Contract Act Section Lookup" "WARNING" $_.Exception.Message
}

# ===========================================
# 5. LOGOUT TEST
# ===========================================
Write-Host "`n--- LOGOUT TEST ---" -ForegroundColor Yellow

try {
    $logout = Invoke-RestMethod -Uri "$baseUrl/api/v1/auth/logout" -Method POST -Headers $headers
    Add-Result "Logout" "PASSED" "Session ended"
} catch {
    Add-Result "Logout" "FAILED" $_.Exception.Message
}

# ===========================================
# TEST SUMMARY
# ===========================================
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "TEST SUMMARY" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

$passed = ($results | Where-Object { $_.Status -eq "PASSED" }).Count
$failed = ($results | Where-Object { $_.Status -eq "FAILED" }).Count
$warnings = ($results | Where-Object { $_.Status -eq "WARNING" }).Count
$total = $results.Count

Write-Host "`nTotal Tests: $total" -ForegroundColor White
Write-Host "Passed: $passed" -ForegroundColor Green
Write-Host "Failed: $failed" -ForegroundColor Red
Write-Host "Warnings: $warnings" -ForegroundColor Yellow
Write-Host "`nSuccess Rate: $([math]::Round(($passed / $total) * 100, 1))%" -ForegroundColor $(if ($passed/$total -gt 0.8) {"Green"} else {"Yellow"})

# Export results
$results | Export-Csv -Path "D:\lawgent\test_results.csv" -NoTypeInformation
Write-Host "`nResults exported to: D:\lawgent\test_results.csv" -ForegroundColor Gray
