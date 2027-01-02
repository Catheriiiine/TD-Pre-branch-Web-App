"""Route for starting a new conversation."""

from app.dependencies import getStore
from app.repositories.memory_store import MemoryStore
from app.schemas.chat import Session
from fastapi import APIRouter, Depends, status

router = APIRouter(tags=["sessions"])


@router.post("/sessions", response_model=Session, status_code=status.HTTP_201_CREATED)
def postSession(store: MemoryStore = Depends(getStore)) -> Session:
    """Start a new conversation and return its ID and expiry time."""
    return store.createSession()
