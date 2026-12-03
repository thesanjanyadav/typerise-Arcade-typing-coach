"""TypeRise FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.auth import require_admin_user, router as auth_router
from app.database import Base, SessionLocal, engine
from app.models import User
from app.routers.admin import router as admin_router
from app.routers.payments import router as payments_router
from app.routers.store import router as store_router
from app.routers.typing import router as typing_router
from app.seed import seed_initial_data

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
INDEX_HTML = STATIC_DIR / "index.html"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ensure tables exist and default passages/products are seeded on startup."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="TypeRise",
    description="Arcade-meets-SaaS typing coach with Pro coins, merch store, and manual UPI Pro.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth_router)
app.include_router(typing_router)
app.include_router(store_router)
app.include_router(payments_router)
app.include_router(admin_router)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Liveness check endpoint."""
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
@app.get("/history", include_in_schema=False)
@app.get("/store", include_in_schema=False)
@app.get("/gopro", include_in_schema=False)
def serve_spa() -> FileResponse:
    """Serve the TypeRise single-page application."""
    return FileResponse(str(INDEX_HTML))


@app.get("/admin", include_in_schema=False)
def serve_admin_spa(_admin: User = Depends(require_admin_user)) -> FileResponse:
    """Enforce admin authorization on /admin and serve the SPA."""
    return FileResponse(str(INDEX_HTML))
