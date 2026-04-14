"""
Database Migration Script for LawGent
Creates all tables for the case-centric legal AI system
Supports both PostgreSQL and MySQL
"""

import asyncio
import os
import sys
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base

# Import all models to register them with Base
from app.models.users import User, AuditLog
from app.models.documents import Document, DocumentEmbedding, Collection
from app.models.cases import (
    CaseChat, ChatMessage, CaseDocument, CaseActivity,
    LegalStatute, LegalJudgment
)


async def create_tables():
    """Create all database tables"""
    print("=" * 60)
    print("LawGent Database Migration")
    print("=" * 60)
    print(f"Database URL: {settings.DATABASE_URL[:50]}...")
    print(f"Timestamp: {datetime.utcnow().isoformat()}")
    print("-" * 60)
    
    # Create engine
    engine = create_async_engine(
        settings.DATABASE_URL,
        echo=True,
        future=True
    )
    
    try:
        # Test connection
        async with engine.begin() as conn:
            result = await conn.execute(text("SELECT 1"))
            print("✅ Database connection successful")
        
        # Create all tables
        async with engine.begin() as conn:
            print("\n📝 Creating tables...")
            await conn.run_sync(Base.metadata.create_all)
            print("✅ All tables created successfully!")
        
        # List created tables
        async with engine.begin() as conn:
            # PostgreSQL
            if "postgresql" in str(settings.DATABASE_URL):
                result = await conn.execute(text("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public'
                    ORDER BY table_name
                """))
            # MySQL
            else:
                result = await conn.execute(text("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = DATABASE()
                    ORDER BY table_name
                """))
            
            tables = [row[0] for row in result.fetchall()]
            
            print("\n📋 Created Tables:")
            for table in tables:
                print(f"   ✓ {table}")
        
        # Create indexes
        print("\n📑 Creating indexes...")
        async with engine.begin() as conn:
            indexes = [
                # Case chats indexes
                "CREATE INDEX IF NOT EXISTS idx_case_chats_user_id ON case_chats(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_case_chats_status ON case_chats(status)",
                "CREATE INDEX IF NOT EXISTS idx_case_chats_case_type ON case_chats(case_type)",
                "CREATE INDEX IF NOT EXISTS idx_case_chats_created_at ON case_chats(created_at DESC)",
                
                # Chat messages indexes
                "CREATE INDEX IF NOT EXISTS idx_chat_messages_case_id ON chat_messages(case_id)",
                "CREATE INDEX IF NOT EXISTS idx_chat_messages_created_at ON chat_messages(created_at DESC)",
                
                # Case documents indexes
                "CREATE INDEX IF NOT EXISTS idx_case_documents_case_id ON case_documents(case_id)",
                "CREATE INDEX IF NOT EXISTS idx_case_documents_status ON case_documents(processing_status)",
                
                # Case activities indexes
                "CREATE INDEX IF NOT EXISTS idx_case_activities_case_id ON case_activities(case_id)",
                "CREATE INDEX IF NOT EXISTS idx_case_activities_created_at ON case_activities(created_at DESC)",
                
                # Audit logs indexes
                "CREATE INDEX IF NOT EXISTS idx_audit_logs_user_id ON audit_logs(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_audit_logs_action ON audit_logs(action)",
                "CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON audit_logs(created_at DESC)",
            ]
            
            for idx in indexes:
                try:
                    await conn.execute(text(idx))
                    print(f"   ✓ {idx.split(' ')[5] if 'INDEX' in idx else 'Index'}")
                except Exception as e:
                    print(f"   ⚠ Index may already exist: {str(e)[:50]}")
        
        print("\n" + "=" * 60)
        print("✅ Migration completed successfully!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ Migration failed: {e}")
        raise
    finally:
        await engine.dispose()


async def drop_tables():
    """Drop all tables (dangerous - use with caution!)"""
    print("⚠️  WARNING: This will drop all tables!")
    confirm = input("Type 'DROP ALL' to confirm: ")
    
    if confirm != "DROP ALL":
        print("Aborted.")
        return
    
    engine = create_async_engine(settings.DATABASE_URL, echo=True)
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    print("All tables dropped.")
    await engine.dispose()


async def seed_initial_data():
    """Seed initial data for testing"""
    from app.core.database import AsyncSessionLocal
    from app.models.users import User
    from app.middleware.security import hash_password
    
    print("\n🌱 Seeding initial data...")
    
    engine = create_async_engine(settings.DATABASE_URL)
    AsyncSession = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with AsyncSession() as session:
        # Check if admin user exists
        result = await session.execute(
            text("SELECT id FROM users WHERE email = :email"),
            {"email": "admin@lawgent.in"}
        )
        if result.fetchone():
            print("   ⚠ Admin user already exists")
            return
        
        # Create admin user
        admin = User(
            email="admin@lawgent.in",
            hashed_password=hash_password("admin123"),  # Change in production!
            full_name="LawGent Admin",
            is_active=True,
            is_superuser=True,
            is_verified=True
        )
        session.add(admin)
        
        # Create demo lawyer user
        demo_lawyer = User(
            email="lawyer@example.com",
            hashed_password=hash_password("lawyer123"),  # Change in production!
            full_name="Demo Lawyer",
            is_active=True,
            is_verified=True
        )
        session.add(demo_lawyer)
        
        await session.commit()
        print("   ✓ Admin user created (admin@lawgent.in / admin123)")
        print("   ✓ Demo lawyer created (lawyer@example.com / lawyer123)")
    
    await engine.dispose()


async def run_migration():
    """Run full migration"""
    await create_tables()
    
    seed = input("\nSeed initial data? (y/n): ").lower()
    if seed == 'y':
        await seed_initial_data()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="LawGent Database Migration")
    parser.add_argument("--create", action="store_true", help="Create all tables")
    parser.add_argument("--drop", action="store_true", help="Drop all tables (dangerous!)")
    parser.add_argument("--seed", action="store_true", help="Seed initial data")
    parser.add_argument("--full", action="store_true", help="Full migration with seeding")
    
    args = parser.parse_args()
    
    if args.drop:
        asyncio.run(drop_tables())
    elif args.seed:
        asyncio.run(seed_initial_data())
    elif args.create:
        asyncio.run(create_tables())
    elif args.full:
        asyncio.run(run_migration())
    else:
        # Default: create tables
        asyncio.run(run_migration())
