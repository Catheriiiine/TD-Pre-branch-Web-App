"""Entrypoint for the pre-branch assistant API (university prototype)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import ERROR_RESPONSES, installErrorHandlers
from app.api.routes import appointments, chat, sessions
from app.dependencies import getChatService, getSettings, getStore
from app.services.appointments import buildAppointmentService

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


app.include_router(sessions.router, prefix=API_PREFIX, responses=ERROR_RESPONSES)
app.include_router(chat.router, prefix=API_PREFIX, responses=ERROR_RESPONSES)


# Bookings share the chat's session store, so a booking is part of the conversation.
app.state.appointments = buildAppointmentService(getStore())
app.include_router(appointments.router, responses=ERROR_RESPONSES)


# Build the chat service now, so the RAG models load at startup, not on the
# first customer message.
getChatService()
