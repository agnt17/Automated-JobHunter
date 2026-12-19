from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import AppSettings, get_settings
from app.db.session import get_db

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[AppSettings, Depends(get_settings)],
) -> dict[str, object]:
    """Check API liveness and database connectivity."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Database health check failed")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {
            "status": "error",
            "database": "error",
            "dry_run": settings.dry_run,
            "kill_switch": settings.kill_switch,
        }

    return {
        "status": "ok",
        "database": "ok",
        "dry_run": settings.dry_run,
        "kill_switch": settings.kill_switch,
    }
