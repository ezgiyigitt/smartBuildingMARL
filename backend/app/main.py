from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.api.routes import datasets, episode, health, product, reports
from app.core.logging import configure_logging

configure_logging()

app = FastAPI(
    title="Occupant-Aware Safe MARL Research API",
    description=(
        "Simulation-only research backend. Thermal models and CityLearn experiments "
        "are not claimed complete until their phases produce artifacts on disk."
    ),
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(datasets.router)
app.include_router(reports.router)
app.include_router(product.router)
app.include_router(episode.router)


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    page = Path(__file__).resolve().parent / "static" / "index.html"
    return FileResponse(page, media_type="text/html", headers={"Cache-Control": "no-store"})
