# 🏛️ LawGent - Enterprise Legal AI Platform

> **The Operating System for Indian Law Firms**

Self-hosted AI legal research, document management, and practice automation built specifically for the Indian legal system.

## 🌟 Features

### 🤖 Self-Hosted AI (Zero Data Leakage)
- **Llama 3.1 405B** for legal reasoning (production)
- **Ollama** with Llama 3.1 8B (development)
- **BGE embeddings** for semantic search
- **100% air-gapped** - no data sent to third parties

### 📚 Indian Legal Corpus
- Supreme Court judgments (1950-present)
- All 25 High Courts decisions
- Bare Acts with section-level search
- Automated citation extraction & verification

### 🔒 Military-Grade Security
- AES-256-GCM encryption at rest
- TLS 1.3 in transit
- TOTP-based MFA
- Blockchain-style audit logs
- ISO 27001 & SOC 2 Type II compliant
- DPDP Act 2023 ready

### ⚖️ Practice Management
- Case lifecycle tracking
- Document management with OCR
- Version control (Git-style)
- Time & billing integration
- Court calendar sync

## 🚀 Quick Start

### Prerequisites
- Docker & Docker Compose
- Node.js 18+ (for frontend development)
- Python 3.11+ (for backend development)
- 32GB RAM minimum (64GB recommended for AI)
- NVIDIA GPU (optional, for faster inference)

### 1. Clone and Setup

```bash
# Clone repository
git clone https://github.com/your-org/lawgent.git
cd lawgent

# Copy environment template
cp .env.example .env

# Edit .env with your settings
# IMPORTANT: Change SECRET_KEY and ENCRYPTION_KEY
```

### 2. Start Services

```bash
# Development mode (CPU)
docker compose up

# With AI services (Ollama + Weaviate)
docker compose --profile ai up

# Production with nginx
docker compose --profile full up -d

# With GPU support
docker compose --profile gpu up
```

### 3. Access Application

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs (dev only)
- **pgAdmin**: http://localhost:5050 (dev only)

### 4. Initial Setup

```bash
# Create database tables
docker compose exec backend python -m app.scripts.init_db

# Load Indian Contract Act (required for first deliverable)
docker compose exec backend python -m app.scripts.load_contract_act

# Create admin user
docker compose exec backend python -m app.scripts.create_admin
```

## 📁 Project Structure

```
lawgent/
├── backend/                 # FastAPI backend
│   ├── app/
│   │   ├── ai/             # AI engine & legal agent
│   │   ├── api/            # REST API endpoints
│   │   ├── core/           # Config, security, database
│   │   ├── corpus/         # Legal corpus ingestion
│   │   ├── middleware/     # Request middleware
│   │   ├── models/         # SQLAlchemy models
│   │   └── services/       # Business logic
│   ├── scripts/            # Management scripts
│   └── requirements.txt
├── frontend/               # Next.js frontend
│   ├── app/               # App router pages
│   ├── components/        # React components
│   └── lib/               # Utilities
├── docker/                # Docker configurations
│   ├── nginx/            # Reverse proxy
│   └── postgres/         # Database init
└── docker-compose.yml    # Service orchestration
```

## 🔧 Development

### Backend Development

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows

# Install dependencies
pip install -r requirements.txt

# Run with hot reload
uvicorn app.main:app --reload --port 8000
```

### Frontend Development

```bash
cd frontend

# Install dependencies
npm install

# Run dev server
npm run dev
```

### Running Tests

```bash
# Backend tests
cd backend
pytest

# Frontend tests
cd frontend
npm run test
```

## 🔐 Security Configuration

### Environment Variables

```env
# Required - Generate with: openssl rand -hex 32
SECRET_KEY=your-super-secret-key-minimum-32-characters

# Required - Generate with: openssl rand -hex 16
ENCRYPTION_KEY=your-32-byte-encryption-key

# Database
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/lawgent

# AI Configuration (Ollama - Self-hosted)
AI_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b

# Vector Database (Weaviate)
WEAVIATE_URL=http://localhost:8080

# Email (Google OAuth)
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-client-secret
GOOGLE_REFRESH_TOKEN=your-refresh-token
EMAIL_FROM=noreply@yourdomain.com

# Object Storage (MinIO)
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=your-minio-access-key
MINIO_SECRET_KEY=your-minio-secret-key
MINIO_BUCKET_NAME=lawgent-documents
MINIO_SECURE=false

# Monitoring (Sentry)
SENTRY_DSN=https://your-sentry-dsn@sentry.io/project-id

# For production GPU deployment
VLLM_MODEL=meta-llama/Llama-3.1-405B-Instruct
VLLM_TENSOR_PARALLEL_SIZE=8
```

### Service Setup Guides

#### 1. Google OAuth Email Setup

To send emails via Gmail using OAuth (more secure than SMTP):

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing
3. Enable the **Gmail API**
4. Configure OAuth Consent Screen:
   - User type: Internal (for org) or External
   - Add scope: `https://www.googleapis.com/auth/gmail.send`
5. Create OAuth 2.0 credentials:
   - Application type: Desktop app
   - Download the client ID and secret
6. Get refresh token:
   ```bash
   # Run this script to authorize and get refresh token
   docker compose exec backend python -m app.scripts.google_oauth_setup
   ```
7. Add credentials to `.env` file

#### 2. MinIO Object Storage Setup

MinIO provides S3-compatible self-hosted storage:

```bash
# Start MinIO standalone (already in docker-compose)
docker compose up minio -d

# Access MinIO Console
# URL: http://localhost:9001
# Default: minioadmin / minioadmin

# Create bucket via CLI
docker compose exec minio mc alias set local http://localhost:9000 minioadmin minioadmin
docker compose exec minio mc mb local/lawgent-documents
```

#### 3. Sentry Error Monitoring Setup

1. Create account at [sentry.io](https://sentry.io)
2. Create new project (Python/FastAPI)
3. Copy DSN to `SENTRY_DSN` in `.env`
4. Test integration:
   ```bash
   curl http://localhost:8000/sentry-debug
   # This will trigger a test error visible in Sentry dashboard
   ```

#### 4. Weaviate Vector Database

```bash
# Start Weaviate (already in docker-compose)
docker compose up weaviate -d

# Verify Weaviate is running
curl http://localhost:8080/v1/.well-known/ready

# Create schema for legal documents
docker compose exec backend python -m app.scripts.init_weaviate
```

#### 5. Ollama AI Setup

```bash
# Start Ollama
docker compose up ollama -d

# Pull the Llama model
docker compose exec ollama ollama pull llama3.1:8b

# Test the model
curl http://localhost:11434/api/generate -d '{
  "model": "llama3.1:8b",
  "prompt": "Explain Section 10 of Indian Contract Act"
}'
```

### MFA Setup

MFA is required for all users in production. To enable:

1. Navigate to Settings > Security
2. Click "Enable MFA"
3. Scan QR code with authenticator app
4. Enter 6-digit code to confirm

## 📊 API Documentation

### Authentication

```bash
# Login
curl -X POST http://localhost:8000/api/v1/auth/login \
  -d "username=user@example.com&password=yourpassword"

# Use token in subsequent requests
curl http://localhost:8000/api/v1/ai/research \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"query": "What is Section 10 of Contract Act?"}'
```

### Key Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/auth/login` | POST | User login |
| `/api/v1/auth/register` | POST | User registration |
| `/api/v1/ai/research` | POST | Legal research query |
| `/api/v1/ai/research/stream` | POST | Streaming research |
| `/api/v1/documents` | GET/POST | Document management |
| `/api/v1/contract-act/query` | POST | Contract Act queries |

## 🚀 Production Deployment

### On-Premise Deployment

1. **Hardware Requirements**:
   - 8x NVIDIA A100 80GB (for Llama 3.1 405B)
   - 512GB RAM
   - 10TB NVMe storage
   - 10Gbps network

2. **SSL Certificates**:
   ```bash
   # Place certificates in docker/nginx/ssl/
   cp your-cert.pem docker/nginx/ssl/fullchain.pem
   cp your-key.pem docker/nginx/ssl/privkey.pem
   ```

3. **Start Production**:
   ```bash
   docker compose --profile full up -d
   ```

### SaaS Multi-tenant

For SaaS deployment, set:
```env
DEPLOYMENT_MODE=saas
ENABLE_MULTI_TENANT=true
```

## 📜 Legal Compliance

LawGent is designed for compliance with:

- **IT Act 2000** - Electronic records and signatures
- **DPDP Act 2023** - Data protection requirements
- **Bar Council Rules** - Professional conduct
- **ISO 27001** - Information security
- **SOC 2 Type II** - Security controls

## 🤝 Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## 📄 License

Proprietary - All rights reserved.

## 📞 Support

- **Email**: support@lawgent.in
- **Documentation**: https://docs.lawgent.in
- **Enterprise Support**: enterprise@lawgent.in

---

Made with ❤️ in India 🇮🇳 for Indian Law Firms
