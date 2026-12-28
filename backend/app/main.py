"""Entrypoint for the pre-branch assistant API (university prototype)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import installErrorHandlers
from app.config import Settings

settings = Settings()

app = FastAPI(
    title="Pre-branch Assistant API",
    description="University prototype. Not affiliated with TD. All data is simulated.",
    version="0.1.0",
)
installErrorHandlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def getHealth() -> dict[str, str]:
    """Report that the server is running and which generator it uses."""
    return {"status": "ok", "mode": settings.generation_provider}
