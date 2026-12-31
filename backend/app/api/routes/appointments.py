"""HTTP routes for the mock appointment feature.

main.py (backend teammate) wires this up with two lines:
    app.state.appointments = buildAppointmentService(store)
    app.include_router(appointments.router)
"""

from datetime import date

from app.schemas.appointments import (
    Availability,
    Booking,
    BookingRequest,
    BookingResponse,
    Branch,
    CancelRequest,
    CancelResponse,
    RescheduleRequest,
    RescheduleResponse,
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


@router.get("/sessions/{session_id}/appointments", response_model=list[Booking])
def listBookings(
    session_id: str, service: AppointmentService = Depends(getAppointmentService)
) -> list[Booking]:
    """GET /api/v1/sessions/{session_id}/appointments"""
    return service.listBookings(session_id)


@router.post("/appointments/{booking_id}/cancel", response_model=CancelResponse)
def cancelBooking(
    booking_id: str,
    body: CancelRequest,
    service: AppointmentService = Depends(getAppointmentService),
) -> CancelResponse:
    """POST /api/v1/appointments/{booking_id}/cancel"""
    return service.cancel(booking_id, body)


@router.post("/appointments/{booking_id}/reschedule", response_model=RescheduleResponse)
def rescheduleBooking(
    booking_id: str,
    body: RescheduleRequest,
    service: AppointmentService = Depends(getAppointmentService),
) -> RescheduleResponse:
    """POST /api/v1/appointments/{booking_id}/reschedule"""
    return service.reschedule(booking_id, body)
