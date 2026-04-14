# LawGent - Comprehensive Testing & Usage Guide

## 🎯 Overview

LawGent is an enterprise-grade legal AI platform designed for Indian law firms. This guide covers all testing scenarios and usage patterns for lawyers and legal professionals.

---

## 📋 Table of Contents

1. [Quick Start](#quick-start)
2. [Authentication Testing](#authentication-testing)
3. [Document Management Testing](#document-management-testing)
4. [AI Legal Research Testing](#ai-legal-research-testing)
5. [Contract Analysis Testing](#contract-analysis-testing)
6. [Case Law Search Testing](#case-law-search-testing)
7. [Real-World Lawyer Scenarios](#real-world-lawyer-scenarios)
8. [API Reference](#api-reference)
9. [Troubleshooting](#troubleshooting)

---

## 🚀 Quick Start

### Prerequisites
- Backend running on `http://localhost:8000`
- Frontend running on `http://localhost:3000`
- Ollama with model installed (llama3.1 recommended)

### Test Credentials
```
Email: admin@lawgent.in
Password: SecurePass123!
Role: firm_admin
Organization: LawGent Demo Firm
```

---

## 🔐 Authentication Testing

### Test 1: User Registration

**Scenario**: New law firm onboarding

```bash
# PowerShell
$body = @{
    email = "partner@sharma-associates.in"
    password = "StrongPass@2024!"
    first_name = "Rajesh"
    last_name = "Sharma"
    organization_name = "Sharma & Associates"
    phone = "+91-9876543210"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/auth/register" `
    -Method POST -ContentType "application/json" -Body $body
```

**Expected Response**:
```json
{
    "message": "Registration successful. Please verify your email.",
    "user_id": "uuid-here",
    "organization_id": "uuid-here"
}
```

### Test 2: User Login

**Scenario**: Lawyer starting their workday

```bash
$body = @{
    email = "admin@lawgent.in"
    password = "SecurePass123!"
} | ConvertTo-Json

$response = Invoke-RestMethod -Uri "http://localhost:8000/api/v1/auth/login" `
    -Method POST -ContentType "application/json" -Body $body

# Save token for subsequent requests
$token = $response.access_token
```

**Expected Response**:
```json
{
    "access_token": "eyJ...",
    "refresh_token": "eyJ...",
    "token_type": "bearer",
    "expires_in": 900,
    "user": {
        "id": "uuid",
        "email": "admin@lawgent.in",
        "first_name": "Admin",
        "last_name": "User",
        "role": "firm_admin"
    },
    "mfa_required": false
}
```

### Test 3: Get Current User Profile

```bash
$headers = @{ Authorization = "Bearer $token" }
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/auth/me" `
    -Method GET -Headers $headers
```

### Test 4: Token Refresh

**Scenario**: Long working session without re-login

```bash
$body = @{ refresh_token = $response.refresh_token } | ConvertTo-Json
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/auth/refresh" `
    -Method POST -ContentType "application/json" -Body $body
```

### Test 5: Password Change

**Scenario**: Security compliance - periodic password change

```bash
$body = @{
    current_password = "SecurePass123!"
    new_password = "NewSecure@2024!"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/auth/password/change" `
    -Method POST -ContentType "application/json" -Body $body -Headers $headers
```

### Test 6: MFA Setup

**Scenario**: Senior partner enabling 2FA for security

```bash
# Step 1: Request MFA setup
$mfa_setup = Invoke-RestMethod -Uri "http://localhost:8000/api/v1/auth/mfa/setup" `
    -Method POST -Headers $headers

# Response includes QR code URI for Google Authenticator

# Step 2: Verify MFA code
$body = @{ code = "123456" } | ConvertTo-Json  # From authenticator app
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/auth/mfa/verify" `
    -Method POST -ContentType "application/json" -Body $body -Headers $headers
```

### Test 7: Logout

```bash
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/auth/logout" `
    -Method POST -Headers $headers
```

---

## 📄 Document Management Testing

### Test 1: Upload Legal Document

**Scenario**: Uploading a contract for review

```bash
# Using curl for file upload
curl -X POST "http://localhost:8000/api/v1/documents/" `
    -H "Authorization: Bearer $token" `
    -F "file=@C:\legal_docs\contract.pdf" `
    -F "name=Client Service Agreement" `
    -F "description=Service agreement with ABC Corp" `
    -F "document_type=CONTRACT"
```

**Document Types**:
- `CONTRACT` - Agreements, MOUs, NDAs
- `PLEADING` - Petitions, Written Statements
- `JUDGMENT` - Court orders, Decrees
- `BRIEF` - Legal briefs, Arguments
- `CORRESPONDENCE` - Legal notices, Letters
- `EVIDENCE` - Exhibits, Affidavits
- `OTHER` - Miscellaneous

### Test 2: List All Documents

**Scenario**: Paralegal reviewing case files

```bash
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/documents/" `
    -Method GET -Headers $headers

# With filters
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/documents/?document_type=CONTRACT&limit=20" `
    -Method GET -Headers $headers
```

### Test 3: Get Specific Document

```bash
$document_id = "uuid-here"
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/documents/$document_id" `
    -Method GET -Headers $headers
```

### Test 4: Update Document Metadata

**Scenario**: Associate updating document tags

```bash
$body = @{
    name = "Updated Contract Name"
    tags = @("corporate", "NDA", "priority")
    is_confidential = $true
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/documents/$document_id" `
    -Method PATCH -ContentType "application/json" -Body $body -Headers $headers
```

### Test 5: Document Version History

**Scenario**: Tracking contract amendments

```bash
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/documents/$document_id/versions" `
    -Method GET -Headers $headers
```

### Test 6: Add Document Annotation

**Scenario**: Senior partner reviewing draft

```bash
$body = @{
    annotation_type = "comment"
    content = "Please verify this clause against Section 23 of Contract Act"
    page_number = 3
    selected_text = "The consideration shall be deemed adequate..."
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/documents/$document_id/annotations" `
    -Method POST -ContentType "application/json" -Body $body -Headers $headers
```

### Test 7: Delete Document (Soft Delete)

**Scenario**: Removing outdated draft

```bash
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/documents/$document_id" `
    -Method DELETE -Headers $headers
```

---

## 🤖 AI Legal Research Testing

### Test 1: General Legal Query

**Scenario**: Junior associate researching contract basics

```bash
$body = @{
    question = "What are the essential elements of a valid contract under Indian Contract Act, 1872?"
    query_type = "statute_interpretation"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/research" `
    -Method POST -ContentType "application/json" -Body $body -Headers $headers
```

**Expected Response Structure**:
```json
{
    "answer": "Under Section 10 of the Indian Contract Act, 1872...",
    "citations_verified": true,
    "confidence": 0.92,
    "query_type": "statute_interpretation",
    "warnings": [],
    "sources": [...],
    "metadata": {...}
}
```

### Test 2: Case Law Research

**Scenario**: Finding precedents for contract breach

```bash
$body = @{
    question = "What is the quantum of damages for breach of contract? Cite relevant Supreme Court judgments."
    query_type = "case_law"
    context = "Client suffered loss of Rs. 50 lakhs due to vendor non-delivery"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/research" `
    -Method POST -ContentType "application/json" -Body $body -Headers $headers
```

### Test 3: Streaming Research Response

**Scenario**: Real-time research with large result

```bash
# Returns Server-Sent Events
$body = @{
    question = "Explain the doctrine of frustration of contract with Indian case examples"
    stream = $true
} | ConvertTo-Json

# Use curl for SSE
curl -X POST "http://localhost:8000/api/v1/ai/research/stream" `
    -H "Authorization: Bearer $token" `
    -H "Content-Type: application/json" `
    -d $body --no-buffer
```

### Test 4: AI Health Check

```bash
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/health" `
    -Method GET -Headers $headers
```

**Expected Response**:
```json
{
    "llm": {
        "status": "healthy",
        "provider": "ollama",
        "model": "llama3.1"
    },
    "provider": "ollama",
    "embedding_model": "BAAI/bge-large-en-v1.5"
}
```

---

## 📜 Contract Analysis Testing

### Test 1: Comprehensive Contract Analysis

**Scenario**: Partner reviewing client's vendor agreement

```bash
$contract_text = @"
SERVICE AGREEMENT

This Service Agreement ("Agreement") is entered into as of January 1, 2024 ("Effective Date") 
by and between ABC Technologies Pvt. Ltd., a company incorporated under the Companies Act, 2013 
("Service Provider") and XYZ Corporation Ltd. ("Client").

1. SERVICES: The Service Provider agrees to provide IT consulting services...
2. TERM: This Agreement shall commence on the Effective Date and continue for 2 years...
3. PAYMENT: Client shall pay Rs. 50,00,000 per annum...
4. CONFIDENTIALITY: Both parties agree to maintain strict confidentiality...
5. TERMINATION: Either party may terminate with 90 days written notice...
6. INDEMNIFICATION: Service Provider shall indemnify Client against all claims...
7. LIMITATION OF LIABILITY: In no event shall either party be liable for indirect damages...
8. GOVERNING LAW: This Agreement shall be governed by the laws of India...
9. DISPUTE RESOLUTION: All disputes shall be resolved through arbitration in Mumbai...
"@

$body = @{
    contract_text = $contract_text
    analysis_type = "comprehensive"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/contract/analyze" `
    -Method POST -ContentType "application/json" -Body $body -Headers $headers
```

### Test 2: Risk Assessment Only

**Scenario**: Quick risk check before signing

```bash
$body = @{
    contract_text = $contract_text
    analysis_type = "risks"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/contract/analyze" `
    -Method POST -ContentType "application/json" -Body $body -Headers $headers
```

### Test 3: Compliance Check

**Scenario**: Ensuring regulatory compliance

```bash
$body = @{
    contract_text = $contract_text
    analysis_type = "compliance"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/contract/analyze" `
    -Method POST -ContentType "application/json" -Body $body -Headers $headers
```

---

## ⚖️ Case Law Search Testing

### Test 1: Semantic Case Search

**Scenario**: Finding similar cases for arguments

```bash
$body = @{
    query = "employer liability for workplace harassment sexual harassment POSH Act"
    court = "supreme_court"
    limit = 10
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/search/cases" `
    -Method POST -ContentType "application/json" -Body $body -Headers $headers
```

### Test 2: Statute Section Search

**Scenario**: Finding relevant sections for petition

```bash
$body = @{
    query = "specific performance of contract conditions"
    act_title = "Specific Relief Act"
    limit = 15
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/search/statutes" `
    -Method POST -ContentType "application/json" -Body $body -Headers $headers
```

### Test 3: Contract Act Section Lookup

**Scenario**: Quick reference during drafting

```bash
# Get specific section
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/contract-act/section/73" `
    -Method GET -Headers $headers

# Query about Contract Act
$body = @{
    question = "When can liquidated damages be reduced by court under Section 74?"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/contract-act/query" `
    -Method POST -ContentType "application/json" -Body $body -Headers $headers
```

---

## 👨‍⚖️ Real-World Lawyer Scenarios

### Scenario 1: Morning Case Review (Litigation Associate)

```powershell
# 1. Login
$login = Invoke-RestMethod -Uri "http://localhost:8000/api/v1/auth/login" `
    -Method POST -ContentType "application/json" `
    -Body '{"email":"admin@lawgent.in","password":"SecurePass123!"}'
$token = $login.access_token
$headers = @{ Authorization = "Bearer $token" }

# 2. Check today's documents
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/documents/?limit=10" `
    -Method GET -Headers $headers

# 3. Research for upcoming hearing
$research = @{
    question = "What are the grounds for setting aside an ex-parte decree under Order 9 Rule 13 CPC?"
    query_type = "case_law"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/research" `
    -Method POST -ContentType "application/json" -Body $research -Headers $headers
```

### Scenario 2: Contract Drafting Session (Corporate Associate)

```powershell
# 1. Research contract requirements
$query = @{
    question = "What are the mandatory clauses for a software licensing agreement under IT Act 2000?"
} | ConvertTo-Json

$research = Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/research" `
    -Method POST -ContentType "application/json" -Body $query -Headers $headers

# 2. Check similar contracts in repository
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/documents/?document_type=CONTRACT&search=software" `
    -Method GET -Headers $headers

# 3. After drafting, analyze for risks
$analysis = @{
    contract_text = "Your drafted contract text here..."
    analysis_type = "comprehensive"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/contract/analyze" `
    -Method POST -ContentType "application/json" -Body $analysis -Headers $headers
```

### Scenario 3: Client Meeting Preparation (Senior Partner)

```powershell
# 1. Quick legal position research
$query = @{
    question = "What is the current legal position on specific performance of property sale agreement when seller backs out?"
    query_type = "general_research"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/research" `
    -Method POST -ContentType "application/json" -Body $query -Headers $headers

# 2. Find relevant Supreme Court judgments
$cases = @{
    query = "specific performance property sale agreement refusal seller"
    court = "supreme_court"
    limit = 5
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/search/cases" `
    -Method POST -ContentType "application/json" -Body $cases -Headers $headers
```

### Scenario 4: Due Diligence Review (M&A Team)

```powershell
# 1. Upload all contracts for analysis
# (Loop through contracts folder)

# 2. Batch contract risk analysis
$contracts = @("contract1.pdf", "contract2.pdf", "contract3.pdf")

foreach ($contract in $contracts) {
    # Upload
    curl -X POST "http://localhost:8000/api/v1/documents/" `
        -H "Authorization: Bearer $token" `
        -F "file=@$contract" `
        -F "name=$contract" `
        -F "document_type=CONTRACT"
    
    # Analyze after OCR processing
    # (Implementation would involve waiting for document processing)
}

# 3. Generate risk report
$query = @{
    question = "What are the key risk factors in IT service contracts that could affect company valuation in M&A?"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/research" `
    -Method POST -ContentType "application/json" -Body $query -Headers $headers
```

### Scenario 5: Legal Notice Drafting (Dispute Resolution)

```powershell
# 1. Research requirements
$query = @{
    question = "What are the mandatory elements of a legal notice under Section 80 CPC before filing civil suit against government?"
    query_type = "statute_interpretation"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/research" `
    -Method POST -ContentType "application/json" -Body $query -Headers $headers

# 2. Find precedents
$cases = @{
    query = "legal notice Section 80 CPC mandatory requirements service"
    court = "supreme_court"
    limit = 5
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ai/search/cases" `
    -Method POST -ContentType "application/json" -Body $cases -Headers $headers
```

---

## 📚 API Reference

### Base URL
- **Backend API**: `http://localhost:8000`
- **Frontend**: `http://localhost:3000`
- **API Docs**: `http://localhost:8000/docs` (Swagger UI)
- **ReDoc**: `http://localhost:8000/redoc`

### Authentication Headers
```
Authorization: Bearer <access_token>
Content-Type: application/json
```

### Rate Limits
| Endpoint Category | Limit |
|-------------------|-------|
| Standard API | 100 requests/minute |
| AI Research | 20 requests/minute |
| File Upload | 10 requests/minute |

### Response Codes
| Code | Meaning |
|------|---------|
| 200 | Success |
| 201 | Created |
| 400 | Bad Request |
| 401 | Unauthorized |
| 403 | Forbidden |
| 404 | Not Found |
| 422 | Validation Error |
| 429 | Rate Limited |
| 500 | Server Error |

---

## 🔧 Troubleshooting

### Issue: AI Service Unavailable

**Symptoms**: 
```json
{"llm": {"status": "unhealthy", "error": "Connection refused"}}
```

**Solution**:
1. Check Ollama is running: `ollama list`
2. Start Ollama: `ollama serve`
3. Pull model: `ollama pull llama3.1`
4. Restart backend: `docker compose restart backend`

### Issue: Authentication Errors

**Symptoms**: `401 Unauthorized`

**Solution**:
1. Check token hasn't expired (15 min default)
2. Use refresh token to get new access token
3. Re-login if refresh token expired

### Issue: Database Connection Error

**Symptoms**: `500 Internal Server Error` on any request

**Solution**:
1. Check PostgreSQL is running: `docker compose ps`
2. Restart: `docker compose restart postgres`
3. Check logs: `docker compose logs postgres`

### Issue: Document Upload Fails

**Symptoms**: `422 Validation Error`

**Solution**:
1. Check file size (max 50MB default)
2. Verify file type is supported
3. Ensure all required fields are provided

---

## 📊 Test Results Template

Use this template to record test results:

```markdown
## Test Session: [Date]

### Authentication Tests
- [ ] Registration: ✅/❌
- [ ] Login: ✅/❌
- [ ] Token Refresh: ✅/❌
- [ ] MFA Setup: ✅/❌
- [ ] Logout: ✅/❌

### Document Management Tests
- [ ] Upload: ✅/❌
- [ ] List: ✅/❌
- [ ] Get: ✅/❌
- [ ] Update: ✅/❌
- [ ] Versions: ✅/❌
- [ ] Annotations: ✅/❌
- [ ] Delete: ✅/❌

### AI Research Tests
- [ ] General Query: ✅/❌
- [ ] Case Law: ✅/❌
- [ ] Contract Analysis: ✅/❌
- [ ] Statute Search: ✅/❌
- [ ] Streaming: ✅/❌

### Notes:
[Any observations or issues]
```

---

## 🎓 Next Steps

1. **For Production Deployment**:
   - Use `llama3.1:70b` or larger for better legal reasoning
   - Enable MFA for all users
   - Configure SSL/TLS
   - Set up proper backup procedures

2. **For Legal Corpus Enhancement**:
   - Index Supreme Court judgments
   - Add High Court databases
   - Include bare acts with amendments
   - Integrate SCC Online or Manupatra feeds

3. **For Team Training**:
   - Conduct workshops on AI-assisted research
   - Create firm-specific prompt templates
   - Develop standard operating procedures

---

*Last Updated: January 2, 2026*
*Version: 1.0.0*
