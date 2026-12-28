"""ClinData Shield FastAPI application."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import ai, audit, clinical, dashboard, datasets, health, pipeline, quality, reports
from app.bootstrap import bootstrap_runtime
from app.config import get_settings
from app.database.base import init_db

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    settings.data_dir
    init_db()
    bootstrap_runtime()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    origins = settings.cors_origin_list
    allow_all = "*" in origins

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Secure. Validate. Analyse. Trust. — Mini Clinical Data Platform",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if allow_all else origins,
        allow_credentials=not allow_all,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(datasets.router)
    app.include_router(pipeline.router)
    app.include_router(quality.router)
    app.include_router(clinical.router)
    app.include_router(ai.router)
    app.include_router(audit.router)
    app.include_router(reports.router)
    app.include_router(dashboard.router)
    return app


app = create_app()
