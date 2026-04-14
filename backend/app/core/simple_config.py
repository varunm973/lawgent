"""
Simplified Configuration for Testing
=====================================
"""

import os
from pathlib import Path
from typing import Optional, List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from enum import Enum


class DeploymentMode(str, Enum):
    SAAS = "saas"
    ON_PREMISE = "on_premise"


class AIProvider(str, Enum):
    OLLAMA = "ollama"
    VLLM = "vllm"


class TestSettings(BaseSettings):
    """Simple test configuration."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # Application
    APP_NAME: str = "LawGent"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"
    DEPLOYMENT_MODE: DeploymentMode = DeploymentMode.ON_PREMISE
    
    # Security
    SECRET_KEY: str = "test-secret-key-for-development-only-12345678901234567890"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # Database - SQLite for testing
    DATABASE_URL: str = "sqlite+aiosqlite:///./test_lawgent.db"
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 10
    
    # AI
    AI_PROVIDER: AIProvider = AIProvider.OLLAMA
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.1:8b"
    VLLM_API_URL: str = "http://localhost:8000/v1"
    LLAMA_MODEL_NAME: str = "llama3.1"
    
    # Vector Store
    WEAVIATE_URL: str = "http://localhost:8080"
    
    # Storage
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE: int = 100 * 1024 * 1024  # 100MB
    
    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]


# Create singleton
settings = TestSettings()
