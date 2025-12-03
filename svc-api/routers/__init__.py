"""
API Routers Package
"""
from .rules import router as rules_router
from .auth import router as auth_router
from .metadata import router as metadata_router
from .scans import router as scans_router
from .actions import router as actions_router
from .analytics import router as analytics_router
from .stores import router as stores_router

__all__ = [
    'rules_router',
    'auth_router',
    'metadata_router',
    'scans_router',
    'actions_router',
    'analytics_router',
    'stores_router'
]
