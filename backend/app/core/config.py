"""
Enterprise Configuration Management
===================================

Secure configuration with environment-based settings.
Supports multi-deployment modes: SaaS, Private Cloud, On-Premise, Hybrid.
"""

from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DeploymentMode(str, Enum):
    """Deployment modes for enterprise flexibility."""
    SAAS = "saas"  # Multi-tenant cloud
    PRIVATE_CLOUD = "private_cloud"  # Dedicated infrastructure
    ON_PREMISE = "on_premise"  # Behind client firewall
    HYBRID = "hybrid"  # Sensitive data on-prem, processing in cloud


class AIProvider(str, Enum):
    """AI provider configuration - Self-hosted by default."""
    SELF_HOSTED_LLAMA = "self_hosted_llama"
    SELF_HOSTED_MISTRAL = "self_hosted_mistral"
    VLLM = "vllm"
    OLLAMA = "ollama"


class VectorDBProvider(str, Enum):
    """Vector database options - All self-hosted."""
    WEAVIATE = "weaviate"
    QDRANT = "qdrant"
    CHROMADB = "chromadb"
    PGVECTOR = "pgvector"


class Settings(BaseSettings):
    """
    Enterprise Configuration Settings
    
    All sensitive values loaded from environment variables.
    Zero hardcoded secrets - production grade.
    """
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # ==================== Application Core ====================
    APP_NAME: str = "LawGent Enterprise"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = Field(default="production", description="development|staging|production")
    
    # Deployment Configuration
    DEPLOYMENT_MODE: DeploymentMode = DeploymentMode.PRIVATE_CLOUD
    REGION: str = "ap-south-1"  # India (Mumbai) - Data sovereignty
    
    # ==================== Security - Military Grade ====================
    SECRET_KEY: SecretStr = Field(..., description="Main application secret")
    ENCRYPTION_KEY: SecretStr = Field(..., description="AES-256 encryption key")
    JWT_SECRET_KEY: SecretStr = Field(..., description="JWT signing key")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15  # Short-lived for security
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Session Security
    SESSION_TIMEOUT_MINUTES: int = 15
    MAX_LOGIN_ATTEMPTS: int = 5
    LOCKOUT_DURATION_MINUTES: int = 30
    MFA_REQUIRED: bool = True
    IP_WHITELIST_ENABLED: bool = True
    DEVICE_FINGERPRINTING: bool = True
    
    # ==================== Database Configuration ====================
    # Primary PostgreSQL (Encrypted at rest)
    DATABASE_HOST: str = "localhost"
    DATABASE_PORT: int = 5432
    DATABASE_NAME: str = "lawgent_enterprise"
    DATABASE_USER: str = "lawgent_admin"
    DATABASE_PASSWORD: SecretStr = Field(..., description="Database password")
    DATABASE_SSL_MODE: str = "require"  # Always SSL in production
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    
    @property
    def DATABASE_URL(self) -> str:
        """Construct secure database URL."""
        password = self.DATABASE_PASSWORD.get_secret_value()
        return (
            f"postgresql+asyncpg://{self.DATABASE_USER}:{password}"
            f"@{self.DATABASE_HOST}:{self.DATABASE_PORT}/{self.DATABASE_NAME}"
            f"?ssl={self.DATABASE_SSL_MODE}"
        )
    
    @property
    def DATABASE_URL_SYNC(self) -> str:
        """Synchronous database URL for migrations."""
        password = self.DATABASE_PASSWORD.get_secret_value()
        return (
            f"postgresql://{self.DATABASE_USER}:{password}"
            f"@{self.DATABASE_HOST}:{self.DATABASE_PORT}/{self.DATABASE_NAME}"
            f"?sslmode={self.DATABASE_SSL_MODE}"
        )
    
    # ==================== Vector Database (Self-Hosted) ====================
    VECTOR_DB_PROVIDER: VectorDBProvider = VectorDBProvider.WEAVIATE
    
    # Weaviate Enterprise (Self-Hosted)
    WEAVIATE_HOST: str = "localhost"
    WEAVIATE_PORT: int = 8080
    WEAVIATE_GRPC_PORT: int = 50051
    WEAVIATE_API_KEY: Optional[SecretStr] = None
    
    @property
    def WEAVIATE_URL(self) -> str:
        return f"http://{self.WEAVIATE_HOST}:{self.WEAVIATE_PORT}"
    
    # Qdrant (Alternative)
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333
    QDRANT_API_KEY: Optional[SecretStr] = None
    
    # ==================== AI Configuration (Self-Hosted) ====================
    AI_PROVIDER: AIProvider = AIProvider.SELF_HOSTED_LLAMA
    
    # Self-Hosted Llama 3.1 Configuration
    LLAMA_MODEL_PATH: str = "/models/llama-3.1-405b-instruct-awq"
    LLAMA_MODEL_NAME: str = "meta-llama/Llama-3.1-405B-Instruct"
    LLAMA_QUANTIZATION: str = "awq"  # 4-bit quantization for 405B
    LLAMA_CONTEXT_LENGTH: int = 128000
    LLAMA_MAX_NEW_TOKENS: int = 4096
    LLAMA_TEMPERATURE: float = 0.1  # Low for accuracy
    LLAMA_TOP_P: float = 0.9
    
    # vLLM Server Configuration
    VLLM_HOST: str = "localhost"
    VLLM_PORT: int = 8000
    VLLM_TENSOR_PARALLEL_SIZE: int = 8  # 8 GPUs for 405B
    VLLM_GPU_MEMORY_UTILIZATION: float = 0.9
    
    @property
    def VLLM_API_URL(self) -> str:
        return f"http://{self.VLLM_HOST}:{self.VLLM_PORT}/v1"
    
    # Ollama (Development/Smaller deployments)
    OLLAMA_HOST: str = "localhost"
    OLLAMA_PORT: int = 11434
    OLLAMA_MODEL: str = "gemma2:2b"
    
    @property
    def OLLAMA_API_URL(self) -> str:
        return f"http://{self.OLLAMA_HOST}:{self.OLLAMA_PORT}"
    
    # Embedding Model (Self-Hosted)
    EMBEDDING_MODEL_NAME: str = "BAAI/bge-large-en-v1.5"
    EMBEDDING_MODEL_PATH: str = "/models/bge-large-en-v1.5"
    EMBEDDING_DIMENSION: int = 1024
    EMBEDDING_BATCH_SIZE: int = 32
    
    # Fine-Tuned Models (Domain-Specific)
    CONTRACT_REVIEW_MODEL: str = "/models/lawgent-contract-review-v1"
    CASE_PREDICTION_MODEL: str = "/models/lawgent-case-prediction-v1"
    LEGAL_RESEARCH_MODEL: str = "/models/lawgent-research-v1"
    DRAFTING_MODEL: str = "/models/lawgent-drafting-v1"
    
    # ==================== Redis Cache ====================
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: Optional[SecretStr] = None
    REDIS_DB: int = 0
    REDIS_SSL: bool = True
    
    @property
    def REDIS_URL(self) -> str:
        password = ""
        if self.REDIS_PASSWORD:
            password = f":{self.REDIS_PASSWORD.get_secret_value()}@"
        protocol = "rediss" if self.REDIS_SSL else "redis"
        return f"{protocol}://{password}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
    
    # ==================== Document Storage ====================
    # Primary storage - Self-hosted MinIO or cloud with encryption
    STORAGE_PROVIDER: str = "minio"  # minio|s3|gcs|azure
    
    # MinIO (Self-Hosted S3-Compatible)
    MINIO_HOST: str = "localhost"
    MINIO_PORT: int = 9000
    MINIO_ACCESS_KEY: SecretStr = Field(default=SecretStr(""))
    MINIO_SECRET_KEY: SecretStr = Field(default=SecretStr(""))
    MINIO_BUCKET_DOCUMENTS: str = "lawgent-documents"
    MINIO_BUCKET_VECTORS: str = "lawgent-vectors"
    MINIO_USE_SSL: bool = True
    
    # AWS S3 (Alternative for Private Cloud)
    AWS_ACCESS_KEY_ID: Optional[SecretStr] = None
    AWS_SECRET_ACCESS_KEY: Optional[SecretStr] = None
    AWS_S3_BUCKET: str = "lawgent-enterprise"
    AWS_S3_REGION: str = "ap-south-1"  # India
    
    # ==================== OCR Configuration ====================
    TESSERACT_PATH: str = "/usr/bin/tesseract"
    TESSERACT_LANG: str = "eng+hin+mar+tam+tel+ben"  # Multi-language Indian
    TESSERACT_DPI: int = 300
    OCR_CONFIDENCE_THRESHOLD: float = 0.85
    
    # ==================== External Integrations (Licensed APIs) ====================
    # Manupatra API (Premium Legal Database)
    MANUPATRA_API_KEY: Optional[SecretStr] = None
    MANUPATRA_API_URL: str = "https://api.manupatra.com/v2"
    
    # SCC Online API
    SCC_ONLINE_API_KEY: Optional[SecretStr] = None
    SCC_ONLINE_API_URL: str = "https://api.scconline.com/v1"
    
    # Indian Kanoon (Public API)
    INDIAN_KANOON_API_KEY: Optional[SecretStr] = None
    
    # E-Court Services
    ECOURT_API_URL: str = "https://services.ecourts.gov.in/api"
    DELHI_HC_EFILING_URL: str = "https://efiling.dhc.gov.in/api"
    NCLT_EFILING_URL: str = "https://efiling.nclt.gov.in/api"
    
    # ==================== Audit & Compliance ====================
    AUDIT_LOG_ENABLED: bool = True
    AUDIT_LOG_BLOCKCHAIN: bool = True  # Immutable logs
    AUDIT_RETENTION_YEARS: int = 7  # Legal requirement
    
    # Compliance Frameworks
    ISO_27001_COMPLIANT: bool = True
    SOC2_COMPLIANT: bool = True
    DPDP_ACT_COMPLIANT: bool = True  # India's Data Protection Act 2023
    
    # ==================== Rate Limiting ====================
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 100
    RATE_LIMIT_BURST: int = 20
    
    # ==================== CORS & API ====================
    API_V1_PREFIX: str = "/api/v1"
    ALLOWED_HOSTS: list[str] = ["*"]
    CORS_ORIGINS: list[str] = [
        "https://app.lawgent.in",
        "https://portal.lawgent.in"
    ]
    
    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        """Parse CORS_ORIGINS from JSON string or return as-is if already a list."""
        if isinstance(v, str):
            import json
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                # If it's a comma-separated string
                return [origin.strip() for origin in v.split(",")]
        return v
    
    # ==================== Monitoring ====================
    SENTRY_DSN: Optional[str] = None
    PROMETHEUS_ENABLED: bool = True
    PROMETHEUS_PORT: int = 9090
    
    # OpenTelemetry
    OTEL_ENABLED: bool = True
    OTEL_EXPORTER_OTLP_ENDPOINT: str = "http://localhost:4317"
    
    # ==================== Celery Task Queue ====================
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"
    
    # ==================== CaseGuardian Integration ====================
    # Telegram Bot Configuration
    TELEGRAM_BOT_TOKEN: Optional[str] = None
    TELEGRAM_CHAT_ID: Optional[str] = None
    TELEGRAM_BOT_NAME: str = "LawGentBot"
    
    # Google OAuth Configuration (Gmail + Calendar)
    GOOGLE_CLIENT_ID: Optional[str] = None
    GOOGLE_CLIENT_SECRET: Optional[SecretStr] = None
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/caseguardian/google/callback"
    GOOGLE_REFRESH_TOKEN: Optional[SecretStr] = None
    
    # Email Configuration
    EMAIL_FROM: str = "noreply@lawgent.in"
    EMAIL_FROM_NAME: str = "LawGent CaseGuardian"
    
    @field_validator("ENVIRONMENT")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        allowed = ["development", "staging", "production"]
        if v not in allowed:
            raise ValueError(f"Environment must be one of: {allowed}")
        return v


class DevelopmentSettings(Settings):
    """Development environment overrides."""
    DEBUG: bool = True
    ENVIRONMENT: str = "development"
    MFA_REQUIRED: bool = False
    IP_WHITELIST_ENABLED: bool = False
    DATABASE_SSL_MODE: str = "disable"
    REDIS_SSL: bool = False
    MINIO_USE_SSL: bool = False
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000"
    ]


class StagingSettings(Settings):
    """Staging environment settings."""
    ENVIRONMENT: str = "staging"
    DEBUG: bool = False


class ProductionSettings(Settings):
    """Production environment - Maximum security."""
    ENVIRONMENT: str = "production"
    DEBUG: bool = False
    MFA_REQUIRED: bool = True
    IP_WHITELIST_ENABLED: bool = True
    AUDIT_LOG_BLOCKCHAIN: bool = True


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance based on environment.
    
    Uses LRU cache to ensure single instance across application.
    """
    import os
    env = os.getenv("ENVIRONMENT", "production")
    
    settings_map = {
        "development": DevelopmentSettings,
        "staging": StagingSettings,
        "production": ProductionSettings
    }
    
    settings_class = settings_map.get(env, ProductionSettings)
    return settings_class()


# Export singleton
settings = get_settings()
