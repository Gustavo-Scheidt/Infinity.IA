from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import update

from app.api.v1.router import api_router
from app.core.config import settings
from app.db.models import Version
from app.db.session import SessionLocal, init_db


def _recover_interrupted_jobs() -> None:
    """Marca versões interrompidas por reinício como failed e remove ZIPs temporários órfãos."""
    with SessionLocal() as db:
        db.execute(
            update(Version)
            .where(Version.status.in_(("uploaded", "extracting", "analyzing")))
            .values(status="failed", error="Análise interrompida por reinício do servidor.")
        )
        db.commit()
    if settings.STORAGE_DIR.exists():
        for orphan in settings.STORAGE_DIR.glob("tmp*.zip"):
            orphan.unlink(missing_ok=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    _recover_interrupted_jobs()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered Software Evolution Platform",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router, prefix=settings.API_V1_PREFIX)
