"""Entrypoint for the pre-branch assistant API (university prototype)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import installErrorHandlers
from app.api.routes import chat, sessions
from app.dependencies import getChatService, getSettings

settings = getSettings()

# Every application route lives under this path (plan.md section 4).
API_PREFIX = "/api/v1"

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
    """Report that the server is running and which answer engine it uses."""
    return {"status": "ok", "mode": settings.answer_engine}


app.include_router(sessions.router, prefix=API_PREFIX)
app.include_router(chat.router, prefix=API_PREFIX)


# Build the chat service now, so the RAG models load at startup, not on the
# first customer message.
getChatService()
