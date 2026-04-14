#!/usr/bin/env python
"""
Initialize the database by creating all tables.
"""
import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import Base, engine
from app.models import users, documents
from app.core import audit  # Import audit models

async def init_db():
    """Create all database tables."""
    print("Creating database tables...")
    
    async with engine.begin() as conn:
        # Create all tables
        await conn.run_sync(Base.metadata.create_all)
    
    print("✅ Database tables created successfully!")
    
    # Close the engine
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(init_db())
