"""Minimal health endpoint for the bootstrap application."""

from fastapi import FastAPI

from orkg_system import __version__

app = FastAPI(
    title="ORKG Agentic System",
    version=__version__,
    description="Read-only bootstrap API; productive workflows are not enabled.",
)


@app.get("/healthz", tags=["operations"])
async def healthz() -> dict[str, str]:
    """Return non-sensitive process health information."""

    return {"status": "ok", "version": __version__, "mode": "bootstrap-read-only"}
