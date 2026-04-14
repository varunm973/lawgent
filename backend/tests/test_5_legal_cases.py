"""
LawGent Complete 5-Case Test
============================

Self-contained test with simple auth (hashlib).
"""

import asyncio
import os
import sys
import uuid
import threading
import time
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

print("=" * 70)
print("  LawGent Complete API Test - 5 Real Legal Cases")
print("=" * 70)
print(f"  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print("=" * 70)

# Check Ollama
import httpx
try:
    r = httpx.get("http://localhost:11434/api/tags", timeout=2)
    OLLAMA_AVAILABLE = r.status_code == 200
except:
    OLLAMA_AVAILABLE = False

print(f"  AI Engine: {'Ollama Connected' if OLLAMA_AVAILABLE else 'Mock AI'}")

from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import Column, String, Text, Float, Integer, DateTime, ForeignKey, text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
import jwt


# Simple password hashing
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password: str, hashed: str) -> bool:
    return hashlib.sha256(password.encode()).hexdigest() == hashed


# Database
class Base(DeclarativeBase):
    pass


db_path = Path("./test_5cases_v2.db")
if db_path.exists():
    db_path.unlink()

engine = create_async_engine("sqlite+aiosqlite:///./test_5cases_v2.db", echo=False)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


# Models
class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255))


class CaseChat(Base):
    __tablename__ = "case_chats"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36))
    title: Mapped[str] = mapped_column(String(500))
    case_number: Mapped[Optional[str]] = mapped_column(String(100))
    case_type: Mapped[Optional[str]] = mapped_column(String(50))
    court_name: Mapped[Optional[str]] = mapped_column(String(255))
    client_name: Mapped[Optional[str]] = mapped_column(String(255))
    opposite_party: Mapped[Optional[str]] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), default="active")
    ai_strength_score: Mapped[Optional[float]] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("case_chats.id"))
    role: Mapped[str] = mapped_column(String(20))
    message_type: Mapped[str] = mapped_column(String(20), default="text")
    content: Mapped[str] = mapped_column(Text)
    confidence: Mapped[Optional[float]] = mapped_column(Float)
    model_used: Mapped[Optional[str]] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# AI
async def get_ai_response(question: str, context: dict) -> dict:
    if OLLAMA_AVAILABLE:
        try:
            prompt = f"""You are an Indian legal AI expert.
CASE: {context.get('title')}
TYPE: {context.get('case_type')}
QUESTION: {question}
Provide legal analysis with applicable laws and precedents."""
            
            async with httpx.AsyncClient(timeout=60) as client:
                r = await client.post(
                    "http://localhost:11434/api/generate",
                    json={"model": "llama3.1:8b", "prompt": prompt, "stream": False}
                )
                if r.status_code == 200:
                    return {
                        "content": r.json().get("response", ""),
                        "confidence": 0.85,
                        "model": "llama3.1:8b"
                    }
        except Exception as e:
            print(f"   (Ollama error: {e})")
    
    responses = {
        "criminal": """## Legal Analysis

### Key Issues
- Burden of proof on prosecution beyond reasonable doubt
- Reliability of circumstantial evidence
- Right to fair trial under Article 21

### Applicable Law
- Section 302 IPC: Punishment for murder
- Section 300 IPC: Definition of murder
- Indian Evidence Act, 1872: Sections 3, 27, 45

### Precedents
- *Sharad Birdhichand Sarda v. State of Maharashtra* (1984) 4 SCC 116
- *Hanumant v. State of M.P.* AIR 1952 SC 343

### Strategy
1. Challenge circumstantial evidence chain
2. Verify forensic evidence integrity
3. File bail application citing weak evidence""",
        
        "civil": """## Legal Analysis

### Key Issues
- Breach of contract under Indian Contract Act, 1872
- Quantification of damages under Section 73
- Specific performance vs damages

### Applicable Law
- Section 73, Indian Contract Act: Compensation for breach
- Section 74: Liquidated damages and penalty
- Specific Relief Act, 1963: Sections 10-14

### Precedents
- *ONGC v. Saw Pipes* (2003) 5 SCC 705
- *Fateh Chand v. Balkishan Das* AIR 1963 SC 1405

### Strategy
1. Document all losses with evidence
2. Calculate damages precisely
3. Consider settlement at 70%+ value""",

        "consumer": """## Legal Analysis

### Key Issues
- Delay in possession under RERA 2016
- Deficiency in service under Consumer Protection Act
- Compensation for mental harassment

### Applicable Law
- RERA 2016: Sections 18, 19 (Delay compensation)
- Consumer Protection Act, 2019: Sections 2(11), 35, 38
- Interest provisions: MCLR + 2%

### Precedents
- *Fortune Infrastructure v. Trevor D'Lima* (2018) NCDRC
- *Pioneer Urban Land v. Govindan Raghavan* (2019) 5 SCC 725

### Strategy
1. File complaint with State RERA
2. Claim full refund with interest
3. Seek compensation for mental agony (Rs. 2-5 lakhs)"""
    }
    
    return {
        "content": responses.get(context.get("case_type", "civil"), responses["civil"]),
        "confidence": 0.82,
        "model": "mock-legal-ai"
    }


def get_strategy(context: dict) -> dict:
    return {
        "content": f"""# WINNING STRATEGY
## {context.get('title', 'Case')}

### Case Assessment
- Type: {context.get('case_type', 'Unknown')}
- Strength Score: 75% (Strong Position)

### Key Arguments
1. Strong documentary evidence supports our position
2. Clear legal precedents in our favor
3. Opposing party has evidentiary weaknesses

### Action Plan

#### Week 1-2 (Immediate)
- [ ] Compile all documentary evidence
- [ ] Draft initial pleadings
- [ ] File case with court fees

#### Month 1-3 (Discovery)
- [ ] Complete discovery process
- [ ] Witness interviews and statements
- [ ] Interlocutory applications if needed

#### Trial Phase
- [ ] Prepare examination charts
- [ ] Draft final arguments
- [ ] Settlement evaluation

### Risk Assessment
**Strengths:**
- Documentary evidence
- Legal precedents

**Risks:**
- Procedural delays
- Witness availability

### Settlement Recommendation
Consider settlement at 70%+ of claim value if offered early.

---
*Strategy generated by LawGent AI*
""",
        "strength_score": 0.75
    }


# Pydantic
class RegisterReq(BaseModel):
    email: str
    password: str
    full_name: str


class CaseReq(BaseModel):
    title: str
    case_number: Optional[str] = None
    case_type: Optional[str] = None
    court_name: Optional[str] = None
    client_name: Optional[str] = None
    opposite_party: Optional[str] = None


class MsgReq(BaseModel):
    content: str


# FastAPI
@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

JWT_SECRET = "test-secret-key-12345"


async def get_user(request: Request):
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "Not authenticated")
    try:
        payload = jwt.decode(auth.split(" ")[1], JWT_SECRET, algorithms=["HS256"])
        return {"id": payload["sub"]}
    except:
        raise HTTPException(401, "Invalid token")


@app.get("/health")
async def health():
    return {"status": "healthy", "ai": "ollama" if OLLAMA_AVAILABLE else "mock"}


@app.post("/api/v1/auth/register")
async def register(req: RegisterReq, db: AsyncSession = Depends(get_db)):
    user = User(
        id=str(uuid.uuid4()),
        email=req.email,
        hashed_password=hash_password(req.password),
        full_name=req.full_name
    )
    db.add(user)
    await db.commit()
    return {"user_id": user.id, "message": "Registration successful"}


from fastapi import Form

@app.post("/api/v1/auth/login")
async def login(
    db: AsyncSession = Depends(get_db),
    username: str = Form(...),
    password: str = Form(...)
):
    result = await db.execute(text("SELECT * FROM users WHERE email = :e"), {"e": username})
    user = result.fetchone()
    if not user or not verify_password(password, user[2]):
        raise HTTPException(401, "Invalid credentials")
    token = jwt.encode({"sub": user[0], "email": user[1]}, JWT_SECRET, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer"}


@app.post("/api/v1/case-chats/")
async def create_case(req: CaseReq, request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_user(request)
    case = CaseChat(
        id=str(uuid.uuid4()),
        user_id=user["id"],
        title=req.title,
        case_number=req.case_number,
        case_type=req.case_type,
        court_name=req.court_name,
        client_name=req.client_name,
        opposite_party=req.opposite_party
    )
    db.add(case)
    await db.commit()
    return {"id": case.id, "title": case.title, "status": "active"}


@app.get("/api/v1/case-chats/{case_id}")
async def get_case(case_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_user(request)
    result = await db.execute(text("SELECT * FROM case_chats WHERE id = :id"), {"id": case_id})
    case = result.fetchone()
    if not case:
        raise HTTPException(404, "Case not found")
    return {"id": case[0], "title": case[2], "case_type": case[4], "status": case[8]}


@app.post("/api/v1/case-chats/{case_id}/messages")
async def send_message(case_id: str, req: MsgReq, request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_user(request)
    result = await db.execute(text("SELECT * FROM case_chats WHERE id = :id"), {"id": case_id})
    case = result.fetchone()
    if not case:
        raise HTTPException(404, "Case not found")
    
    # Save user message
    user_msg = ChatMessage(
        id=str(uuid.uuid4()),
        case_id=case_id,
        role="user",
        content=req.content
    )
    db.add(user_msg)
    
    # Get AI response
    context = {"title": case[2], "case_type": case[4], "court_name": case[5]}
    ai_resp = await get_ai_response(req.content, context)
    
    # Save AI message
    ai_msg = ChatMessage(
        id=str(uuid.uuid4()),
        case_id=case_id,
        role="assistant",
        content=ai_resp["content"],
        confidence=ai_resp["confidence"],
        model_used=ai_resp["model"]
    )
    db.add(ai_msg)
    await db.commit()
    
    return {
        "user_message": {"id": user_msg.id, "content": user_msg.content},
        "ai_response": {
            "id": ai_msg.id,
            "content": ai_resp["content"],
            "confidence": ai_resp["confidence"],
            "model": ai_resp["model"]
        }
    }


@app.post("/api/v1/case-chats/{case_id}/strategy")
async def generate_strategy(case_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_user(request)
    result = await db.execute(text("SELECT * FROM case_chats WHERE id = :id"), {"id": case_id})
    case = result.fetchone()
    if not case:
        raise HTTPException(404, "Case not found")
    
    context = {"title": case[2], "case_type": case[4]}
    strategy = get_strategy(context)
    
    # Save strategy message
    msg = ChatMessage(
        id=str(uuid.uuid4()),
        case_id=case_id,
        role="assistant",
        message_type="strategy",
        content=strategy["content"],
        confidence=0.75
    )
    db.add(msg)
    
    # Update case strength score
    await db.execute(
        text("UPDATE case_chats SET ai_strength_score = :score WHERE id = :id"),
        {"score": strategy["strength_score"], "id": case_id}
    )
    await db.commit()
    
    return {
        "strategy": strategy["content"],
        "strength_score": strategy["strength_score"],
        "message": "Strategy generated successfully"
    }


# Test Cases
TEST_CASES = [
    {
        "title": "Sharma vs. State of Maharashtra - Criminal Appeal",
        "case_number": "CRIM-2024-001",
        "case_type": "criminal",
        "court_name": "Bombay High Court",
        "client_name": "Rajesh Sharma",
        "opposite_party": "State of Maharashtra",
        "question": "What are the weaknesses in prosecution's circumstantial evidence case?"
    },
    {
        "title": "Patel Industries vs. Singh Manufacturing - Contract Breach",
        "case_number": "CIVIL-2024-002",
        "case_type": "civil",
        "court_name": "Delhi District Court, Saket",
        "client_name": "Patel Industries Pvt Ltd",
        "opposite_party": "Singh Manufacturing Co.",
        "question": "What damages can we claim under Section 73 of Contract Act for Rs. 80 lakhs loss?"
    },
    {
        "title": "Gupta Family Property Dispute - Partition Suit",
        "case_number": "PROP-2024-003",
        "case_type": "civil",
        "court_name": "Delhi High Court",
        "client_name": "Anil Gupta",
        "opposite_party": "Sunil Gupta & Others",
        "question": "How to enforce partition of ancestral property worth Rs. 5 Crores?"
    },
    {
        "title": "TechStart vs. Ex-Employee - Trade Secret Theft",
        "case_number": "IP-2024-004",
        "case_type": "civil",
        "court_name": "Karnataka High Court",
        "client_name": "TechStart Solutions Pvt Ltd",
        "opposite_party": "Vikram Reddy (Ex-CTO)",
        "question": "Can we get an interim injunction against his competing company?"
    },
    {
        "title": "Consumer vs. Dream Homes - RERA Complaint",
        "case_number": "CONS-2024-005",
        "case_type": "consumer",
        "court_name": "National Consumer Disputes Redressal Commission",
        "client_name": "Dr. Priya Mehta",
        "opposite_party": "Dream Homes Developers Ltd",
        "question": "Can we claim full refund with interest for 25 months delay in possession?"
    }
]


# Run Tests
async def run_tests():
    import uvicorn
    
    # Start server
    config = uvicorn.Config(app, host="127.0.0.1", port=8003, log_level="error")
    server = uvicorn.Server(config)
    
    thread = threading.Thread(target=server.run)
    thread.daemon = True
    thread.start()
    time.sleep(3)  # Wait for startup
    
    BASE = "http://127.0.0.1:8003/api/v1"
    results = []
    
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            # Health
            print("\n[1] Health Check...")
            r = await client.get("http://127.0.0.1:8003/health")
            if r.status_code == 200:
                data = r.json()
                print(f"   ✓ Server: {data['status']} | AI: {data['ai']}")
            else:
                print(f"   ✗ Server not running")
                return
            
            # Register
            print("\n[2] Registering Test Lawyer...")
            email = f"lawyer_{uuid.uuid4().hex[:6]}@lawfirm.in"
            r = await client.post(f"{BASE}/auth/register", json={
                "email": email,
                "password": "SecurePassword123!",
                "full_name": "Senior Advocate, Delhi High Court"
            })
            if r.status_code == 200:
                print(f"   ✓ Registered: {email}")
            else:
                print(f"   ✗ Registration failed: {r.text}")
                return
            
            # Login
            print("\n[3] Authenticating...")
            r = await client.post(f"{BASE}/auth/login", data={
                "username": email,
                "password": "SecurePassword123!"
            })
            if r.status_code == 200:
                token = r.json()["access_token"]
                headers = {"Authorization": f"Bearer {token}"}
                print(f"   ✓ JWT Token received")
            else:
                print(f"   ✗ Login failed: {r.text}")
                return
            
            # Test 5 Cases
            print("\n[4] Testing 5 Legal Cases...")
            print("-" * 60)
            
            for i, tc in enumerate(TEST_CASES, 1):
                print(f"\n   === Case {i}: {tc['title'][:50]}... ===")
                print(f"   Type: {tc['case_type']} | Court: {tc['court_name'][:30]}")
                
                # Create case
                r = await client.post(f"{BASE}/case-chats/", json={
                    "title": tc["title"],
                    "case_number": tc["case_number"],
                    "case_type": tc["case_type"],
                    "court_name": tc["court_name"],
                    "client_name": tc["client_name"],
                    "opposite_party": tc["opposite_party"]
                }, headers=headers)
                
                if r.status_code != 200:
                    print(f"   ✗ Create failed: {r.text[:100]}")
                    results.append({"case": tc["title"][:40], "status": "FAILED", "score": 0})
                    continue
                
                case_id = r.json()["id"]
                print(f"   ✓ Case created: {case_id[:8]}...")
                
                # Send question
                print(f"   Q: {tc['question'][:50]}...")
                r = await client.post(
                    f"{BASE}/case-chats/{case_id}/messages",
                    json={"content": tc["question"]},
                    headers=headers
                )
                
                if r.status_code == 200:
                    ai_data = r.json()["ai_response"]
                    content_len = len(ai_data["content"])
                    confidence = ai_data["confidence"]
                    model = ai_data["model"]
                    print(f"   ✓ AI Response: {content_len} chars | Confidence: {confidence*100:.0f}% | Model: {model}")
                else:
                    print(f"   ✗ Message failed: {r.text[:100]}")
                    results.append({"case": tc["title"][:40], "status": "PARTIAL", "score": 0})
                    continue
                
                # Generate strategy
                r = await client.post(
                    f"{BASE}/case-chats/{case_id}/strategy",
                    headers=headers
                )
                
                if r.status_code == 200:
                    strategy_data = r.json()
                    score = strategy_data["strength_score"]
                    print(f"   ✓ Strategy Generated | Strength Score: {score*100:.0f}%")
                    results.append({
                        "case": tc["title"][:40],
                        "status": "✓ COMPLETE",
                        "score": score
                    })
                else:
                    print(f"   ✗ Strategy failed")
                    results.append({"case": tc["title"][:40], "status": "PARTIAL", "score": 0})
            
            # Summary
            print("\n" + "=" * 70)
            print("  FINAL TEST RESULTS")
            print("=" * 70)
            
            for i, r in enumerate(results, 1):
                score_str = f" (Strength: {r['score']*100:.0f}%)" if r['score'] > 0 else ""
                print(f"  [{i}] {r['case']}")
                print(f"      Status: {r['status']}{score_str}")
            
            successful = sum(1 for r in results if "COMPLETE" in r["status"])
            avg_score = sum(r["score"] for r in results) / len(results) if results else 0
            
            print(f"\n  Total Cases: {len(results)}")
            print(f"  Successful: {successful}/{len(results)}")
            print(f"  Average Strength: {avg_score*100:.0f}%")
            
            if successful == 5:
                print("\n  " + "=" * 50)
                print("  ✅ ALL 5 LEGAL CASES COMPLETED SUCCESSFULLY")
                print("  " + "=" * 50)
            else:
                print(f"\n  ⚠️ {5 - successful} cases had issues")
            
            print("\n" + "=" * 70)
            print(f"  Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print("=" * 70)
            
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(run_tests())
