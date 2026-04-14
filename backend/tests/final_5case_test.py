"""
LawGent Complete System Test - 5 Real Cases
============================================

Self-contained test with embedded server.
Tests full legal AI workflow through API.
"""

import asyncio
import os
import sys
import uuid
import threading
import time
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

# Imports
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import Column, String, Text, Float, Integer, DateTime, ForeignKey, text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from passlib.hash import bcrypt
import jwt


# ==================== Database Setup ====================
class Base(DeclarativeBase):
    pass


db_path = Path("./test_5cases.db")
if db_path.exists():
    db_path.unlink()

engine = create_async_engine("sqlite+aiosqlite:///./test_5cases.db", echo=False)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


# ==================== Models ====================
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


# ==================== AI ====================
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
        except:
            pass
    
    # Mock response
    responses = {
        "criminal": """## Legal Analysis
### Key Issues
- Burden of proof on prosecution
- Circumstantial evidence reliability

### Applicable Law
- Section 302 IPC: Murder
- Indian Evidence Act

### Precedents
- *Sharad Sarda v. State of Maharashtra*
- *Hanumant v. State of M.P.*

### Strategy
Challenge evidence chain, verify forensics""",
        
        "civil": """## Legal Analysis
### Key Issues
- Breach of contract
- Damages quantification

### Applicable Law
- Section 73: Compensation
- Specific Relief Act

### Precedents
- *ONGC v. Saw Pipes*
- *Fateh Chand v. Balkishan Das*

### Strategy
Document losses, consider settlement""",

        "consumer": """## Legal Analysis
### Key Issues
- Delayed possession
- Deficiency in service

### Applicable Law
- RERA 2016: Sections 18, 19
- Consumer Protection Act

### Precedents
- *Pioneer Urban v. Govindan Raghavan*

### Strategy
File RERA complaint, claim refund with interest"""
    }
    
    return {
        "content": responses.get(context.get("case_type", "civil"), responses["civil"]),
        "confidence": 0.82,
        "model": "mock-ai"
    }


def get_strategy(context: dict) -> dict:
    return {
        "content": f"""# WINNING STRATEGY
## {context.get('title')}

### Assessment
- Strength Score: 75%
- Type: {context.get('case_type')}

### Action Plan
1. Week 1-2: Evidence compilation
2. Month 1-3: Discovery phase
3. Trial: Final arguments

*LawGent AI*""",
        "strength_score": 0.75
    }


# ==================== Pydantic ====================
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


# ==================== FastAPI ====================
@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

JWT_SECRET = "test-secret"


async def get_user(request: Request):
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401)
    try:
        payload = jwt.decode(auth.split(" ")[1], JWT_SECRET, algorithms=["HS256"])
        return {"id": payload["sub"]}
    except:
        raise HTTPException(401)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/v1/auth/register")
async def register(req: RegisterReq, db: AsyncSession = Depends(get_db)):
    user = User(id=str(uuid.uuid4()), email=req.email, 
                hashed_password=bcrypt.hash(req.password), full_name=req.full_name)
    db.add(user)
    await db.commit()
    return {"id": user.id}


@app.post("/api/v1/auth/login")
async def login(db: AsyncSession = Depends(get_db), username: str = "", password: str = ""):
    result = await db.execute(text("SELECT * FROM users WHERE email = :e"), {"e": username})
    user = result.fetchone()
    if not user or not bcrypt.verify(password, user[2]):
        raise HTTPException(401)
    return {"access_token": jwt.encode({"sub": user[0]}, JWT_SECRET), "token_type": "bearer"}


@app.post("/api/v1/case-chats/")
async def create_case(req: CaseReq, request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_user(request)
    case = CaseChat(id=str(uuid.uuid4()), user_id=user["id"], title=req.title,
                    case_number=req.case_number, case_type=req.case_type,
                    court_name=req.court_name, client_name=req.client_name,
                    opposite_party=req.opposite_party)
    db.add(case)
    await db.commit()
    return {"id": case.id, "title": case.title}


@app.post("/api/v1/case-chats/{case_id}/messages")
async def send_msg(case_id: str, req: MsgReq, request: Request, db: AsyncSession = Depends(get_db)):
    await get_user(request)
    result = await db.execute(text("SELECT * FROM case_chats WHERE id = :id"), {"id": case_id})
    case = result.fetchone()
    if not case:
        raise HTTPException(404)
    
    user_msg = ChatMessage(id=str(uuid.uuid4()), case_id=case_id, role="user", content=req.content)
    db.add(user_msg)
    
    context = {"title": case[2], "case_type": case[4]}
    ai_resp = await get_ai_response(req.content, context)
    
    ai_msg = ChatMessage(id=str(uuid.uuid4()), case_id=case_id, role="assistant",
                         content=ai_resp["content"], confidence=ai_resp["confidence"],
                         model_used=ai_resp["model"])
    db.add(ai_msg)
    await db.commit()
    
    return {"ai_response": {"content": ai_resp["content"], "confidence": ai_resp["confidence"]}}


@app.post("/api/v1/case-chats/{case_id}/strategy")
async def gen_strategy(case_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    await get_user(request)
    result = await db.execute(text("SELECT * FROM case_chats WHERE id = :id"), {"id": case_id})
    case = result.fetchone()
    if not case:
        raise HTTPException(404)
    
    strategy = get_strategy({"title": case[2], "case_type": case[4]})
    
    msg = ChatMessage(id=str(uuid.uuid4()), case_id=case_id, role="assistant",
                      message_type="strategy", content=strategy["content"])
    db.add(msg)
    await db.execute(text("UPDATE case_chats SET ai_strength_score = :s WHERE id = :id"),
                     {"s": strategy["strength_score"], "id": case_id})
    await db.commit()
    
    return {"strategy": strategy["content"], "strength_score": strategy["strength_score"]}


# ==================== Test Cases ====================
TEST_CASES = [
    {"title": "Sharma vs. State of Maharashtra - Criminal Appeal", "case_number": "CRIM-2024-001",
     "case_type": "criminal", "court_name": "Bombay High Court", "client_name": "Rajesh Sharma",
     "opposite_party": "State of Maharashtra", "question": "What are weaknesses in prosecution's evidence?"},
    
    {"title": "Patel Industries vs. Singh Manufacturing - Contract Breach", "case_number": "CIVIL-2024-002",
     "case_type": "civil", "court_name": "Delhi District Court", "client_name": "Patel Industries",
     "opposite_party": "Singh Manufacturing", "question": "What damages can we claim under Section 73?"},
    
    {"title": "Gupta Family Property Dispute - Partition Suit", "case_number": "PROP-2024-003",
     "case_type": "civil", "court_name": "Delhi High Court", "client_name": "Anil Gupta",
     "opposite_party": "Sunil Gupta & Others", "question": "How to enforce partition of ancestral property?"},
    
    {"title": "TechStart vs. Ex-Employee - Trade Secret Theft", "case_number": "IP-2024-004",
     "case_type": "civil", "court_name": "Karnataka High Court", "client_name": "TechStart Solutions",
     "opposite_party": "Vikram Reddy", "question": "Can we get injunction against competing company?"},
    
    {"title": "Consumer vs. Dream Homes - RERA Complaint", "case_number": "CONS-2024-005",
     "case_type": "consumer", "court_name": "NCDRC", "client_name": "Dr. Priya Mehta",
     "opposite_party": "Dream Homes Developers", "question": "Can we claim full refund with interest?"}
]


# ==================== Run Tests ====================
async def run_tests():
    import uvicorn
    
    # Start server in thread
    config = uvicorn.Config(app, host="127.0.0.1", port=8002, log_level="error")
    server = uvicorn.Server(config)
    
    thread = threading.Thread(target=server.run)
    thread.daemon = True
    thread.start()
    time.sleep(2)
    
    BASE = "http://127.0.0.1:8002/api/v1"
    results = []
    
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            # Health check
            print("\n[1] Health Check...")
            r = await client.get("http://127.0.0.1:8002/health")
            print(f"   ✓ Server: {r.json().get('status')}")
            
            # Register
            print("\n[2] Register Lawyer...")
            email = f"lawyer_{uuid.uuid4().hex[:6]}@lawfirm.in"
            r = await client.post(f"{BASE}/auth/register", json={
                "email": email, "password": "Test123!", "full_name": "Senior Advocate"
            })
            print(f"   ✓ Registered: {email}")
            
            # Login
            print("\n[3] Login...")
            r = await client.post(f"{BASE}/auth/login", data={"username": email, "password": "Test123!"})
            token = r.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}
            print(f"   ✓ Token received")
            
            # Test 5 cases
            print("\n[4] Testing 5 Legal Cases...")
            
            for i, tc in enumerate(TEST_CASES, 1):
                print(f"\n   --- Case {i}: {tc['title'][:45]}... ---")
                
                # Create
                r = await client.post(f"{BASE}/case-chats/", json={
                    "title": tc["title"], "case_number": tc["case_number"],
                    "case_type": tc["case_type"], "court_name": tc["court_name"],
                    "client_name": tc["client_name"], "opposite_party": tc["opposite_party"]
                }, headers=headers)
                
                if r.status_code != 200:
                    print(f"   ✗ Create failed")
                    results.append({"case": tc["title"][:35], "status": "FAILED"})
                    continue
                
                case_id = r.json()["id"]
                print(f"   ✓ Created: {case_id[:8]}...")
                
                # Ask question
                r = await client.post(f"{BASE}/case-chats/{case_id}/messages",
                                      json={"content": tc["question"]}, headers=headers)
                
                if r.status_code == 200:
                    content = r.json()["ai_response"]["content"]
                    print(f"   ✓ AI Response ({len(content)} chars)")
                else:
                    print(f"   ✗ Message failed")
                    continue
                
                # Strategy
                r = await client.post(f"{BASE}/case-chats/{case_id}/strategy", headers=headers)
                
                if r.status_code == 200:
                    score = r.json()["strength_score"]
                    print(f"   ✓ Strategy (Strength: {score*100:.0f}%)")
                    results.append({"case": tc["title"][:35], "status": "✓ COMPLETE", "score": score})
                else:
                    results.append({"case": tc["title"][:35], "status": "PARTIAL"})
            
            # Summary
            print("\n" + "=" * 70)
            print("  FINAL RESULTS")
            print("=" * 70)
            
            for i, r in enumerate(results, 1):
                score = f" ({r.get('score', 0)*100:.0f}%)" if 'score' in r else ""
                print(f"  [{i}] {r['case']}: {r['status']}{score}")
            
            successful = sum(1 for r in results if "COMPLETE" in r["status"])
            print(f"\n  Total: {len(results)} | Success: {successful}")
            
            if successful == 5:
                print("\n  ✅ ALL 5 CASES COMPLETED SUCCESSFULLY")
            
            print("=" * 70)
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(run_tests())
