"""FastAPI application: JSON API under /api, plot folders under /static."""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect

from backend.api import alerts, artifacts, docs_api, incidents, maps, models_api, overview, reference, trends, watch_zones
from backend.constants import ROOT
from backend.database.connection import db_file, get_engine

STATIC_MOUNTS = {
    "/static/cleaning": ROOT / "reports" / "figures",
    "/static/spatial": ROOT / "spatiotemporal_outputs" / "plots",
    "/static/model": ROOT / "crime_classification_outputs" / "plots",
}
CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]


def ensure_db() -> None:
    """Seed the database when its file (or the incidents table) is missing."""
    path = db_file()
    missing = (path is not None and not path.exists()) or not inspect(get_engine()).has_table("incidents")
    if missing:
        from backend.database.seed import seed_all

        seed_all()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Make sure the database exists before serving."""
    ensure_db()
    yield


def create_app() -> FastAPI:
    """Build the FastAPI app."""
    app = FastAPI(title="Telangana crime early-warning API", version="1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"],
    )
    for module in (overview, reference, incidents, maps, trends, alerts, watch_zones, models_api, artifacts, docs_api):
        app.include_router(module.router, prefix="/api")
    for prefix, folder in STATIC_MOUNTS.items():
        if folder.is_dir():
            app.mount(prefix, StaticFiles(directory=folder), name=prefix.rsplit("/", 1)[-1])
    return app


app = create_app()
