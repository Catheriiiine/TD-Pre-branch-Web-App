"""HTTP routes for the mock appointment feature.

main.py (backend teammate) wires this up with two lines:
    app.state.appointments = buildAppointmentService(store)
    app.include_router(appointments.router)
"""

from datetime import date

from app.schemas.appointments import (
    Availability,
    BookingRequest,
    BookingResponse,
    Branch,
)
from app.services.appointments import AppointmentService
from fastapi import APIRouter, Depends, Request

router = APIRouter(prefix="/api/v1", tags=["appointments"])


def getAppointmentService(request: Request) -> AppointmentService:
    """Return the AppointmentService that main.py stored on app.state."""
    return request.app.state.appointments


@router.get("/branches", response_model=list[Branch])
def listBranches(
    service: AppointmentService = Depends(getAppointmentService),
) -> list[Branch]:
    """GET /api/v1/branches"""
    return service.listBranches()


@router.get("/branches/{branch_id}/availability", response_model=Availability)
def getAvailability(
    branch_id: str,
    date: date,
    service: AppointmentService = Depends(getAppointmentService),
) -> Availability:
    """GET /api/v1/branches/{branch_id}/availability?date=YYYY-MM-DD"""
    return service.availability(branch_id, date)


@router.post("/appointments", response_model=BookingResponse)
def createBooking(
    body: BookingRequest, service: AppointmentService = Depends(getAppointmentService)
) -> BookingResponse:
    """POST /api/v1/appointments"""
    return service.book(body)
