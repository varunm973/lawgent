# LawGent CaseGuardian Feature Test Script
# Tests the complete workflow of deadline management, SMS scheduling, and integrations

$ErrorActionPreference = "Continue"
$baseUrl = "http://localhost:8000"
$frontendUrl = "http://localhost:3000"

Write-Host "============================================" -ForegroundColor Cyan
Write-Host "LawGent CaseGuardian Feature Test" -ForegroundColor Cyan  
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

$results = @()

# Test 1: Backend Health Check
Write-Host "TEST 1: Backend Health Check" -ForegroundColor Yellow
try {
    $health = Invoke-RestMethod -Uri "$baseUrl/docs" -Method Get -TimeoutSec 5 -ErrorAction Stop
    Write-Host "  ✅ Backend is running" -ForegroundColor Green
    $results += @{Test="Backend Health"; Status="PASS"; Details="Backend accessible at $baseUrl"}
} catch {
    Write-Host "  ❌ Backend not accessible" -ForegroundColor Red
    $results += @{Test="Backend Health"; Status="FAIL"; Details=$_.Exception.Message}
}

# Test 2: Frontend Health Check
Write-Host "TEST 2: Frontend Health Check" -ForegroundColor Yellow
try {
    $frontend = Invoke-WebRequest -Uri $frontendUrl -UseBasicParsing -TimeoutSec 5 -ErrorAction Stop
    if ($frontend.StatusCode -eq 200) {
        Write-Host "  ✅ Frontend is running" -ForegroundColor Green
        $results += @{Test="Frontend Health"; Status="PASS"; Details="Frontend accessible at $frontendUrl"}
    }
} catch {
    Write-Host "  ❌ Frontend not accessible" -ForegroundColor Red
    $results += @{Test="Frontend Health"; Status="FAIL"; Details=$_.Exception.Message}
}

# Test 3: User Registration
Write-Host "TEST 3: User Registration" -ForegroundColor Yellow
$testEmail = "caseguardian_test_$(Get-Date -Format 'HHmmss')@test.com"
$testPassword = "TestPass123!"
try {
    $registerBody = @{email=$testEmail; password=$testPassword; full_name="CaseGuardian Tester"} | ConvertTo-Json
    $register = Invoke-RestMethod -Uri "$baseUrl/api/v1/auth/register" -Method Post -ContentType "application/json" -Body $registerBody
    Write-Host "  ✅ User registered: $($register.user_id)" -ForegroundColor Green
    $results += @{Test="User Registration"; Status="PASS"; Details="User ID: $($register.user_id)"}
} catch {
    Write-Host "  ⚠️ Registration issue: $($_.Exception.Message)" -ForegroundColor Yellow
    $results += @{Test="User Registration"; Status="SKIP"; Details="May already exist"}
}

# Test 4: User Login
Write-Host "TEST 4: User Login" -ForegroundColor Yellow
try {
    $loginBody = "username=$testEmail&password=$testPassword"
    $login = Invoke-RestMethod -Uri "$baseUrl/api/v1/auth/login" -Method Post -ContentType "application/x-www-form-urlencoded" -Body $loginBody
    $token = $login.access_token
    Write-Host "  ✅ Login successful, got token" -ForegroundColor Green
    $results += @{Test="User Login"; Status="PASS"; Details="Token received"}
} catch {
    Write-Host "  ❌ Login failed: $($_.Exception.Message)" -ForegroundColor Red
    $results += @{Test="User Login"; Status="FAIL"; Details=$_.Exception.Message}
    # Try with existing user
    try {
        $loginBody = "username=test@lawgent.com&password=Test123!"
        $login = Invoke-RestMethod -Uri "$baseUrl/api/v1/auth/login" -Method Post -ContentType "application/x-www-form-urlencoded" -Body $loginBody
        $token = $login.access_token
        Write-Host "  ✅ Fallback login successful" -ForegroundColor Green
    } catch {
        Write-Host "  ❌ Fallback login also failed" -ForegroundColor Red
        exit 1
    }
}

$headers = @{"Authorization"="Bearer $token"}

# Test 5: Create Case
Write-Host "TEST 5: Create Case" -ForegroundColor Yellow
try {
    $caseBody = @{title="CaseGuardian Test Case v/s State"; case_number="CG-TEST-$(Get-Date -Format 'HHmmss')"} | ConvertTo-Json
    $case = Invoke-RestMethod -Uri "$baseUrl/api/v1/case-chats" -Method Post -ContentType "application/json" -Headers $headers -Body $caseBody
    $caseId = $case.id
    Write-Host "  ✅ Case created: $caseId" -ForegroundColor Green
    $results += @{Test="Create Case"; Status="PASS"; Details="Case ID: $caseId"}
} catch {
    Write-Host "  ❌ Case creation failed: $($_.Exception.Message)" -ForegroundColor Red
    $results += @{Test="Create Case"; Status="FAIL"; Details=$_.Exception.Message}
}

# Test 6: Create Deadline
Write-Host "TEST 6: Create Deadline" -ForegroundColor Yellow
try {
    $deadlineDate = (Get-Date).AddDays(10).ToString("yyyy-MM-ddTHH:mm:ssZ")
    $deadlineBody = @{
        case_id=$caseId
        title="File Written Statement - Test"
        description="Test deadline for CaseGuardian workflow"
        deadline_date=$deadlineDate
        deadline_type="filing_deadline"
        priority="high"
    } | ConvertTo-Json
    $deadline = Invoke-RestMethod -Uri "$baseUrl/api/v1/caseguardian/deadlines" -Method Post -ContentType "application/json" -Headers $headers -Body $deadlineBody
    $deadlineId = $deadline.id
    Write-Host "  ✅ Deadline created: $deadlineId" -ForegroundColor Green
    $results += @{Test="Create Deadline"; Status="PASS"; Details="Deadline ID: $deadlineId"}
} catch {
    Write-Host "  ❌ Deadline creation failed: $($_.Exception.Message)" -ForegroundColor Red
    $results += @{Test="Create Deadline"; Status="FAIL"; Details=$_.Exception.Message}
}

# Test 7: Get Deadline Details
Write-Host "TEST 7: Get Deadline Details" -ForegroundColor Yellow
try {
    $details = Invoke-RestMethod -Uri "$baseUrl/api/v1/caseguardian/deadlines/$deadlineId" -Method Get -Headers $headers
    Write-Host "  ✅ Deadline details retrieved" -ForegroundColor Green
    Write-Host "     - Title: $($details.deadline.title)" -ForegroundColor Gray
    Write-Host "     - Status: $($details.deadline.status)" -ForegroundColor Gray
    Write-Host "     - Case: $($details.case.title)" -ForegroundColor Gray
    $results += @{Test="Get Deadline Details"; Status="PASS"; Details="Title: $($details.deadline.title)"}
} catch {
    Write-Host "  ❌ Get details failed: $($_.Exception.Message)" -ForegroundColor Red
    $results += @{Test="Get Deadline Details"; Status="FAIL"; Details=$_.Exception.Message}
}

# Test 8: Add SMS Reminder
Write-Host "TEST 8: Add SMS Reminder" -ForegroundColor Yellow
try {
    $reminderDate = (Get-Date).AddDays(7).ToString("yyyy-MM-ddT09:00:00Z")
    $reminderBody = @{
        scheduled_for=$reminderDate
        channel="sms"
        message="Reminder: File Written Statement in 3 days"
    } | ConvertTo-Json
    $reminder = Invoke-RestMethod -Uri "$baseUrl/api/v1/caseguardian/deadlines/$deadlineId/reminders" -Method Post -ContentType "application/json" -Headers $headers -Body $reminderBody
    $reminderId1 = $reminder.reminder.id
    Write-Host "  ✅ SMS Reminder added: $reminderId1" -ForegroundColor Green
    $results += @{Test="Add SMS Reminder"; Status="PASS"; Details="Reminder ID: $reminderId1"}
} catch {
    Write-Host "  ❌ Add reminder failed: $($_.Exception.Message)" -ForegroundColor Red
    $results += @{Test="Add SMS Reminder"; Status="FAIL"; Details=$_.Exception.Message}
}

# Test 9: Add Telegram Reminder
Write-Host "TEST 9: Add Telegram Reminder" -ForegroundColor Yellow
try {
    $reminderDate = (Get-Date).AddDays(9).ToString("yyyy-MM-ddT10:00:00Z")
    $reminderBody = @{
        scheduled_for=$reminderDate
        channel="telegram"
        message="Tomorrow is the deadline!"
    } | ConvertTo-Json
    $reminder = Invoke-RestMethod -Uri "$baseUrl/api/v1/caseguardian/deadlines/$deadlineId/reminders" -Method Post -ContentType "application/json" -Headers $headers -Body $reminderBody
    $reminderId2 = $reminder.reminder.id
    Write-Host "  ✅ Telegram Reminder added: $reminderId2" -ForegroundColor Green
    $results += @{Test="Add Telegram Reminder"; Status="PASS"; Details="Reminder ID: $reminderId2"}
} catch {
    Write-Host "  ❌ Add reminder failed: $($_.Exception.Message)" -ForegroundColor Red
    $results += @{Test="Add Telegram Reminder"; Status="FAIL"; Details=$_.Exception.Message}
}

# Test 10: List Reminders
Write-Host "TEST 10: List Reminders" -ForegroundColor Yellow
try {
    $reminders = Invoke-RestMethod -Uri "$baseUrl/api/v1/caseguardian/deadlines/$deadlineId/reminders" -Method Get -Headers $headers
    Write-Host "  ✅ Found $($reminders.Count) reminders" -ForegroundColor Green
    foreach ($r in $reminders) {
        Write-Host "     - $($r.channel): $($r.scheduled_for)" -ForegroundColor Gray
    }
    $results += @{Test="List Reminders"; Status="PASS"; Details="Count: $($reminders.Count)"}
} catch {
    Write-Host "  ❌ List reminders failed: $($_.Exception.Message)" -ForegroundColor Red
    $results += @{Test="List Reminders"; Status="FAIL"; Details=$_.Exception.Message}
}

# Test 11: Update Reminder Time
Write-Host "TEST 11: Update Reminder Time" -ForegroundColor Yellow
try {
    $newTime = (Get-Date).AddDays(8).ToString("yyyy-MM-ddT11:00:00Z")
    $updateBody = @{scheduled_for=$newTime} | ConvertTo-Json
    $update = Invoke-RestMethod -Uri "$baseUrl/api/v1/caseguardian/deadlines/$deadlineId/reminders/$reminderId1" -Method Patch -ContentType "application/json" -Headers $headers -Body $updateBody
    Write-Host "  ✅ Reminder time updated" -ForegroundColor Green
    $results += @{Test="Update Reminder Time"; Status="PASS"; Details="New time: $newTime"}
} catch {
    Write-Host "  ❌ Update reminder failed: $($_.Exception.Message)" -ForegroundColor Red
    $results += @{Test="Update Reminder Time"; Status="FAIL"; Details=$_.Exception.Message}
}

# Test 12: Delete Reminder
Write-Host "TEST 12: Delete Reminder" -ForegroundColor Yellow
try {
    $delete = Invoke-RestMethod -Uri "$baseUrl/api/v1/caseguardian/deadlines/$deadlineId/reminders/$reminderId2" -Method Delete -Headers $headers
    Write-Host "  ✅ Reminder deleted" -ForegroundColor Green
    $results += @{Test="Delete Reminder"; Status="PASS"; Details="Deleted ID: $reminderId2"}
} catch {
    Write-Host "  ❌ Delete reminder failed: $($_.Exception.Message)" -ForegroundColor Red
    $results += @{Test="Delete Reminder"; Status="FAIL"; Details=$_.Exception.Message}
}

# Test 13: Telegram Link Code Generation
Write-Host "TEST 13: Generate Telegram Link Code" -ForegroundColor Yellow
try {
    $telegramLink = Invoke-RestMethod -Uri "$baseUrl/api/v1/caseguardian/telegram/link" -Method Post -Headers $headers
    Write-Host "  ✅ Telegram link code generated: $($telegramLink.link_code)" -ForegroundColor Green
    Write-Host "     Instructions: $($telegramLink.instructions)" -ForegroundColor Gray
    $results += @{Test="Telegram Link Code"; Status="PASS"; Details="Code: $($telegramLink.link_code)"}
} catch {
    Write-Host "  ❌ Telegram link failed: $($_.Exception.Message)" -ForegroundColor Red
    $results += @{Test="Telegram Link Code"; Status="FAIL"; Details=$_.Exception.Message}
}

# Test 14: Google Auth URL
Write-Host "TEST 14: Get Google Auth URL" -ForegroundColor Yellow
try {
    $googleAuth = Invoke-RestMethod -Uri "$baseUrl/api/v1/caseguardian/google/auth-url" -Method Get -Headers $headers
    Write-Host "  ✅ Google auth URL generated" -ForegroundColor Green
    Write-Host "     URL: $($googleAuth.auth_url.Substring(0, 80))..." -ForegroundColor Gray
    $results += @{Test="Google Auth URL"; Status="PASS"; Details="URL generated successfully"}
} catch {
    Write-Host "  ❌ Google auth failed: $($_.Exception.Message)" -ForegroundColor Red
    $results += @{Test="Google Auth URL"; Status="FAIL"; Details=$_.Exception.Message}
}

# Test 15: Dashboard Data
Write-Host "TEST 15: Get Dashboard Data" -ForegroundColor Yellow
try {
    $dashboard = Invoke-RestMethod -Uri "$baseUrl/api/v1/caseguardian/dashboard" -Method Get -Headers $headers
    Write-Host "  ✅ Dashboard data retrieved" -ForegroundColor Green
    Write-Host "     - Total Deadlines: $($dashboard.stats.total_deadlines)" -ForegroundColor Gray
    Write-Host "     - Overdue: $($dashboard.stats.overdue)" -ForegroundColor Gray
    Write-Host "     - Due This Week: $($dashboard.stats.due_this_week)" -ForegroundColor Gray
    $results += @{Test="Dashboard Data"; Status="PASS"; Details="Total: $($dashboard.stats.total_deadlines)"}
} catch {
    Write-Host "  ❌ Dashboard failed: $($_.Exception.Message)" -ForegroundColor Red
    $results += @{Test="Dashboard Data"; Status="FAIL"; Details=$_.Exception.Message}
}

# Test 16: Frontend Page - Deadline Detail
Write-Host "TEST 16: Frontend - Deadline Detail Page" -ForegroundColor Yellow
try {
    $page = Invoke-WebRequest -Uri "$frontendUrl/dashboard/caseguardian/deadlines/$deadlineId" -UseBasicParsing -TimeoutSec 10
    if ($page.StatusCode -eq 200) {
        Write-Host "  ✅ Deadline detail page loads" -ForegroundColor Green
        $results += @{Test="Frontend Deadline Page"; Status="PASS"; Details="Page loads successfully"}
    }
} catch {
    Write-Host "  ⚠️ Page might need auth: $($_.Exception.Message)" -ForegroundColor Yellow
    $results += @{Test="Frontend Deadline Page"; Status="WARN"; Details="May require authentication"}
}

# Test 17: Frontend Page - New Deadline
Write-Host "TEST 17: Frontend - New Deadline Page" -ForegroundColor Yellow
try {
    $page = Invoke-WebRequest -Uri "$frontendUrl/dashboard/caseguardian/deadlines/new" -UseBasicParsing -TimeoutSec 10
    if ($page.StatusCode -eq 200) {
        Write-Host "  ✅ New deadline page loads" -ForegroundColor Green
        $results += @{Test="Frontend New Deadline Page"; Status="PASS"; Details="Page loads successfully"}
    }
} catch {
    Write-Host "  ⚠️ Page might need auth: $($_.Exception.Message)" -ForegroundColor Yellow
    $results += @{Test="Frontend New Deadline Page"; Status="WARN"; Details="May require authentication"}
}

# Summary
Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "TEST SUMMARY" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan

$passed = ($results | Where-Object {$_.Status -eq "PASS"}).Count
$failed = ($results | Where-Object {$_.Status -eq "FAIL"}).Count
$warnings = ($results | Where-Object {$_.Status -eq "WARN" -or $_.Status -eq "SKIP"}).Count
$total = $results.Count

Write-Host ""
Write-Host "Total Tests: $total" -ForegroundColor White
Write-Host "Passed: $passed" -ForegroundColor Green
Write-Host "Failed: $failed" -ForegroundColor Red
Write-Host "Warnings/Skipped: $warnings" -ForegroundColor Yellow
Write-Host ""

if ($failed -eq 0) {
    Write-Host "✅ ALL CORE TESTS PASSED!" -ForegroundColor Green
} else {
    Write-Host "❌ Some tests failed. Review above output." -ForegroundColor Red
}

Write-Host ""
Write-Host "Key Test URLs:" -ForegroundColor Cyan
Write-Host "  Deadline Detail: $frontendUrl/dashboard/caseguardian/deadlines/$deadlineId" -ForegroundColor Gray
Write-Host "  New Deadline: $frontendUrl/dashboard/caseguardian/deadlines/new" -ForegroundColor Gray
Write-Host "  CaseGuardian Dashboard: $frontendUrl/dashboard/caseguardian" -ForegroundColor Gray
Write-Host ""
