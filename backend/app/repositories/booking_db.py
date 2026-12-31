"""Saved appointments, kept in a small SQLite file so they survive a backend restart.

The database itself refuses two active bookings for the same slot (a unique index),
so a time taken by one person can never be booked by another, even if two requests
arrive at the same moment.
"""

import sqlite3
from datetime import datetime
from pathlib import Path

from app.schemas.appointments import Booking

SCHEMA = """
CREATE TABLE IF NOT EXISTS bookings (
    id          TEXT PRIMARY KEY,
    session_id  TEXT NOT NULL,
    slot_id     TEXT NOT NULL,
    branch_id   TEXT NOT NULL,
    purpose     TEXT NOT NULL,
    starts_at   TEXT NOT NULL,
    ends_at     TEXT NOT NULL,
    timezone    TEXT NOT NULL,
    status      TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    note        TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_booking_per_slot
    ON bookings (slot_id) WHERE status = 'simulated_confirmed';
CREATE INDEX IF NOT EXISTS bookings_by_session ON bookings (session_id);
"""


class SlotAlreadyTaken(Exception):
    """Raised when the database refuses a second active booking for the same slot."""


class BookingDatabase:
    """Thin wrapper around one SQLite connection. Callers hold the service lock while writing."""

    def __init__(self, path: str | Path = ":memory:"):  # pylint: disable=invalid-name
        self.connection = sqlite3.connect(str(path), check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)
        # Files made by the earlier version have no note column: add it once.
        columns = {
            row["name"]
            for row in self.connection.execute("PRAGMA table_info(bookings)")
        }
        if "note" not in columns:
            with self.connection:
                self.connection.execute("ALTER TABLE bookings ADD COLUMN note TEXT")

    # ---------- writing ----------

    def insert(
        self, session_id: str, slot_id: str, booking: Booking, created_at: datetime
    ) -> None:
        """Save a new booking; raises SlotAlreadyTaken if the slot is already actively booked."""
        try:
            with self.connection:
                self.connection.execute(
                    """INSERT INTO bookings (id, session_id, slot_id, branch_id, purpose, starts_at,
                       ends_at, timezone, status, created_at, note)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        booking.id,
                        session_id,
                        slot_id,
                        booking.branch_id,
                        booking.purpose,
                        booking.starts_at.isoformat(),
                        booking.ends_at.isoformat(),
                        booking.timezone,
                        booking.status,
                        created_at.isoformat(),
                        booking.note,
                    ),
                )
        except sqlite3.IntegrityError as error:
            raise SlotAlreadyTaken(slot_id) from error

    def update(self, slot_id: str, booking: Booking) -> None:
        """Save a changed booking (new time, branch, purpose or status)."""
        try:
            with self.connection:
                self.connection.execute(
                    """UPDATE bookings SET slot_id = ?, branch_id = ?, purpose = ?, starts_at = ?,
                       ends_at = ?, timezone = ?, status = ?, note = ? WHERE id = ?""",
                    (
                        slot_id,
                        booking.branch_id,
                        booking.purpose,
                        booking.starts_at.isoformat(),
                        booking.ends_at.isoformat(),
                        booking.timezone,
                        booking.status,
                        booking.note,
                        booking.id,
                    ),
                )
        except sqlite3.IntegrityError as error:
            raise SlotAlreadyTaken(slot_id) from error

    # ---------- reading ----------

    def get(self, booking_id: str) -> tuple[str, str, Booking] | None:
        """Return (owner session_id, slot_id, booking) or None."""
        row = self.connection.execute(
            "SELECT * FROM bookings WHERE id = ?", (booking_id,)
        ).fetchone()
        return (row["session_id"], row["slot_id"], toBooking(row)) if row else None

    def forSession(self, session_id: str) -> list[Booking]:
        """Every booking made by this session, earliest appointment first."""
        rows = self.connection.execute(
            "SELECT * FROM bookings WHERE session_id = ? ORDER BY starts_at",
            (session_id,),
        ).fetchall()
        return [toBooking(row) for row in rows]

    def activeForSession(self, session_id: str) -> list[Booking]:
        """Confirmed bookings of this session, in the order they were made."""
        rows = self.connection.execute(
            """SELECT * FROM bookings WHERE session_id = ? AND status = 'simulated_confirmed'
               ORDER BY created_at""",
            (session_id,),
        ).fetchall()
        return [toBooking(row) for row in rows]

    def hasSession(self, session_id: str) -> bool:
        """True if this session has ever made a booking."""
        row = self.connection.execute(
            "SELECT 1 FROM bookings WHERE session_id = ? LIMIT 1", (session_id,)
        ).fetchone()
        return row is not None

    def takenSlotIds(self, prefix: str) -> set[str]:
        """Actively booked slot IDs starting with prefix, e.g. 'harbour:2026-12-14'."""
        rows = self.connection.execute(
            "SELECT slot_id FROM bookings WHERE status = 'simulated_confirmed' AND slot_id LIKE ?",
            (f"{prefix}%",),
        ).fetchall()
        return {row["slot_id"] for row in rows}

    def isTaken(self, slot_id: str) -> bool:
        """True if someone holds this slot right now."""
        row = self.connection.execute(
            "SELECT 1 FROM bookings WHERE status = 'simulated_confirmed' AND slot_id = ?",
            (slot_id,),
        ).fetchone()
        return row is not None


def toBooking(row: sqlite3.Row) -> Booking:
    """Turn a database row back into a Booking."""
    return Booking(
        id=row["id"],
        branch_id=row["branch_id"],
        purpose=row["purpose"],
        starts_at=datetime.fromisoformat(row["starts_at"]),
        ends_at=datetime.fromisoformat(row["ends_at"]),
        timezone=row["timezone"],
        status=row["status"],
        note=row["note"],
    )
