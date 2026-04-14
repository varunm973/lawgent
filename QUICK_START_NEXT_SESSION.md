# QUICK START GUIDE - Resume Testing

## Immediate Actions Required

### 1. Restart Backend Server ⚡
The backend needs restart to apply document upload fixes.

```powershell
# In Terminal 1 - Stop current backend (Ctrl+C if running)
# Then restart:
cd d:\lawgent\backend
python dev_server.py
```

**Why**: Document upload table schema fix needs fresh server instance.

---

### 2. Run Massive AI Test Suite 🧪

```powershell
# In Terminal 2
cd d:\lawgent\backend
python tests\massive_ai_test.py
```

**This will**:
- Test 500+ AI question scenarios
- Cover all edge cases and misspellings
- Generate detailed JSON report
- Take approximately 15-20 minutes (0.1s delay between tests)

**Expected Output**:
```
MASSIVE AI TEST SUITE - 500 Scenarios
================================================================================

Logging in...
[OK] Logged in

[OK] Testing on case: Pooja Manish Sukhija vs Manish Ramchand Shukhija

Progress: 10/500 | Passed: 8 | Failed: 1 | Errors: 1
Progress: 20/500 | Passed: 16 | Failed: 2 | Errors: 2
...
Progress: 500/500 | Passed: XXX | Failed: XXX | Errors: XXX

RESULTS SUMMARY
================================================================================
Total:  500
Passed: XXX (XX.X%)
Failed: XXX (XX.X%)
Errors: XXX (XX.X%)

[OK] Results saved to massive_test_YYYYMMDD_HHMMSS.json
```

---

### 3. Test Document Upload 📄

**Frontend Test**:
1. Open: http://localhost:3003/dashboard/cases
2. Click on "Pooja Manish Sukhija vs Manish Ramchand Shukhija" case
3. Click "Upload Documents" button
4. Select a test file (PDF, TXT, DOCX)
5. Verify success message appears
6. Check document appears in list

**Backend Test** (if frontend fails):
```powershell
cd d:\lawgent\backend
python tests\test_document_upload.py
```

**Expected**:
```
Logging in...
[OK] Logged in

Fetching cases...
[OK] Using case: Pooja Manish Sukhija...

Uploading document...
[OK] Document uploaded successfully!
    Document ID: xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
    File name: test_document.txt
    File size: 123 bytes
    Status: processing

[OK] Found 1 document(s) in case
```

---

### 4. Verify SMS/Telegram Still Working ✉️

**Test SMS**:
```bash
curl -X POST http://localhost:8000/api/v1/caseguardian/send-sms \
  -H "Content-Type: application/json" \
  -d '{"phone": "+919036165603", "message": "Test after restart"}'
```

**Test Telegram**:
```bash
curl -X POST http://localhost:8000/api/v1/caseguardian/send-telegram \
  -H "Content-Type: application/json" \
  -d '{"chat_id": "1565162885", "message": "Backend restarted successfully"}'
```

---

## Quick Reference

### Test Files Locations
```
d:\lawgent\backend\tests\
├── massive_ai_test.py (500+ scenarios - RUN THIS)
├── ai_test_comprehensive.py (110 scenarios - COMPLETED)
└── test_document_upload.py (Upload verification)
```

### Configuration
```env
# Already Configured in .env:
TWILIO_ACCOUNT_SID=ACf9c6060d278d9887bfaf12273d486a24
TWILIO_MESSAGING_SERVICE_SID=MG45d4f9ee08ac6a90d870c2d32949a18a

TELEGRAM_BOT_TOKEN=6860075758:AAHqAxuj3Ww4ZezcRfFt2hqpWA6a6b62Y_U
TELEGRAM_CHAT_ID=1565162885
```

### Test Credentials
```
Email: testuser@lawgent.com
Password: Test123!
Phone: +919036165603
```

---

## What to Expect

### Massive Test Results Should Show:
- ✅ High pass rates (>80%) for:
  - case_info, next_date, next_steps, complex queries
- ⚠️ Lower pass rates (<50%) for:
  - misspellings, very short queries, edge cases
- 🔴 Errors (timeouts) should be <10% with 30s timeout

### If Pass Rate < 70%:
1. Check if Ollama is running properly
2. Verify model (llama3.1:8b) is loaded
3. Review failed queries in JSON report
4. Consider adding spell-check layer

---

## After Tests Complete

### Review Results
```powershell
# Find the latest test results
cd d:\lawgent\backend
dir massive_test_*.json

# Open in VS Code
code massive_test_YYYYMMDD_HHMMSS.json
```

### Analyze Failures
Look for patterns in failed queries:
- Are misspellings causing issues?
- Are short queries ambiguous?
- Do edge cases need special handling?

### Next Steps Based on Results

**If 80%+ Pass Rate**: 
✅ System is production-ready!
- Deploy to production
- Enable real user testing
- Monitor error rates

**If 60-80% Pass Rate**:
⚠️ Good but needs improvement
- Add spell-checking for misspellings
- Improve short query handling
- Add more context for edge cases

**If <60% Pass Rate**:
🔴 Needs immediate attention
- Check AI model configuration
- Review case context data
- Debug failed categories
- Consider different AI model

---

## Monitoring Commands

### Check Backend Health
```bash
curl http://localhost:8000/health
```

### Check AI Status
```bash
curl http://localhost:8000/api/v1/ai/health
```

### View Recent Logs
```powershell
# In backend terminal, watch for errors
Get-Content d:\lawgent\backend\logs\app.log -Tail 50
```

---

## Emergency Troubleshooting

### If Backend Won't Start:
```powershell
# Check port 8000 is free
netstat -ano | findstr :8000

# Kill process if needed
Stop-Process -Id <PID> -Force

# Restart
cd d:\lawgent\backend
python dev_server.py
```

### If Tests Fail to Start:
```powershell
# Verify Python environment
python --version  # Should be 3.11+

# Check dependencies
pip list | findstr httpx

# Reinstall if needed
pip install httpx asyncio
```

### If Document Upload Still Fails:
```sql
-- Connect to SQLite database
sqlite3 d:\lawgent\backend\app\data\lawgent.db

-- Check table schema
.schema case_documents

-- Add user_id column if missing
ALTER TABLE case_documents ADD COLUMN user_id VARCHAR(36);

-- Exit
.quit
```

---

## Success Indicators ✅

After completing all steps, you should have:

1. ✅ Backend running on http://localhost:8000
2. ✅ Massive test results file created
3. ✅ Document upload working from frontend
4. ✅ SMS notifications sending successfully
5. ✅ Telegram messages being delivered
6. ✅ AI responding with contextual answers
7. ✅ Pass rate of 70%+ on test suite

---

## Documentation Reference

- Full summary: `COMPLETION_SUMMARY.md`
- Telegram commands: `TELEGRAM_BOT_COMMANDS.md`
- API docs: http://localhost:8000/docs
- Test results: `backend/massive_test_*.json`

---

**Priority Order**:
1. Restart backend (1 minute)
2. Run massive test (20 minutes)
3. Test document upload (2 minutes)
4. Verify SMS/Telegram (1 minute)
5. Review and analyze results (10 minutes)

**Total Time**: ~35 minutes

---

Good luck! 🚀
