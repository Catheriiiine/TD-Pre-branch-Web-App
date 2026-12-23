"""Backend entrypoint. Run from backend/:  uvicorn app.main:app --reload

Temporary version from the appointment teammate so the booking panel can run
end to end. The backend/chat teammate owns this file and can replace it; keep
the two appointment lines (app.state.appointments and include_router).
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import install_error_handlers
from app.api.routes import appointments
from app.config import Settings
from app.repositories.memory_store import MemoryStore
from app.schemas.chat import Session
from app.services.appointments import buildAppointmentService

settings = Settings()
store = MemoryStore(ttl_minutes=settings.session_ttl_minutes)

app = FastAPI(title="Pre-branch assistant API (mock)")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
install_error_handlers(app)

app.state.store = store
app.state.appointments = buildAppointmentService(store)
app.include_router(appointments.router)


@app.get("/api/v1/health")
def getHealth() -> dict[str, str]:
    """Simple check that the backend is running."""
    return {"status": "ok"}


@app.post("/api/v1/sessions", response_model=Session)
def createSession() -> Session:
    """Start a temporary conversation session (kept in memory only)."""
    return store.create_session()
