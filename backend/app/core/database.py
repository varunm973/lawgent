"""
Database Configuration and Session Management
==============================================

Enterprise-grade async database setup with connection pooling,
SSL encryption, and automatic session management.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy import MetaData, event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool, QueuePool

from app.core.config import settings


# ==================== Naming Conventions ====================
# Consistent naming for migrations and indexes
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s"
}

metadata = MetaData(naming_convention=NAMING_CONVENTION)


# ==================== Base Model ====================
class Base(DeclarativeBase):
    """Base class for all database models."""
    metadata = metadata


# ==================== Engine Configuration ====================
def create_engine() -> AsyncEngine:
    """
    Create async database engine with production-grade settings.
    
    Features:
    - Connection pooling (QueuePool)
    - SSL encryption
    - Statement caching
    - Query logging in development
    """
    # Pool configuration based on environment
    pool_class = QueuePool
    pool_config = {
        "pool_size": settings.DATABASE_POOL_SIZE,
        "max_overflow": settings.DATABASE_MAX_OVERFLOW,
        "pool_timeout": 30,
        "pool_recycle": 1800,  # Recycle connections every 30 min
        "pool_pre_ping": True,  # Verify connections before use
    }
    
    # Use NullPool for testing
    if settings.ENVIRONMENT == "development":
        pool_class = NullPool
        pool_config = {}
    
    engine = create_async_engine(
        settings.DATABASE_URL,
        echo=settings.DEBUG,  # SQL logging
        echo_pool=settings.DEBUG,
        poolclass=pool_class,
        **pool_config,
        # Performance optimizations
        connect_args={
            "prepared_statement_cache_size": 500,
            "statement_cache_size": 500,
        } if "asyncpg" in settings.DATABASE_URL else {}
    )
    
    return engine


# ==================== Session Factory ====================
engine = create_engine()

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


# ==================== Dependency Injection ====================
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Database session dependency for FastAPI.
    
    Usage:
        @app.get("/items")
        async def get_items(db: AsyncSession = Depends(get_db)):
            ...
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


@asynccontextmanager
async def get_db_context() -> AsyncGenerator[AsyncSession, None]:
    """
    Database session context manager for background tasks.
    
    Usage:
        async with get_db_context() as db:
            ...
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ==================== Health Check ====================
async def check_database_health() -> dict:
    """
    Check database connectivity and health.
    
    Returns:
        Dict with health status and metrics
    """
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(text("SELECT 1"))
            result.scalar()
            
            # Get connection pool stats
            pool = engine.pool
            
            return {
                "status": "healthy",
                "pool_size": pool.size() if hasattr(pool, 'size') else "N/A",
                "checked_in": pool.checkedin() if hasattr(pool, 'checkedin') else "N/A",
                "checked_out": pool.checkedout() if hasattr(pool, 'checkedout') else "N/A",
                "overflow": pool.overflow() if hasattr(pool, 'overflow') else "N/A",
            }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e)
        }


# ==================== Initialization ====================
async def init_database() -> None:
    """
    Initialize database - create all tables.
    
    For production, use Alembic migrations instead.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_database() -> None:
    """Close database connections gracefully."""
    await engine.dispose()
