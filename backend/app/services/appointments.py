"""Mock appointment booking: branches, availability, and simulated confirmations.

Nothing here contacts a real bank. Bookings are saved in a small SQLite file
(BookingDatabase), so a taken time stays taken after a restart.
Slot IDs look like "harbour:2026-12-15T09:00" (branch, local date, local start time).
"""

import json
import os
from datetime import date, datetime, time, timedelta
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.api.errors import DomainError
from app.repositories.booking_db import BookingDatabase, SlotAlreadyTaken
from app.repositories.memory_store import MemoryStore, SessionState
from app.schemas.appointments import (
    AppointmentSlot,
    Availability,
    AvailabilityRules,
    Booking,
    BookingCancelledEvent,
    BookingConfirmedEvent,
    BookingRequest,
    BookingRescheduledEvent,
    BookingResponse,
    Branch,
    CancelRequest,
    CancelResponse,
    RescheduleRequest,
    RescheduleResponse,
)
from app.schemas.chat import ChatMessage, ChatTurn, Session
from pydantic import TypeAdapter

DATA_DIR = Path(__file__).parents[1] / "data"
KNOWLEDGE_FILE = (
    Path(__file__).parents[3] / "knowledge_base" / "mock" / "banking_tasks.json"
)
# backend/db.sqlite3 is already ignored by the repo's .gitignore. Override with APPOINTMENTS_DB_PATH.
DEFAULT_DB_PATH = Path(__file__).parents[2] / "db.sqlite3"

FALLBACK_CHECKLIST = [
    "Bring government-issued photo ID.",
    "Write down the questions you want to ask.",
    "Do not bring or share passwords, PINs, or security codes.",
]


def loadBranches(directory: Path = DATA_DIR) -> list[Branch]:
    """Read the fictional branches from app/data/branches.json."""
    return TypeAdapter(list[Branch]).validate_json(
        (directory / "branches.json").read_text(encoding="utf-8")
    )


def loadRules(directory: Path = DATA_DIR) -> AvailabilityRules:
    """Read opening days, hours and slot length from app/data/availability_rules.json."""
    return AvailabilityRules.model_validate(
        json.loads((directory / "availability_rules.json").read_text(encoding="utf-8"))
    )


def loadRecords(path: Path) -> list[dict]:
    """Read the task records; accept a plain list or a {"records": [...]} file."""
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("records", []) if isinstance(data, dict) else data


def loadChecklists(path: Path = KNOWLEDGE_FILE) -> dict[str, list[str]]:
    """Map appointment_purpose -> preparation_checklist from the active knowledge base.

    Records without a checklist are skipped; the service then uses FALLBACK_CHECKLIST.
    """
    records = loadRecords(path)
    return {
        r["appointment_purpose"]: r["preparation_checklist"]
        for r in records
        if r.get("appointment_purpose") and r.get("preparation_checklist")
    }


def loadTitles(path: Path = KNOWLEDGE_FILE) -> dict[str, str]:
    """Map appointment_purpose -> human-readable title, e.g. open_tfsa -> 'Open a TFSA'."""
    records = loadRecords(path)
    return {
        r["appointment_purpose"]: r["title"]
        for r in records
        if r.get("appointment_purpose")
    }


class AppointmentService:
    def __init__(  # pylint: disable=invalid-name
        self,
        store: MemoryStore,
        branches: list[Branch],
        rules: AvailabilityRules,
        checklists: dict[str, list[str]] | None = None,
        titles: dict[str, str] | None = None,
        database: BookingDatabase | None = None,
    ):
        self.store = store
        self.branches = {branch.id: branch for branch in branches}
        self.rules = rules
        self.checklists = checklists or {}
        self.titles = titles or {}
        self.db = database or BookingDatabase()

    # ---------- reading ----------

    def listBranches(self) -> list[Branch]:
        """Return every demo branch."""
        return list(self.branches.values())

    def availability(self, branch_id: str, day: date) -> Availability:
        """Return the open (not yet booked) slots for one branch on one day."""
        branch = self.findBranch(branch_id)
        return Availability(
            branch_id=branch.id,
            date=day,
            timezone=branch.timezone,
            slots=self.openSlots(branch, day),
        )

    # ---------- booking ----------

    def book(self, request: BookingRequest) -> BookingResponse:
        """Validate a booking request and confirm it once; repeats of the same request_id return the first result."""
        with self.store.lock:
            state = self.sessionState(str(request.session_id))
            payload = request.model_dump(mode="json")

            # Same request_id again (double-click, retry) -> return the original answer, no second booking.
            cached = self.store.replay(state, str(request.request_id), payload)
            if cached is not None:
                return cached  # type: ignore[return-value]

            branch, slot = self.checkChoice(
                request.branch_id, request.slot_id, request.purpose
            )
            self.checkLimit(state.session.session_id, slot.starts_at)

            now = self.store.clock()
            booking = Booking(
                id=str(uuid4()),
                branch_id=branch.id,
                purpose=request.purpose,
                starts_at=slot.starts_at,
                ends_at=slot.ends_at,
                timezone=branch.timezone,
                note=cleanNote(request.note),
            )
            event = BookingConfirmedEvent(
                id=str(uuid4()),
                session_id=state.session.session_id,
                booking_id=booking.id,
                purpose=booking.purpose,
                occurred_at=now,
            )
            message = ChatMessage(
                id=str(uuid4()),
                role="assistant",
                content=self.acknowledgement(branch, booking),
                created_at=now,
            )
            response = BookingResponse(
                booking=booking,
                event=event,
                chat_turn=ChatTurn(
                    session_id=state.session.session_id,
                    request_id=str(request.request_id),
                    messages=[message],
                ),
            )

            # Save everything only after every check passed. The database refuses a taken slot.
            try:
                self.db.insert(state.session.session_id, slot.id, booking, now)
            except SlotAlreadyTaken:
                raise slotTaken() from None
            state.context.booking = booking
            state.context.active_intent = booking.purpose
            state.context.messages.append(message)
            state.events.append(event)
            state.requests[str(request.request_id)] = (payload, response)
            return response

    def listBookings(self, session_id: str) -> list[Booking]:
        """Return every booking (confirmed and cancelled) made in this session, earliest first."""
        with self.store.lock:
            state = self.sessionState(session_id)
            return self.db.forSession(state.session.session_id)

    def cancel(self, booking_id: str, request: CancelRequest) -> CancelResponse:
        """Cancel one booking and free its slot; repeats of the same request_id return the first result."""
        with self.store.lock:
            state = self.sessionState(str(request.session_id))
            payload = {"booking_id": booking_id, **request.model_dump(mode="json")}
            cached = self.store.replay(state, str(request.request_id), payload)
            if cached is not None:
                return cached  # type: ignore[return-value]

            slot_id, booking = self.ownedBooking(booking_id, state)
            if booking.status == "simulated_cancelled":
                raise DomainError(
                    409,
                    "already_cancelled",
                    "That appointment is already cancelled.",
                )

            now = self.store.clock()
            cancelled = booking.model_copy(update={"status": "simulated_cancelled"})
            event = BookingCancelledEvent(
                id=str(uuid4()),
                session_id=state.session.session_id,
                booking_id=booking_id,
                occurred_at=now,
            )
            branch = self.findBranch(booking.branch_id)
            message = ChatMessage(
                id=str(uuid4()),
                role="assistant",
                content=(
                    f"Your simulated appointment at {branch.name} on "
                    f"{self.formatWhen(booking)} is cancelled. That time is open again. "
                    "This is a demo. No real appointment was affected."
                ),
                created_at=now,
            )
            response = CancelResponse(
                booking=cancelled,
                event=event,
                chat_turn=ChatTurn(
                    session_id=state.session.session_id,
                    request_id=str(request.request_id),
                    messages=[message],
                ),
            )

            self.db.update(slot_id, cancelled)
            if (
                state.context.booking is not None
                and state.context.booking.id == booking_id
            ):
                state.context.booking = self.latestActive(state.session.session_id)
            state.context.messages.append(message)
            state.events.append(event)
            state.requests[str(request.request_id)] = (payload, response)
            return response

    def reschedule(
        self, booking_id: str, request: RescheduleRequest
    ) -> RescheduleResponse:
        """Move a booking to a new slot (and optionally branch/purpose); frees the old slot."""
        with self.store.lock:
            state = self.sessionState(str(request.session_id))
            payload = {"booking_id": booking_id, **request.model_dump(mode="json")}
            cached = self.store.replay(state, str(request.request_id), payload)
            if cached is not None:
                return cached  # type: ignore[return-value]

            old_slot, current = self.ownedBooking(booking_id, state)
            if current.status == "simulated_cancelled":
                raise DomainError(
                    409,
                    "booking_cancelled",
                    "That appointment is cancelled, so it can't be changed. Book a new one instead.",
                )
            branch, slot = self.checkChoice(
                request.branch_id, request.slot_id, request.purpose, own_slot=old_slot
            )
            note = current.note if request.note is None else cleanNote(request.note)
            if (
                slot.id == old_slot
                and request.purpose == current.purpose
                and note == current.note
            ):
                raise DomainError(
                    422,
                    "nothing_changed",
                    "That's already your appointment. Choose a different time.",
                )
            self.checkLimit(state.session.session_id, slot.starts_at, ignore=booking_id)

            now = self.store.clock()
            updated = current.model_copy(
                update={
                    "branch_id": branch.id,
                    "purpose": request.purpose,
                    "starts_at": slot.starts_at,
                    "ends_at": slot.ends_at,
                    "timezone": branch.timezone,
                    "note": note,
                }
            )
            event = BookingRescheduledEvent(
                id=str(uuid4()),
                session_id=state.session.session_id,
                booking_id=booking_id,
                previous_starts_at=current.starts_at,
                starts_at=updated.starts_at,
                occurred_at=now,
            )
            message = ChatMessage(
                id=str(uuid4()),
                role="assistant",
                content=(
                    f"Your simulated appointment is changed to {branch.name} on "
                    f"{self.formatWhen(updated)} (Toronto time). "
                    f"Your old time, {self.formatWhen(current)}, is open again. "
                    "This is a demo. No real appointment was affected."
                ),
                created_at=now,
            )
            response = RescheduleResponse(
                booking=updated,
                event=event,
                chat_turn=ChatTurn(
                    session_id=state.session.session_id,
                    request_id=str(request.request_id),
                    messages=[message],
                ),
            )

            try:
                self.db.update(
                    slot.id, updated
                )  # one write: old slot freed, new slot held
            except SlotAlreadyTaken:
                raise slotTaken() from None
            if (
                state.context.booking is not None
                and state.context.booking.id == booking_id
            ):
                state.context.booking = updated
            state.context.messages.append(message)
            state.events.append(event)
            state.requests[str(request.request_id)] = (payload, response)
            return response

    def checkChoice(
        self, branch_id: str, slot_id: str, purpose: str, own_slot: str | None = None
    ) -> tuple[Branch, AppointmentSlot]:
        """Check the branch offers the purpose and the slot is real and free (own_slot counts as free)."""
        branch = self.findBranch(branch_id)
        if purpose not in branch.supported_purposes:
            raise DomainError(
                422,
                "purpose_not_supported",
                f"{branch.name} does not offer this appointment type in the demo.",
            )
        day = self.slotDay(slot_id, branch.id)
        slot = next((s for s in self.allSlots(branch, day) if s.id == slot_id), None)
        if slot is None:
            raise DomainError(
                422, "invalid_slot", "That time is not available. Choose another time."
            )
        if slot.id != own_slot and self.db.isTaken(slot.id):
            raise slotTaken()
        return branch, slot

    def checkLimit(
        self, session_id: str, starts_at: datetime, ignore: str | None = None
    ) -> None:
        """Allow at most max_active_bookings confirmed bookings in the limit_window_days starting today.

        With the defaults (3 bookings, 15 days) the window is today plus the next 14 days.
        Cancelled bookings don't count; a booking being changed (ignore) doesn't count against itself.
        """
        zone = ZoneInfo("America/Toronto")
        today = self.store.clock().astimezone(zone).date()
        last_day = today + timedelta(days=self.rules.limit_window_days - 1)

        def inWindow(moment: datetime) -> bool:
            """True if this start time falls inside the limit window."""
            return today <= moment.astimezone(zone).date() <= last_day

        if not inWindow(starts_at):
            return  # outside the window, the limit does not apply
        counted = [
            booking
            for booking in self.db.activeForSession(session_id)
            if booking.id != ignore and inWindow(booking.starts_at)
        ]
        if len(counted) >= self.rules.max_active_bookings:
            raise DomainError(
                409,
                "booking_limit_reached",
                f"You can have up to {self.rules.max_active_bookings} simulated appointments "
                f"in the next {self.rules.limit_window_days} days. "
                "Cancel or change one to book another.",
            )

    def latestActive(self, session_id: str) -> Booking | None:
        """Return the most recently made booking in this session that is still confirmed."""
        active = self.db.activeForSession(session_id)
        return active[-1] if active else None

    def sessionState(self, session_id: str) -> SessionState:
        """Find the session; after a restart, bring back sessions that still own saved bookings."""
        try:
            return self.store.getSession(session_id)
        except DomainError:
            if not self.db.hasSession(session_id):
                raise
            session = Session(
                session_id=session_id, expires_at=self.store.clock() + self.store.ttl
            )
            state = SessionState(session=session)
            state.context.booking = self.latestActive(session_id)
            self.store.sessions[session_id] = state
            return state

    def ownedBooking(self, booking_id: str, state: SessionState) -> tuple[str, Booking]:
        """Return (slot_id, booking) if this session owns it; anyone else gets 'not found'."""
        found = self.db.get(booking_id)
        # Someone else's booking looks the same as a missing one, so IDs can't be probed.
        if found is None or found[0] != state.session.session_id:
            raise DomainError(
                404, "booking_not_found", "We couldn't find that appointment."
            )
        return found[1], found[2]

    # ---------- helpers ----------

    def findBranch(self, branch_id: str) -> Branch:
        """Return the branch with this ID or raise a 404 DomainError."""
        branch = self.branches.get(branch_id)
        if branch is None:
            raise DomainError(
                404, "branch_not_found", "That branch is not part of the demo."
            )
        return branch

    def allSlots(self, branch: Branch, day: date) -> list[AppointmentSlot]:
        """Every slot the rules allow on this day, ignoring reservations."""
        zone = ZoneInfo(branch.timezone)
        today = self.store.clock().astimezone(zone).date()
        if not (today < day <= today + timedelta(days=self.rules.horizon_days)):
            return []  # only tomorrow .. horizon
        if day.weekday() not in self.rules.weekdays:
            return []  # 0 = Monday ... 6 = Sunday
        slots = []
        start = datetime.combine(day, time(self.rules.start_hour), tzinfo=zone)
        end = datetime.combine(day, time(0), tzinfo=zone) + timedelta(
            hours=self.rules.end_hour
        )
        length = timedelta(minutes=self.rules.slot_minutes)
        while start + length <= end:
            slots.append(
                AppointmentSlot(
                    id=f"{branch.id}:{day.isoformat()}T{start:%H:%M}",
                    branch_id=branch.id,
                    starts_at=start,
                    ends_at=start + length,
                )
            )
            start += length
        return slots

    def openSlots(self, branch: Branch, day: date) -> list[AppointmentSlot]:
        """Return the day's slots minus the ones already reserved."""
        taken = self.db.takenSlotIds(f"{branch.id}:{day.isoformat()}")
        return [slot for slot in self.allSlots(branch, day) if slot.id not in taken]

    @staticmethod
    def slotDay(slot_id: str, branch_id: str) -> date:
        """Pull the date out of a slot ID like 'harbour:2026-12-14T09:00'."""
        try:
            prefix, rest = slot_id.split(":", 1)
            if prefix != branch_id:
                raise ValueError
            return date.fromisoformat(rest.split("T", 1)[0])
        except ValueError:
            raise DomainError(
                422, "invalid_slot", "That time is not available. Choose another time."
            ) from None

    def acknowledgement(self, branch: Branch, booking: Booking) -> str:
        """Write the chat message that confirms the booking and lists the checklist."""
        purpose = self.titles.get(booking.purpose, booking.purpose.replace("_", " "))
        if booking.note:
            purpose = f"Other: {booking.note}"
        when = self.formatWhen(booking)
        checklist = self.checklists.get(booking.purpose, FALLBACK_CHECKLIST)
        lines = "\n".join(f"- {item}" for item in checklist)
        return (
            f"Your simulated appointment at {branch.name} ({branch.display_address}) is set for {when} (Toronto time). "
            f"Purpose: {purpose}.\n\nSample preparation checklist:\n{lines}\n\n"
            "This is a demo. No real appointment has been made."
        )

    @staticmethod
    def formatWhen(booking: Booking) -> str:
        """Format a booking time like 'Thursday, December 17 at 10:00'."""
        start = booking.starts_at
        return f"{start:%A, %B} {start.day} at {start:%H:%M}"


def cleanNote(value: str | None) -> str | None:
    """Trim the 'Other' topic; an empty note becomes None."""
    text = " ".join((value or "").split())
    return text or None


def slotTaken() -> DomainError:
    """The error shown when someone else already holds a time."""
    return DomainError(
        409, "slot_taken", "Someone just took that time. Choose another time."
    )


def buildAppointmentService(store: MemoryStore) -> AppointmentService:
    """Called once at startup by the backend entrypoint (main.py).

    Bookings are saved to backend/db.sqlite3 (or APPOINTMENTS_DB_PATH). Delete the file to start fresh.
    """
    database = BookingDatabase(os.environ.get("APPOINTMENTS_DB_PATH", DEFAULT_DB_PATH))
    return AppointmentService(
        store, loadBranches(), loadRules(), loadChecklists(), loadTitles(), database
    )
