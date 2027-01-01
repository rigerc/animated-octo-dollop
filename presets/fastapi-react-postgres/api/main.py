"""FastAPI entrypoint for __PROJECT_NAME__."""
from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str


app = FastAPI(title="__PROJECT_NAME__ API", version="0.1.0")


@app.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health check",
    description="Returns service liveness status for probes and smoke checks.",
)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service="__PROJECT_SLUG__")
