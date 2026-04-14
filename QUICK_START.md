# LawGent - Quick Reference Card
# ==============================

## 🚀 Start Everything (3 Commands)

### Terminal 1: AI Engine
```powershell
ollama serve
```

### Terminal 2: Backend API
```powershell
cd D:\lawgent\backend
python dev_server.py
```

### Terminal 3: Frontend
```powershell
cd D:\lawgent\frontend
npm run dev
```

Then open: **http://localhost:3000**

---

## ⚡ Or Use Auto-Start Script
```powershell
.\start-lawgent.ps1
```

---

## 🧪 Test Everything
```powershell
.\test-lawgent.ps1
```

Or manually:
```powershell
cd D:\lawgent\backend
python tests\test_5_legal_cases.py
```

---

## 🌐 Access URLs

| Service | URL |
|---------|-----|
| **Frontend** (Use this) | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |
| Ollama | http://localhost:11434 |

---

## 📋 First Time Setup

### 1. Install Dependencies

**Backend:**
```powershell
cd D:\lawgent\backend
pip install -r requirements.txt
```

**Frontend:**
```powershell
cd D:\lawgent\frontend
npm install
```

### 2. Install Ollama (AI Engine)

Download from: https://ollama.ai

Then pull model:
```powershell
ollama pull llama3.1:8b
```

---

## 🎯 Quick Test Flow

1. **Start services** (3 terminals as shown above)

2. **Open browser**: http://localhost:3000

3. **Register**:
   - Email: test@lawfirm.in
   - Password: SecurePass123!
   - Name: Test Lawyer

4. **Create case**:
   - Click "New Case"
   - Title: Test Criminal Case
   - Type: Criminal
   - Court: Delhi High Court

5. **Ask question**:
   - "What is Section 302 IPC?"
   - Wait ~10 seconds for AI response

6. **Generate strategy**:
   - Click "Generate Strategy"
   - Review action plan with timeline

✅ **System Working!**

---

## 🔧 Common Issues

### Backend won't start
```powershell
pip install -r requirements.txt
```

### Frontend won't start
```powershell
npm install
```

### Ollama not working
```powershell
ollama serve
ollama pull llama3.1:8b
```

### Port already in use
```powershell
# Stop all Python processes
Get-Process python | Stop-Process -Force

# Or change port in code
```

---

## 📚 Full Documentation

- **STARTUP_GUIDE.md** - Complete startup instructions
- **USER_EXPERIENCE.md** - UX flow and user journey
- **TEST_RESULTS_FINAL.md** - Test results documentation

---

## 🎓 User Experience Summary

### What Lawyers Experience:

1. **Register** → Login with email/password

2. **Dashboard** → See all cases, stats, notifications

3. **Create Case** → Fill form with case details
   - Case number, type, court
   - Client, opposite party
   - Dates, tags

4. **Upload Documents** → Drag & drop PDFs
   - Auto OCR extraction
   - AI summarizes each document

5. **Ask Questions** → Natural language
   - "What are my options?"
   - "Draft a bail application"
   - "Find similar cases"

6. **Get AI Analysis** → In ~10 seconds
   - Legal issues identified
   - Applicable Indian laws cited
   - Real case precedents mentioned
   - Strategic recommendations

7. **Generate Strategy** → Complete action plan
   - Case strength score (0-100%)
   - Week-by-week timeline
   - Risk assessment
   - Budget estimate

8. **Continue Working** → Iterative refinement
   - Ask follow-up questions
   - Refine strategy
   - Export to PDF

---

## 💡 Key Features

✅ **Case-Centric**: Each chat = one legal case  
✅ **Context-Aware**: AI knows all case details  
✅ **Indian Law**: IPC, CrPC, Evidence Act  
✅ **Real Precedents**: Actual Supreme Court cases  
✅ **Complete Workflow**: File to strategy to execution  
✅ **Self-Hosted**: Your data stays on your server  

---

## 🎯 The "Aha!" Moment

When a lawyer uploads an FIR, asks *"What are my options?"*, and gets:

```
## Legal Analysis

### Key Issues
- Circumstantial evidence case
- Burden on prosecution beyond reasonable doubt

### Applicable Law
- Section 302 IPC: Murder
- Section 27, Evidence Act: Confessions

### Precedents
- *Sharad Birdhichand Sarda v. State of Maharashtra* (1984) 4 SCC 116
  Five golden principles for circumstantial evidence

### Recommendations
1. Challenge evidence chain completeness
2. File bail application citing weak prosecution
3. Engage forensic expert for independent analysis

### Case Strength: 65% (Moderate)
```

**All in 10 seconds.**

That's the LawGent difference! 🏛️⚖️
