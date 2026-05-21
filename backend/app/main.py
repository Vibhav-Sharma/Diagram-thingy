"""
FastAPI application entry point.

Configures:
- CORS middleware
- Lifespan (startup/shutdown hooks)
- API routers
- Static file serving
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.core.logging import setup_logging
from app.db.session import init_db, close_db
from app.api.routes import health, upload, schemas, jobs


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown hooks."""
    settings = get_settings()
    setup_logging(settings.log_level)

    # Ensure upload/results directories exist
    settings.upload_path
    settings.results_path

    # Initialize database tables
    await init_db()

    yield

    # Shutdown
    await close_db()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        description=(
            "AI-powered handwritten biology diagram evaluation system. "
            "Evaluates student-drawn human heart diagrams with "
            "weighted partial scoring and explainable feedback."
        ),
        version="0.1.0",
        lifespan=lifespan,
    )

    # --- CORS ---
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",  # Vite dev server
            "http://localhost:3000",
            "http://127.0.0.1:5173",
            "http://127.0.0.1:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # --- Routes ---
    app.include_router(
        health.router,
        prefix="/api/v1",
        tags=["Health"],
    )
    app.include_router(
        upload.router,
        prefix="/api/v1",
        tags=["Evaluation"],
    )
    app.include_router(
        jobs.router,
        prefix="/api/v1",
        tags=["Jobs"],
    )
    app.include_router(
        schemas.router,
        prefix="/api/v1",
        tags=["Schemas"],
    )

    return app


# Application instance used by uvicorn
app = create_app()
