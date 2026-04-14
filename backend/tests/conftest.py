"""
Test configuration and fixtures
"""
import os
import pytest
import asyncio
from typing import AsyncGenerator

# Set test environment
os.environ["ENVIRONMENT"] = "test"
os.environ["DEBUG"] = "true"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_lawgent.db"
os.environ["SECRET_KEY"] = "test-secret-key-for-testing-only-12345"


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def anyio_backend():
    return "asyncio"
