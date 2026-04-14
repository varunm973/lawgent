"""
LawGent - Enterprise Legal AI Platform
======================================

The operating system for Indian law firms.

Self-hosted AI • Military-grade Security • Indian Legal Corpus
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncGenerator

import sentry_sdk
from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import settings, DeploymentMode
from app.core.database import AsyncSessionLocal, engine
from app.core.audit import AuditAction, AuditLogger
from app.middleware.security import (
    SecurityMiddleware,
    RequestValidationMiddleware,
    AuditLogMiddleware,
    rate_limiter
)

# ==================== Sentry Initialization ====================
# Initialize Sentry for error tracking and performance monitoring
SENTRY_DSN = os.getenv("SENTRY_DSN")
if SENTRY_DSN:
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=os.getenv("SENTRY_ENVIRONMENT", "development"),
        traces_sample_rate=float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "1.0")),
        profiles_sample_rate=float(os.getenv("SENTRY_PROFILES_SAMPLE_RATE", "1.0")),
        send_default_pii=os.getenv("SENTRY_SEND_DEFAULT_PII", "true").lower() == "true",
        # Performance monitoring
        enable_tracing=True,
        # Release tracking
        release=f"lawgent@{os.getenv('APP_VERSION', '1.0.0')}",
    )

# Configure logging
logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# ==================== Lifecycle Events ====================
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """
    Application lifecycle manager.
    
    Handles startup and shutdown events.
    """
    # Startup
    logger.info("=" * 60)
    logger.info("🏛️  LAWGENT - Enterprise Legal AI Platform")
    logger.info("=" * 60)
    logger.info(f"Environment: {settings.ENVIRONMENT}")
    logger.info(f"Deployment Mode: {settings.DEPLOYMENT_MODE.value}")
    logger.info(f"Debug: {settings.DEBUG}")
    
    # Initialize database connection
    try:
        async with engine.begin() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("✅ Database connection established")
    except Exception as e:
        logger.error(f"❌ Database connection failed: {e}")
        raise
    
    # Initialize AI Engine (if available)
    try:
        from app.ai.engine import get_ai_engine
        ai_engine = get_ai_engine()
        if await ai_engine.health_check():
            logger.info("✅ AI Engine initialized")
        else:
            logger.warning("⚠️  AI Engine not available - running in limited mode")
    except Exception as e:
        logger.warning(f"⚠️  AI Engine initialization skipped: {e}")
    
    # Initialize Vector Store (if available)
    try:
        from app.ai.vector_store import get_search_service
        search_service = get_search_service()
        if await search_service.health_check():
            logger.info("✅ Vector Store connected")
        else:
            logger.warning("⚠️  Vector Store not available")
    except Exception as e:
        logger.warning(f"⚠️  Vector Store initialization skipped: {e}")
    
    # Initialize CaseGuardian Telegram Bot (if configured)
    telegram_bot = None
    try:
        import os
        bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
        if bot_token:
            from app.caseguardian.telegram_bot import CaseGuardianBot
            telegram_bot = CaseGuardianBot(bot_token)
            # Start bot in background
            asyncio.create_task(telegram_bot.start())
            logger.info("✅ CaseGuardian Telegram Bot started")
        else:
            logger.info("ℹ️  Telegram Bot not configured (TELEGRAM_BOT_TOKEN not set)")
    except Exception as e:
        logger.warning(f"⚠️  Telegram Bot initialization skipped: {e}")
    
    # Initialize CaseGuardian Reminder Scheduler
    reminder_scheduler = None
    try:
        from app.caseguardian.reminder_service import ReminderScheduler
        from app.core.database import AsyncSessionLocal
        reminder_scheduler = ReminderScheduler(AsyncSessionLocal)
        asyncio.create_task(reminder_scheduler.start())
        logger.info("✅ CaseGuardian Reminder Scheduler started")
    except Exception as e:
        logger.warning(f"⚠️  Reminder Scheduler initialization skipped: {e}")
    
    logger.info("-" * 60)
    logger.info("🚀 Server ready at http://0.0.0.0:8000")
    logger.info("-" * 60)
    
    yield  # Application runs here
    
    # Shutdown
    logger.info("Shutting down LawGent...")
    
    # Close database connections
    await engine.dispose()
    logger.info("Database connections closed")
    
    logger.info("👋 LawGent shutdown complete")


# ==================== Application Factory ====================
def create_application() -> FastAPI:
    """
    Create and configure FastAPI application.
    
    Returns:
        Configured FastAPI instance
    """
    app = FastAPI(
        title="LawGent API",
        description="""
# LawGent - Enterprise Legal AI Platform

**The operating system for Indian law firms.**

## Features

### 🔒 Security First
- AES-256-GCM encryption at rest
- TLS 1.3 in transit
- TOTP-based MFA
- Blockchain-style audit logging
- ISO 27001 & SOC 2 Type II compliant

### 🤖 Self-Hosted AI
- Llama 3.1 405B for legal reasoning
- BGE embeddings for semantic search
- No data leaves your infrastructure
- Indian legal corpus integration

### 📚 Indian Legal Corpus
- Supreme Court & High Court judgments
- Bare Acts with section-level search
- Automated citation extraction
- Concept graph for legal reasoning

### ⚖️ Practice Management
- Case lifecycle tracking
- Document management with OCR
- Time & billing
- Court calendar integration

## Authentication

All endpoints require Bearer token authentication except:
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /health`

## Rate Limits

- Standard: 100 requests/minute
- AI Research: 20 requests/minute
- File Upload: 10 requests/minute
        """,
        version="1.0.0",
        docs_url="/docs" if settings.DEBUG else None,
        redoc_url="/redoc" if settings.DEBUG else None,
        openapi_url="/openapi.json" if settings.DEBUG else None,
        lifespan=lifespan
    )
    
    # ==================== Middleware ====================
    
    # CORS - Configure based on deployment mode
    if settings.DEPLOYMENT_MODE == DeploymentMode.SAAS:
        origins = [
            "https://lawgent.in",
            "https://app.lawgent.in",
            "https://api.lawgent.in"
        ]
    else:
        # On-premise allows configured origins
        origins = settings.CORS_ORIGINS
    
    if settings.DEBUG:
        origins = ["*"]  # Allow all in development
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-RateLimit-Remaining"]
    )
    
    # Gzip compression for responses
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    
    # Trusted hosts (security)
    if not settings.DEBUG:
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=["lawgent.in", "*.lawgent.in", "localhost"]
        )
    
    # ==================== Security Middleware ====================
    
    # Request validation (size limits, content type)
    app.add_middleware(RequestValidationMiddleware)
    
    # Comprehensive audit logging
    app.add_middleware(AuditLogMiddleware)
    
    # Rate limiting and JWT validation (for production)
    if not settings.DEBUG:
        app.add_middleware(SecurityMiddleware)
    
    # ==================== Custom Middleware ====================
    
    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        """Add unique request ID for tracing."""
        import uuid
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
    
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        """Log all requests for debugging and audit."""
        start_time = datetime.now(timezone.utc)
        
        # Skip logging for health checks
        if request.url.path == "/health":
            return await call_next(request)
        
        response = await call_next(request)
        
        duration = (datetime.now(timezone.utc) - start_time).total_seconds()
        
        logger.info(
            f"{request.method} {request.url.path} - "
            f"{response.status_code} - {duration:.3f}s"
        )
        
        return response
    
    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        """Add security headers to all responses."""
        response = await call_next(request)
        
        # Security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        
        if not settings.DEBUG:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
            response.headers["Content-Security-Policy"] = "default-src 'self'"
        
        return response
    
    # ==================== Exception Handlers ====================
    
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        """Handle uncaught exceptions."""
        logger.exception(f"Unhandled exception: {exc}")
        
        # Don't expose internal errors in production
        if settings.DEBUG:
            detail = str(exc)
        else:
            detail = "An internal error occurred. Please contact support."
        
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": detail,
                "request_id": getattr(request.state, "request_id", None)
            }
        )
    
    # ==================== Routes ====================
    
    # API v1
    app.include_router(api_router, prefix="/api/v1")
    
    # Health check endpoint
    @app.get("/health", tags=["Health"])
    async def health_check():
        """
        Health check endpoint.
        
        Returns status of all critical services.
        """
        health_status = {
            "status": "healthy",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": "1.0.0",
            "services": {}
        }
        
        # Database health
        try:
            async with AsyncSessionLocal() as session:
                await session.execute(text("SELECT 1"))
            health_status["services"]["database"] = "healthy"
        except Exception as e:
            health_status["services"]["database"] = f"unhealthy: {str(e)}"
            health_status["status"] = "degraded"
        
        # AI Engine health
        try:
            from app.ai.engine import get_ai_engine
            ai = get_ai_engine()
            if await ai.health_check():
                health_status["services"]["ai_engine"] = "healthy"
            else:
                health_status["services"]["ai_engine"] = "unavailable"
        except Exception:
            health_status["services"]["ai_engine"] = "unavailable"
        
        # Vector store health
        try:
            from app.ai.vector_store import get_search_service
            search = get_search_service()
            if await search.health_check():
                health_status["services"]["vector_store"] = "healthy"
            else:
                health_status["services"]["vector_store"] = "unavailable"
        except Exception:
            health_status["services"]["vector_store"] = "unavailable"
        
        return health_status
    
    # Root endpoint
    @app.get("/", tags=["Root"])
    async def root():
        """Root endpoint with API information."""
        return {
            "name": "LawGent API",
            "version": "1.0.0",
            "description": "Enterprise Legal AI Platform for Indian Law Firms",
            "documentation": "/docs" if settings.DEBUG else "Contact administrator",
            "health": "/health"
        }
    
    # Sentry debug endpoint (only in development)
    if os.getenv("ENABLE_SENTRY_DEBUG", "false").lower() == "true":
        @app.get("/sentry-debug", tags=["Debug"])
        async def trigger_error():
            """
            Sentry debug endpoint to verify error tracking.
            
            WARNING: Only enabled in development mode.
            """
            division_by_zero = 1 / 0
            return {"status": "This should never be reached"}
    
    return app


# ==================== Create Application ====================
app = create_application()


# ==================== Development Server ====================
if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        workers=1 if settings.DEBUG else 4,
        log_level="debug" if settings.DEBUG else "info"
    )
