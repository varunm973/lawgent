# LawGent Case-Centric Legal AI System
## Complete Implementation Guide

### 🎯 System Overview

LawGent is a **case-centric legal AI chatbot** where:
- **Each chat = One legal case**
- Lawyers upload case documents (judgments, contracts, petitions)
- AI analyzes ALL documents in context
- Generates **winning strategies** with cited precedents
- Handles **critical situations** (limitation expiring, urgent hearings)

### 📁 System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         FRONTEND                                 │
│  Next.js 14 + React + Tailwind + shadcn/ui                      │
│  ┌─────────────────┐  ┌──────────────┐  ┌──────────────────┐   │
│  │ Case List Page  │  │ Chat Page    │  │ Document Viewer  │   │
│  │ /cases          │  │ /cases/:id   │  │ AI Summary Tab   │   │
│  └─────────────────┘  └──────────────┘  └──────────────────┘   │
└────────────────────────────┬────────────────────────────────────┘
                             │ REST API + WebSocket
┌────────────────────────────┴────────────────────────────────────┐
│                         BACKEND                                  │
│  FastAPI + SQLAlchemy + Security Middleware                     │
│  ┌─────────────┐  ┌───────────────┐  ┌────────────────┐        │
│  │ Auth API    │  │ Case Chat API │  │ Document API   │        │
│  │ JWT + MFA   │  │ CRUD + AI     │  │ Upload + OCR   │        │
│  └─────────────┘  └───────────────┘  └────────────────┘        │
│                            │                                     │
│  ┌─────────────────────────┴─────────────────────────────┐     │
│  │              CASE-CENTRIC AI ENGINE                    │     │
│  │  ┌────────────┐  ┌─────────────┐  ┌──────────────┐   │     │
│  │  │ CaseAgent  │  │ DocProcessor│  │ VectorStore  │   │     │
│  │  │ Strategy   │  │ OCR + Parse │  │ Weaviate     │   │     │
│  │  │ Generator  │  │ AI Summary  │  │ Embeddings   │   │     │
│  │  └────────────┘  └─────────────┘  └──────────────┘   │     │
│  └───────────────────────────────────────────────────────┘     │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────┴────────────────────────────────────┐
│                         DATA LAYER                               │
│  ┌──────────────┐  ┌───────────────┐  ┌─────────────────┐      │
│  │ PostgreSQL   │  │ Weaviate      │  │ File Storage    │      │
│  │ Cases, Users │  │ Vectors       │  │ Documents       │      │
│  │ Messages     │  │ Search        │  │ Local/MinIO     │      │
│  └──────────────┘  └───────────────┘  └─────────────────┘      │
└──────────────────────────────────────────────────────────────────┘
                             │
┌────────────────────────────┴────────────────────────────────────┐
│                     SELF-HOSTED AI                               │
│  ┌──────────────────────────────────────────────────────┐      │
│  │ Development: Ollama + Llama 3.1 8B                    │      │
│  │ Production:  vLLM + Llama 3.1 405B (8x A100 GPUs)    │      │
│  │ NO EXTERNAL API CALLS - Complete Data Sovereignty     │      │
│  └──────────────────────────────────────────────────────┘      │
└──────────────────────────────────────────────────────────────────┘
```

### 🚀 Quick Start

#### Prerequisites
- Python 3.10+
- Node.js 18+
- PostgreSQL 14+
- Ollama (for AI)
- Weaviate (for vector search)

#### 1. Backend Setup
```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp ../.env.example ../.env
# Edit .env with your settings

# Run database migrations
python scripts/migrate_db.py --full

# Start backend
uvicorn app.main:app --reload
```

#### 2. Frontend Setup
```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

#### 3. AI Setup (Ollama)
```bash
# Install Ollama from https://ollama.ai
ollama pull llama3.1:8b
ollama serve
```

### 📊 Database Schema

#### Case Chats
| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | Owner lawyer |
| title | String | Case title |
| case_number | String | Internal case number |
| court_case_number | String | Official court case number |
| case_type | Enum | civil/criminal/writ/etc |
| court_type | Enum | supreme/high/district/tribunal |
| client_name | String | Client name |
| opposite_party | String | Opposition |
| status | Enum | active/archived/closed |
| ai_case_summary | Text | AI-generated summary |
| ai_strength_score | Float | Case winning probability |
| documents_count | Integer | Total documents |
| messages_count | Integer | Total messages |

#### Chat Messages
| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| case_id | UUID | FK to CaseChat |
| role | Enum | user/assistant/system |
| message_type | Enum | text/strategy/critical/document |
| content | Text | Message content |
| citations | JSONB | Legal citations extracted |
| confidence | Float | AI confidence score |
| sources_used | Array | Document IDs referenced |

#### Case Documents
| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| case_id | UUID | FK to CaseChat |
| file_name | String | Original filename |
| file_path | String | Storage path |
| processing_status | Enum | pending/processing/completed/failed |
| ai_summary | Text | AI document summary |
| ai_document_type | String | judgment/contract/petition |
| ai_relevance_score | Float | Relevance to case |

### 🔐 Security Layers

| Layer | Implementation |
|-------|----------------|
| Authentication | JWT tokens (access + refresh) |
| Authorization | Role-based (lawyer, admin, team) |
| Encryption | AES-256-GCM at rest |
| Transport | TLS 1.3 |
| Rate Limiting | 100 req/min default, 20 for AI |
| Audit Logging | All actions logged with IP |
| Input Validation | Pydantic schemas |
| CSRF Protection | Token-based |
| XSS Prevention | Content Security Policy |

### 🤖 AI Features

#### 1. Case Analysis
```python
# User uploads judgment.pdf
POST /api/v1/case-chats/{case_id}/documents

# AI automatically:
# - Extracts text (OCR if needed)
# - Identifies document type
# - Summarizes content
# - Extracts entities (dates, amounts, parties)
# - Calculates relevance score
```

#### 2. Chat with Case Context
```python
# User asks a question
POST /api/v1/case-chats/{case_id}/messages
{
    "content": "What are the strengths of our case?"
}

# AI responds using ONLY case documents
# No hallucinated citations
# All references verified against uploaded documents
```

#### 3. Winning Strategy Generation
```python
# Generate comprehensive strategy
POST /api/v1/case-chats/{case_id}/strategy

# Returns:
# - Case strength assessment (percentage)
# - Key legal arguments with citations
# - Evidence strategy
# - Procedural recommendations
# - Opponent prediction
# - Timeline & action plan
# - Risk mitigation
```

#### 4. Critical Situation Handling
```python
# Handle urgent matter
POST /api/v1/case-chats/{case_id}/critical
{
    "situation": "Limitation period expiring in 2 days"
}

# Returns:
# - Immediate actions (24-48 hours)
# - Emergency remedies available
# - Required documentation
# - Backup plans
```

### 📁 File Structure

```
lawgent/
├── backend/
│   ├── app/
│   │   ├── ai/
│   │   │   ├── case_agent.py      # Case-centric AI engine
│   │   │   ├── engine.py          # LLM provider abstraction
│   │   │   └── vector_store.py    # Weaviate integration
│   │   ├── api/
│   │   │   └── v1/
│   │   │       └── endpoints/
│   │   │           ├── case_chats.py  # Case chat CRUD + AI
│   │   │           └── auth.py        # Authentication
│   │   ├── middleware/
│   │   │   └── security.py        # Rate limiting, JWT, audit
│   │   ├── models/
│   │   │   └── cases.py           # Database models
│   │   ├── services/
│   │   │   └── document_processor.py  # Document processing
│   │   └── main.py                # FastAPI app
│   ├── scripts/
│   │   ├── migrate_db.py          # Database migrations
│   │   └── startup.py             # System startup
│   └── tests/
│       └── test_case_system.py    # Test suite
├── frontend/
│   ├── app/
│   │   └── dashboard/
│   │       └── cases/
│   │           ├── page.tsx       # Case list
│   │           └── [caseId]/
│   │               └── page.tsx   # Chat interface
│   └── lib/
│       └── api.ts                 # API client
└── docker-compose.yml             # Container orchestration
```

### 🧪 Testing

```bash
# Run backend tests
cd backend
pytest tests/ -v

# Run specific test
pytest tests/test_case_system.py::TestSecurityMiddleware -v

# Run with coverage
pytest tests/ --cov=app --cov-report=html
```

### 📈 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| /api/v1/case-chats | GET | List all cases |
| /api/v1/case-chats | POST | Create new case |
| /api/v1/case-chats/{id} | GET | Get case details |
| /api/v1/case-chats/{id} | PATCH | Update case |
| /api/v1/case-chats/{id} | DELETE | Archive case |
| /api/v1/case-chats/{id}/messages | GET | Get chat messages |
| /api/v1/case-chats/{id}/messages | POST | Send message (triggers AI) |
| /api/v1/case-chats/{id}/documents | GET | List documents |
| /api/v1/case-chats/{id}/documents | POST | Upload document |
| /api/v1/case-chats/{id}/strategy | POST | Generate winning strategy |
| /api/v1/case-chats/{id}/critical | POST | Handle critical situation |

### 🔧 Configuration

Key environment variables:

```env
# Database
DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/lawgent

# AI
AI_PROVIDER=ollama  # or vllm
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b

# Security
SECRET_KEY=your-32-char-secret
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Vector Store
WEAVIATE_URL=http://localhost:8080
```

### 🚢 Production Deployment

For production with vLLM on GPUs:

```yaml
# docker-compose.prod.yml
services:
  vllm:
    image: vllm/vllm-openai:latest
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 8
              capabilities: [gpu]
    command: ["--model", "meta-llama/Llama-3.1-405B-Instruct"]
```

### 📞 Support

- Documentation: /docs (development mode)
- Health Check: GET /health
- API Schema: /openapi.json

---

**Built for Indian Law Firms**
*Self-hosted AI • Military-grade Security • Case-centric Intelligence*
