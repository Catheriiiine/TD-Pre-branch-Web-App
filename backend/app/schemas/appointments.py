from datetime import date, datetime
from typing import Literal
from uuid import UUID

from app.schemas.chat import ChatTurn
from app.schemas.common import Schema, TaskIntent
from pydantic import Field


class Branch(Schema):
    id: str
    name: str
    display_address: str
    timezone: str
    supported_purposes: list[TaskIntent]
    is_mock: Literal[True] = True


class AvailabilityRules(Schema):
    weekdays: list[int]
    start_hour: int = Field(ge=0, le=23)
    end_hour: int = Field(ge=1, le=24)
    slot_minutes: int = Field(ge=1, le=120)
    horizon_days: int = Field(ge=1, le=90)
    max_active_bookings: int = Field(default=3, ge=1, le=20)
    limit_window_days: int = Field(default=15, ge=1, le=90)


class AppointmentSlot(Schema):
    id: str
    branch_id: str
    starts_at: datetime
    ends_at: datetime


class Availability(Schema):
    branch_id: str
    date: date
    timezone: str
    slots: list[AppointmentSlot]


class BookingRequest(Schema):
    session_id: UUID
    request_id: UUID
    branch_id: str = Field(min_length=1, max_length=100)
    slot_id: str = Field(min_length=1, max_length=200)
    purpose: TaskIntent
    # Free-text topic when the person picks "Other". No personal or account details.
    note: str | None = Field(default=None, max_length=200)


class Booking(Schema):
    id: str
    branch_id: str
    purpose: TaskIntent
    starts_at: datetime
    ends_at: datetime
    timezone: str
    status: Literal["simulated_confirmed", "simulated_cancelled"] = (
        "simulated_confirmed"
    )
    note: str | None = None


class BookingConfirmedEvent(Schema):
    id: str
    type: Literal["appointment.confirmed"] = "appointment.confirmed"
    session_id: str
    booking_id: str
    purpose: TaskIntent
    occurred_at: datetime
    is_mock: Literal[True] = True


class BookingResponse(Schema):
    booking: Booking
    event: BookingConfirmedEvent
    chat_turn: ChatTurn


class CancelRequest(Schema):
    session_id: UUID
    request_id: UUID


class BookingCancelledEvent(Schema):
    id: str
    type: Literal["appointment.cancelled"] = "appointment.cancelled"
    session_id: str
    booking_id: str
    occurred_at: datetime
    is_mock: Literal[True] = True


class CancelResponse(Schema):
    booking: Booking
    event: BookingCancelledEvent
    chat_turn: ChatTurn


class RescheduleRequest(Schema):
    session_id: UUID
    request_id: UUID
    branch_id: str = Field(min_length=1, max_length=100)
    slot_id: str = Field(min_length=1, max_length=200)
    purpose: TaskIntent
    # Free-text topic when the person picks "Other". None keeps the current note.
    note: str | None = Field(default=None, max_length=200)


class BookingRescheduledEvent(Schema):
    id: str
    type: Literal["appointment.rescheduled"] = "appointment.rescheduled"
    session_id: str
    booking_id: str
    previous_starts_at: datetime
    starts_at: datetime
    occurred_at: datetime
    is_mock: Literal[True] = True


class RescheduleResponse(Schema):
    booking: Booking
    event: BookingRescheduledEvent
    chat_turn: ChatTurn
