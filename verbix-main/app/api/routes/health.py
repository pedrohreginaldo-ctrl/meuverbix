"""Health check endpoint."""

from fastapi import APIRouter

from app.config import settings

router = APIRouter()


@router.get("/health")
async def health():
    """Health check endpoint returning app status."""
    payload = {
        "ok": True,
        "version": settings.app_version,
        "db": str(settings.db_path),
    }
    return payload
