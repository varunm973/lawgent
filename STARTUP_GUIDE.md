# LawGent - Complete Startup & User Experience Guide

## 📋 Table of Contents
1. [User Experience Flow](#user-experience-flow)
2. [System Requirements](#system-requirements)
3. [Starting All Services](#starting-all-services)
4. [Testing the System](#testing-the-system)
5. [Troubleshooting](#troubleshooting)

---

## 🎯 User Experience Flow

### 1. **Landing & Authentication**
```
User visits → Register/Login → Dashboard
```

**What the lawyer sees:**
- Clean, professional legal-themed interface
- Registration form asking for:
  - Email
  - Password
  - Full Name
  - Law Firm Name (optional)
- After login: Redirected to Dashboard

---

### 2. **Dashboard Overview**
```
Dashboard → Cases List → Create New Case → Case Chat Interface
```

**Dashboard Features:**
- **Header**: Logo, user profile, notifications
- **Sidebar Navigation**:
  - 📁 Cases (Main feature)
  - 💬 AI Assistant
  - 📄 Documents
  - ⚙️ Settings
  
- **Main Area**: 
  - Recent Cases grid/list
  - Quick stats (Active cases, Documents, AI queries)
  - "New Case" button (prominent)

---

### 3. **Creating a Case** (Core UX)
```
Click "New Case" → Modal/Form Opens → Fill Details → Case Created → Chat Opens
```

**Form Fields:**
- ✅ Case Title (e.g., "Sharma vs. State - Murder Appeal")
- ✅ Case Number (e.g., "CRIM-2024-001")
- ✅ Case Type (Dropdown: Criminal, Civil, Corporate, etc.)
- ✅ Court Type (Dropdown: Supreme Court, High Court, District, etc.)
- ✅ Court Name (Text: "Delhi High Court")
- ✅ Client Name
- ✅ Opposite Party
- ✅ Filing Date (Optional)
- ✅ Next Hearing Date (Optional)
- ✅ Tags (Optional: #urgent, #high-value, etc.)

**Experience:**
- Form validation with helpful error messages
- Autocomplete for court names
- Save as draft option
- Submit → Immediately opens chat interface

---

### 4. **Case Chat Interface** (The Magic)
```
Case View → Upload Documents → Ask Questions → Get AI Analysis → Generate Strategy
```

**Layout:**
```
┌────────────────────────────────────────────────────┐
│  Case Header                                       │
│  Sharma vs. State of Maharashtra - CRIM-2024-001  │
│  [Documents: 3] [Messages: 12] [Status: Active]   │
├──────────────────┬─────────────────────────────────┤
│                  │                                 │
│  Documents       │   Chat Area                     │
│  Panel           │                                 │
│                  │   [User Question]               │
│  📄 FIR.pdf      │                                 │
│  📄 Witness.pdf  │   [AI Response with            │
│  📄 Evidence.pdf │    - Legal Issues              │
│                  │    - Applicable Laws           │
│  [Upload More]   │    - Precedents                │
│                  │    - Strategy]                 │
│                  │                                 │
│                  │   [User Follow-up]             │
│                  │                                 │
│                  │   [Type your question...]      │
│                  │   [Send] [Generate Strategy]   │
└──────────────────┴─────────────────────────────────┘
```

**User Actions:**
1. **Upload Documents**:
   - Drag & drop PDFs
   - Auto OCR extraction
   - AI summarizes each document
   - Shows relevance score

2. **Ask Questions**:
   - Natural language: "What are the weaknesses in prosecution's case?"
   - AI analyzes in context of all uploaded documents
   - Response in ~5-10 seconds (with real AI)

3. **AI Response Format**:
   ```
   ## Legal Analysis
   
   ### Key Issues
   - Issue 1
   - Issue 2
   
   ### Applicable Indian Laws
   - Section 302 IPC: Murder
   - Section 27, Evidence Act
   
   ### Relevant Precedents
   - Sharad Sarda v. State (1984) 4 SCC 116
   - Hanumant v. State AIR 1952 SC 343
   
   ### Strategic Recommendations
   1. Challenge evidence chain
   2. File bail application
   3. Request forensic review
   ```

4. **Generate Winning Strategy**:
   - Button: "Generate Complete Strategy"
   - AI produces:
     - Case strength score (0-100%)
     - Timeline-based action plan
     - Risk assessment
     - Settlement recommendations
     - Budget estimate

---

### 5. **User Journey Example**

**Scenario: Lawyer handling a murder case**

**Step 1**: Login → Dashboard  
**Step 2**: Click "New Case"  
**Step 3**: Fill form:
- Title: "Sharma vs. State of Maharashtra"
- Type: Criminal
- Court: Bombay High Court
- Client: Rajesh Sharma

**Step 4**: Case opens → Upload documents:
- FIR copy
- Witness statements
- Forensic reports

**Step 5**: AI auto-analyzes documents while uploading

**Step 6**: Lawyer asks:
> "Based on the FIR and witness statement, what are the weaknesses in the prosecution's circumstantial evidence?"

**Step 7**: AI responds in 10 seconds with:
- Legal analysis of circumstantial evidence rules
- Cites: Sharad Sarda case (5 golden principles)
- Points out: Time gap, lack of blood evidence
- Suggests: Challenge evidence chain

**Step 8**: Lawyer clicks "Generate Strategy"

**Step 9**: Receives complete action plan:
- Week 1: File bail application
- Week 2: Request forensic reports
- Month 1: Discovery process
- Strength Score: 65% (Moderate)

**Step 10**: Lawyer continues asking questions:
- "Draft a bail application highlighting these points"
- "What's the punishment under Section 302?"
- "Find similar cases where bail was granted"

---

## 🖥️ System Requirements

### Minimum Requirements
- **OS**: Windows 10/11, Linux, macOS
- **RAM**: 8GB (16GB recommended for AI)
- **Storage**: 20GB free space
- **GPU**: Optional (for faster AI, 8GB+ VRAM)

### Software Requirements
- **Python**: 3.10+
- **Node.js**: 18+
- **PostgreSQL**: 14+ (or SQLite for testing)
- **Ollama**: Latest version (for AI)

---

## 🚀 Starting All Services

### Option 1: Quick Start (All in One)

Create a startup script:

```powershell
# Save as start-lawgent.ps1

Write-Host "Starting LawGent..." -ForegroundColor Cyan

# Start PostgreSQL (if using Docker)
Write-Host "[1/5] Starting Database..." -ForegroundColor Yellow
docker start lawgent-postgres

# Start Ollama (if not running)
Write-Host "[2/5] Starting AI Engine..." -ForegroundColor Yellow
Start-Process ollama -ArgumentList "serve" -WindowStyle Hidden

# Wait for services
Start-Sleep -Seconds 3

# Start Backend
Write-Host "[3/5] Starting Backend API..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd D:\lawgent\backend; python -m uvicorn app.main:app --reload --port 8000"

# Start Frontend
Write-Host "[4/5] Starting Frontend..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd D:\lawgent\frontend; npm run dev"

Write-Host ""
Write-Host "✅ LawGent Started!" -ForegroundColor Green
Write-Host ""
Write-Host "Access Points:" -ForegroundColor Cyan
Write-Host "  Frontend:  http://localhost:3000" -ForegroundColor White
Write-Host "  Backend:   http://localhost:8000" -ForegroundColor White
Write-Host "  API Docs:  http://localhost:8000/docs" -ForegroundColor White
Write-Host ""
Write-Host "Press Ctrl+C in each window to stop" -ForegroundColor Yellow
```

Run: `powershell .\start-lawgent.ps1`

---

### Option 2: Manual Start (Step by Step)

#### Step 1: Start Database

**Option A: PostgreSQL (Production)**
```powershell
# Using Docker
docker run -d --name lawgent-postgres \
  -e POSTGRES_DB=lawgent \
  -e POSTGRES_USER=lawgent \
  -e POSTGRES_PASSWORD=lawgent_secret \
  -p 5432:5432 \
  postgres:14

# Or start existing container
docker start lawgent-postgres
```

**Option B: SQLite (Testing)**
```powershell
# No setup needed - will auto-create database file
```

#### Step 2: Start AI Engine (Ollama)

```powershell
# Terminal 1: Start Ollama server
ollama serve

# Terminal 2: Pull model (first time only)
ollama pull llama3.1:8b

# Verify it's running
curl http://localhost:11434/api/tags
```

**Alternative: Use smaller model if GPU limited**
```powershell
ollama pull gemma2:2b   # Only 2GB model
```

#### Step 3: Start Backend API

```powershell
# Terminal 3: Navigate to backend
cd D:\lawgent\backend

# Activate virtual environment (if using)
# .venv\Scripts\activate

# Install dependencies (first time only)
pip install -r requirements.txt

# Run migrations (first time only)
python scripts/init_db.py

# Start server
python -m uvicorn app.main:app --reload --port 8000

# Alternative: Use simplified dev server for testing
python dev_server.py
```

**You should see:**
```
INFO:     Uvicorn running on http://0.0.0.0:8000
INFO:     Application startup complete.
✅ Database connection established
✅ AI Engine: Ollama Connected
```

#### Step 4: Start Frontend

```powershell
# Terminal 4: Navigate to frontend
cd D:\lawgent\frontend

# Install dependencies (first time only)
npm install

# Start development server
npm run dev
```

**You should see:**
```
- ready started server on 0.0.0.0:3000
- Local:   http://localhost:3000
```

#### Step 5: Start Vector Store (Optional - for advanced features)

```powershell
# Terminal 5: Start Weaviate
docker run -d --name weaviate \
  -p 8080:8080 \
  -e AUTHENTICATION_ANONYMOUS_ACCESS_ENABLED=true \
  semitechnologies/weaviate:latest
```

---

## 🧪 Testing the System

### Test 1: Quick Health Check

```powershell
# Check all services
curl http://localhost:8000/health        # Backend
curl http://localhost:3000              # Frontend
curl http://localhost:11434/api/tags    # Ollama
```

### Test 2: Run Automated Tests

```powershell
cd D:\lawgent\backend

# Test database workflow with 5 cases
python tests\standalone_test.py

# Test API endpoints
python tests\test_5_legal_cases.py

# Expected output:
# ✅ ALL 5 LEGAL CASES COMPLETED SUCCESSFULLY
```

### Test 3: Manual Frontend Testing

1. **Open browser**: http://localhost:3000

2. **Register account**:
   - Click "Register"
   - Email: test@lawfirm.in
   - Password: SecurePass123!
   - Full Name: Test Lawyer
   - Firm: Test Legal Associates

3. **Create test case**:
   - Click "New Case"
   - Title: "Test Case - Section 420 IPC"
   - Case Number: TEST-001
   - Type: Criminal
   - Court: Delhi District Court
   - Client: Test Client
   - Click "Create"

4. **Test AI interaction**:
   - Type question: "What is Section 420 IPC?"
   - Click Send
   - Should receive AI response in ~10 seconds
   - Response should cite: "Section 420 IPC - Cheating and dishonestly inducing delivery of property"

5. **Generate strategy**:
   - Click "Generate Strategy" button
   - Should receive complete action plan
   - Check strength score (should show percentage)

### Test 4: API Testing with Postman/curl

```powershell
# Register user
curl -X POST http://localhost:8000/api/v1/auth/register `
  -H "Content-Type: application/json" `
  -d '{"email":"api@test.com","password":"Test123!","full_name":"API Tester"}'

# Login
$response = curl -X POST http://localhost:8000/api/v1/auth/login `
  -H "Content-Type: application/x-www-form-urlencoded" `
  -d "username=api@test.com&password=Test123!"

# Extract token (PowerShell)
$token = ($response | ConvertFrom-Json).access_token

# Create case
curl -X POST http://localhost:8000/api/v1/case-chats/ `
  -H "Authorization: Bearer $token" `
  -H "Content-Type: application/json" `
  -d '{
    "title": "API Test Case",
    "case_type": "civil",
    "court_name": "Delhi High Court"
  }'
```

---

## 📊 Verify Everything is Working

### Checklist

- [ ] **Database**: Can create users and cases
- [ ] **Backend**: API returns 200 on /health
- [ ] **Frontend**: Can access http://localhost:3000
- [ ] **AI Engine**: Ollama returns model list
- [ ] **Auth**: Can register and login
- [ ] **Case Creation**: Can create new case
- [ ] **AI Chat**: Can ask questions and get responses
- [ ] **Strategy**: Can generate case strategy

### Expected Performance

| Operation | Expected Time |
|-----------|---------------|
| User Registration | < 1s |
| Case Creation | < 1s |
| Document Upload | 2-5s per file |
| AI Response (Mock) | < 1s |
| AI Response (Ollama) | 5-15s |
| Strategy Generation | 3-10s |

---

## 🔧 Troubleshooting

### Issue 1: Backend won't start

**Error**: `ModuleNotFoundError: No module named 'fastapi'`

**Solution**:
```powershell
cd D:\lawgent\backend
pip install -r requirements.txt
```

### Issue 2: Database connection failed

**Error**: `could not connect to server: Connection refused`

**Solution**:
```powershell
# Check PostgreSQL is running
docker ps | findstr postgres

# If not running
docker start lawgent-postgres

# Or use SQLite for testing - update .env:
DATABASE_URL=sqlite+aiosqlite:///./lawgent.db
```

### Issue 3: Ollama not responding

**Error**: `Connection refused on localhost:11434`

**Solution**:
```powershell
# Start Ollama
ollama serve

# In new terminal, check
ollama list

# If model not found
ollama pull llama3.1:8b
```

### Issue 4: Frontend build errors

**Error**: `Module not found: Can't resolve '@/components/...'`

**Solution**:
```powershell
cd D:\lawgent\frontend
rm -rf node_modules
rm package-lock.json
npm install
npm run dev
```

### Issue 5: AI returns mock responses instead of real analysis

**Cause**: Ollama not running or model not loaded

**Solution**:
```powershell
# Check Ollama
curl http://localhost:11434/api/tags

# If empty, pull model
ollama pull llama3.1:8b

# Test direct call
ollama run llama3.1:8b "Hello"
```

### Issue 6: CORS errors in browser

**Error**: `Access to XMLHttpRequest blocked by CORS policy`

**Solution**:
- Check backend `.env` has: `CORS_ORIGINS=["http://localhost:3000"]`
- Restart backend server
- Clear browser cache

---

## 🎯 Quick Start Commands (Copy-Paste Ready)

```powershell
# 1. Start Database (SQLite - easiest)
# No command needed - auto-creates

# 2. Start AI Engine
ollama serve

# 3. Start Backend (new terminal)
cd D:\lawgent\backend
python dev_server.py

# 4. Start Frontend (new terminal)  
cd D:\lawgent\frontend
npm run dev

# 5. Open browser
start http://localhost:3000
```

---

## 📱 Access URLs

| Service | URL | Purpose |
|---------|-----|---------|
| Frontend (User Interface) | http://localhost:3000 | Main application |
| Backend API | http://localhost:8000 | REST API |
| API Documentation | http://localhost:8000/docs | Interactive API docs |
| API ReDoc | http://localhost:8000/redoc | Alternative docs |
| Ollama | http://localhost:11434 | AI engine |
| Database | localhost:5432 | PostgreSQL |

---

## 📝 Summary

**To start everything in 30 seconds:**

```powershell
# Terminal 1: AI
ollama serve

# Terminal 2: Backend
cd D:\lawgent\backend; python dev_server.py

# Terminal 3: Frontend
cd D:\lawgent\frontend; npm run dev

# Browser
start http://localhost:3000
```

**Then test:**
1. Register account
2. Create case
3. Ask question: "What is Section 302 IPC?"
4. Generate strategy
5. ✅ System working!

---

## 🎓 User Experience Highlights

**What makes LawGent special:**

1. **Case-Centric**: Each chat = one legal case (not just random Q&A)
2. **Context-Aware**: AI knows all case documents and details
3. **Indian Law Focused**: Cites IPC, CrPC, Evidence Act, real judgments
4. **Professional UI**: Built for lawyers, not tech people
5. **Complete Workflow**: From case filing to strategy to execution
6. **Self-Hosted**: Your data never leaves your server
7. **Scalable**: SQLite for single user → PostgreSQL for law firm

**The "Aha!" moment:**
When a lawyer uploads an FIR, asks "What are my options?", and gets back a detailed analysis citing *Sharad Sarda* case and Section 302 IPC with actual strategy - all in 10 seconds.
