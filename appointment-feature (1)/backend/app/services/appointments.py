"""Mock appointment booking: branches, availability, and simulated confirmations.

Nothing here contacts a real bank. Slots live in memory and vanish on restart.
Slot IDs look like "harbour:2026-12-15T09:00" (branch, local date, local start time).
"""

import json
from datetime import date, datetime, time, timedelta
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.api.errors import DomainError
from app.repositories.memory_store import MemoryStore
from app.schemas.appointments import (
    AppointmentSlot,
    Availability,
    AvailabilityRules,
    Booking,
    BookingConfirmedEvent,
    BookingRequest,
    BookingResponse,
    Branch,
)
from app.schemas.chat import ChatMessage, ChatTurn
from pydantic import TypeAdapter

DATA_DIR = Path(__file__).parents[1] / "data"
KNOWLEDGE_FILE = Path(__file__).parents[3] / "knowledge_base" / "knowledge_base.json"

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


def loadChecklists(path: Path = KNOWLEDGE_FILE) -> dict[str, list[str]]:
    """Map appointment_purpose -> preparation_checklist from the active knowledge base.

    Records without a checklist are skipped; the service then uses FALLBACK_CHECKLIST.
    """
    if not path.exists():
        return {}
    records = json.loads(path.read_text(encoding="utf-8")).get("records", [])
    return {
        r["appointment_purpose"]: r["preparation_checklist"]
        for r in records
        if r.get("appointment_purpose") and r.get("preparation_checklist")
    }


def loadTitles(path: Path = KNOWLEDGE_FILE) -> dict[str, str]:
    """Map appointment_purpose -> human-readable title, e.g. open_tfsa -> 'Open a TFSA'."""
    if not path.exists():
        return {}
    records = json.loads(path.read_text(encoding="utf-8")).get("records", [])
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
    ):
        self.store = store
        self.branches = {branch.id: branch for branch in branches}
        self.rules = rules
        self.checklists = checklists or {}
        self.titles = titles or {}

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
            state = self.store.get_session(str(request.session_id))
            payload = request.model_dump(mode="json")

            # Same request_id again (double-click, retry) -> return the original answer, no second booking.
            cached = self.store.replay(state, str(request.request_id), payload)
            if cached is not None:
                return cached  # type: ignore[return-value]

            if state.context.booking is not None:
                raise DomainError(
                    409,
                    "already_booked",
                    "You already have a simulated appointment in this conversation.",
                )

            branch = self.findBranch(request.branch_id)
            if request.purpose not in branch.supported_purposes:
                raise DomainError(
                    422,
                    "purpose_not_supported",
                    f"{branch.name} does not offer this appointment type in the demo.",
                )

            slot = next(
                (
                    s
                    for s in self.allSlots(
                        branch, self.slotDay(request.slot_id, branch.id)
                    )
                    if s.id == request.slot_id
                ),
                None,
            )
            if slot is None:
                raise DomainError(
                    422,
                    "invalid_slot",
                    "That time is not available. Choose another time.",
                )
            if slot.id in self.store.reserved_slots:
                raise DomainError(
                    409,
                    "slot_taken",
                    "Someone just took that time. Choose another time.",
                )

            now = self.store.clock()
            booking = Booking(
                id=str(uuid4()),
                branch_id=branch.id,
                purpose=request.purpose,
                starts_at=slot.starts_at,
                ends_at=slot.ends_at,
                timezone=branch.timezone,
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

            # Save everything only after every check passed.
            self.store.reserved_slots.add(slot.id)
            self.store.bookings[booking.id] = booking
            state.context.booking = booking
            state.context.active_intent = booking.purpose
            state.context.messages.append(message)
            state.events.append(event)
            state.requests[str(request.request_id)] = (payload, response)
            return response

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
        return [
            slot
            for slot in self.allSlots(branch, day)
            if slot.id not in self.store.reserved_slots
        ]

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
        when = f"{booking.starts_at:%A, %B} {booking.starts_at.day} at {booking.starts_at:%H:%M}"
        checklist = self.checklists.get(booking.purpose, FALLBACK_CHECKLIST)
        lines = "\n".join(f"- {item}" for item in checklist)
        return (
            f"Your simulated appointment at {branch.name} ({branch.display_address}) is set for {when} (Toronto time). "
            f"Purpose: {purpose}.\n\nSample preparation checklist:\n{lines}\n\n"
            "This is a demo. No real appointment has been made."
        )


def buildAppointmentService(store: MemoryStore) -> AppointmentService:
    """Called once at startup by the backend entrypoint (main.py)."""
    return AppointmentService(
        store, loadBranches(), loadRules(), loadChecklists(), loadTitles()
    )
