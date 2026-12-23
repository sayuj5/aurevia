from contextlib import asynccontextmanager
import logging

from fastapi import Depends, FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api import admin, alerts, assessment, auth, cases, chat, followups, journal, notes, patient, users
from app.api.websocket import router as websocket_router
from app.cache.redis_client import redis_manager
from app.core.config import settings
from app.db.database import get_db
from app.middleware.error_handler import register_exception_handlers
from app.middleware.logging import RequestLoggingMiddleware

logging.basicConfig(
    level=logging.INFO if (not settings.debug or settings.is_production) else logging.DEBUG
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await redis_manager.connect()
    yield
    await redis_manager.disconnect()


app = FastAPI(
    title=f"{settings.app_name} API",
    description="Backend API for the Aurevia mental health app.",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(websocket_router, prefix="/api/v1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.add_middleware(RequestLoggingMiddleware)
register_exception_handlers(app)

# --- Routes ---
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(journal.router)
app.include_router(chat.router)
app.include_router(assessment.router)
app.include_router(cases.router)
app.include_router(patient.router)
app.include_router(alerts.router)
app.include_router(followups.router)
app.include_router(notes.router)
app.include_router(admin.router)


@app.get("/health", tags=["health"])
def health_check():
    return {"status": "ok", "app": settings.app_name, "environment": settings.environment}


@app.get("/ready", tags=["health"])
def readiness_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "not_ready", "database": "unavailable"},
        )

    redis_status = (
        "connected"
        if redis_manager.is_connected
        else ("unavailable" if redis_manager.is_configured else "disabled")
    )
    return {
        "status": "ready",
        "database": "connected",
        "redis": redis_status,
        "environment": settings.environment,
    }
