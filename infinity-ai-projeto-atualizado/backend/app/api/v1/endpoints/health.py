from fastapi import APIRouter

from app.core.config import settings

router = APIRouter()


@router.get("/health")
def health_check():
    return {
        "status": "online",
        "application": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "ai_provider": settings.active_provider,
    }
