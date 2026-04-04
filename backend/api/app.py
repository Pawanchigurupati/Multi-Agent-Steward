"""FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes import auth, changes, crews, health, incidents, tenants, ws


def create_app() -> FastAPI:
    app = FastAPI(
        title="Multi-Agent-Steward",
        description="Autonomous multi-agent platform for continuous software stewardship",
        version="0.1.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000"],  # Next.js dev
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Routes
    app.include_router(health.router)
    app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
    app.include_router(tenants.router, prefix="/api/v1/tenants", tags=["tenants"])
    app.include_router(incidents.router, prefix="/api/v1", tags=["incidents"])
    app.include_router(changes.router, prefix="/api/v1", tags=["changes"])
    app.include_router(crews.router, prefix="/api/v1/crews", tags=["crews"])
    app.include_router(ws.router, tags=["websocket"])

    return app


app = create_app()
