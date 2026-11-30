from fastapi import APIRouter

from app.api.v1.endpoints import health, projects, suggestions, versions

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(projects.router, tags=["Projects"])
api_router.include_router(versions.router, tags=["Versions"])
api_router.include_router(suggestions.router, tags=["Suggestions"])
