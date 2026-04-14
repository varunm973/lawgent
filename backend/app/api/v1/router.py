"""
API v1 Router
=============

Aggregates all API endpoints for version 1.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import auth, ai, documents, case_chats

# Import CaseGuardian API if available
try:
    from app.caseguardian.api import router as caseguardian_router
    HAS_CASEGUARDIAN = True
except ImportError:
    HAS_CASEGUARDIAN = False
    caseguardian_router = None

api_router = APIRouter()

# Include all endpoint routers
api_router.include_router(auth.router)
api_router.include_router(ai.router)
api_router.include_router(documents.router)
api_router.include_router(case_chats.router)

# Include CaseGuardian routes if available
if HAS_CASEGUARDIAN and caseguardian_router:
    api_router.include_router(caseguardian_router)
