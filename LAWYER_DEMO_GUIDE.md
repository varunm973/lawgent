# LawGent - Quick Lawyer Demo Guide

## ⚠️ IMPORTANT: This is a DEMO/TESTING Version
This is NOT production-ready. Use only for evaluation purposes.

---

## What You Can Test

### 1. Legal Research (via API)
Ask any Indian law question using Postman or curl.

### 2. Contract Analysis
Upload contract text and get AI analysis.

### 3. Indian Contract Act Lookup
Quick reference to specific sections.

---

## Setup Instructions (5 minutes)

### Prerequisites
1. Backend is running at `http://localhost:8000`
2. You have Postman installed (or use PowerShell)

### Step 1: Get API Access

**Download Postman:** https://www.postman.com/downloads/

### Step 2: Login to Get Token

**Request:**
```
POST http://localhost:8000/api/v1/auth/login
Content-Type: application/json

{
  "email": "admin@lawgent.in",
  "password": "SecurePass123!"
}
```

**Response:**
```json
{
  "access_token": "eyJ...(save this)",
  "token_type": "bearer"
}
```

### Step 3: Use the Token

In all subsequent requests, add header:
```
Authorization: Bearer eyJ...your-token-here...
```

---

## Demo Scenarios

### Scenario 1: Legal Research Query

**Ask a Legal Question:**
```
POST http://localhost:8000/api/v1/ai/research
Authorization: Bearer YOUR_TOKEN
Content-Type: application/json

{
  "question": "What is the limitation period for filing a suit for specific performance of contract under Specific Relief Act?",
  "query_type": "statute_interpretation"
}
```

**Expected Response:**
```json
{
  "answer": "Detailed legal answer with sections and citations...",
  "confidence": 0.95,
  "citations_verified": true
}
```

### Scenario 2: Contract Analysis

**Analyze a Contract:**
```
POST http://localhost:8000/api/v1/ai/contract/analyze
Authorization: Bearer YOUR_TOKEN
Content-Type: application/json

{
  "contract_text": "Your full contract text here...",
  "analysis_type": "comprehensive"
}
```

**Types Available:**
- `comprehensive` - Full analysis with risks and recommendations
- `risks` - Focus on risk assessment
- `compliance` - Legal compliance check

### Scenario 3: Quick Section Lookup

**Get Contract Act Section:**
```
GET http://localhost:8000/api/v1/ai/contract-act/section/73
Authorization: Bearer YOUR_TOKEN
```

**Common Sections:**
- Section 10 - What agreements are contracts
- Section 73 - Compensation for breach
- Section 74 - Liquidated damages

---

## PowerShell Quick Test

For lawyers comfortable with PowerShell:

```powershell
# Login
$login = Invoke-RestMethod -Uri "http://localhost:8000/api/v1/auth/login" `
    -Method POST -ContentType "application/json" `
    -Body '{"email":"admin@lawgent.in","password":"SecurePass123!"}'

# Save token
$token = $login.access_token
$headers = @{ Authorization = "Bearer $token" }

# Ask a question
$body = @{
    question = "What are the essential elements of a valid contract?"
    query_type = "statute_interpretation"
} | ConvertTo-Json

$result = Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/research" `
    -Method POST -ContentType "application/json" `
    -Body $body -Headers $headers

# See the answer
$result.answer
```

---

## API Documentation

**Full API Docs:** http://localhost:8000/docs

**Try Interactive API:**
1. Open http://localhost:8000/docs
2. Click "Authorize" button
3. Enter token: `Bearer YOUR_TOKEN`
4. Test any endpoint directly

---

## Sample Questions to Try

### General Research
- "What is the doctrine of frustration of contract?"
- "Explain the difference between void and voidable contracts"
- "What remedies are available for breach of contract?"

### Specific Queries
- "Can a contract be enforced if consideration is inadequate?"
- "What is quantum meruit and when does it apply?"
- "Explain Section 23 of Indian Contract Act"

### Case Law (if available)
- "Find Supreme Court judgments on specific performance"
- "Recent case law on liquidated damages"

---

## Limitations in This Demo

### Current Limitations
1. **AI Model:** Using Gemma 2B (small model)
   - Responses may lack depth
   - Citations limited
   - Slower reasoning

2. **No Case Law Database:**
   - Can't search actual judgments
   - No vector search yet

3. **No Document Upload:**
   - Can only paste text
   - No PDF analysis

4. **Local Access Only:**
   - Must be on same computer
   - Can't access remotely

### What's Missing
- ❌ Full case law search (requires Weaviate)
- ❌ Document OCR (requires processing pipeline)
- ❌ Multi-user collaboration
- ❌ Case management features
- ❌ Time tracking & billing

---

## Feedback Collection

### What to Evaluate

1. **Answer Quality**
   - Are responses accurate?
   - Citations correct?
   - Depth sufficient?

2. **Response Time**
   - Fast enough for workflow?
   - (Note: Will be faster with GPU)

3. **Usefulness**
   - Would you use this daily?
   - What features missing?
   - What would you change?

### Share Feedback
Create a feedback document with:
- ✅ What worked well
- ❌ What didn't work
- 💡 Suggestions for improvement
- 🎯 Must-have features

---

## Next Steps After Demo

If lawyer is interested:

### For Production Use, Need:
1. ✅ Larger AI model (Llama 3.1 70B)
2. ✅ Full case law database integration
3. ✅ Document management system
4. ✅ User-friendly web interface
5. ✅ Cloud deployment
6. ✅ SSL/HTTPS security
7. ✅ Multi-user support
8. ✅ Backup & recovery

### Timeline Estimate:
- **Basic Production:** 2-3 weeks
- **Full Featured:** 1-2 months
- **Enterprise Ready:** 3-4 months

---

## Support During Demo

### If Issues Occur:

**Backend Not Running:**
```powershell
cd D:\lawgent
docker compose up -d
```

**Check Status:**
```powershell
curl http://localhost:8000/health
```

**View Logs:**
```powershell
docker compose logs backend --tail 50
```

**Restart Everything:**
```powershell
docker compose restart
```

---

## Security Notice

⚠️ **DO NOT use with real client data yet:**
- No encryption at rest
- Debug mode enabled
- Local development environment
- No audit logging for production

---

*This is a development/testing build. Contact developer before production deployment.*
