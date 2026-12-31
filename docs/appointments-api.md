# Appointment API (mock)

Owner: appointment teammate. Reviewers: backend and frontend teammates.

All data is fictional. Bookings are saved in `backend/db.sqlite3` (already ignored by `.gitignore`),
so a taken time stays taken after a restart. Set `APPOINTMENTS_DB_PATH` to use another file.
**To start fresh, stop the backend and delete `backend/db.sqlite3`.**

## Endpoints (base `/api/v1`)

| Method | Path | Body / query | Returns |
|---|---|---|---|
| POST | `/sessions` | — | `{ session_id, expires_at }` (temporary; chat teammate owns sessions) |
| GET | `/branches` | — | `Branch[]` |
| GET | `/branches/{branch_id}/availability` | `?date=YYYY-MM-DD` | `Availability` with open `slots` |
| POST | `/appointments` | `BookingRequest` | `BookingResponse` = `booking` + `event` + `chat_turn` |
| GET | `/sessions/{session_id}/appointments` | — | `Booking[]` for this session (confirmed and cancelled), earliest first |
| POST | `/appointments/{booking_id}/reschedule` | `RescheduleRequest` (`session_id`, `request_id`, `branch_id`, `slot_id`, `purpose`) | `RescheduleResponse` = same booking ID at the new time + `appointment.rescheduled` event + `chat_turn` |
| POST | `/appointments/{booking_id}/cancel` | `CancelRequest` (`session_id`, `request_id`) | `CancelResponse` = `booking` (status `simulated_cancelled`) + `appointment.cancelled` event + `chat_turn` |

Schemas live in `backend/app/schemas/appointments.py`.

## Rules

- Slots: Monday–Friday, 09:00–16:00 Toronto time, 30 minutes, tomorrow to 14 days ahead (`backend/app/data/availability_rules.json`).
- Slot ID format: `{branch_id}:{YYYY-MM-DD}T{HH:MM}`, e.g. `harbour:2026-12-17T14:00`.
- **"Other" topic:** `BookingRequest` and `RescheduleRequest` take an optional `note` (max 200 characters,
  whitespace tidied). The frontend's "Other" option sends `general_appointment` plus the note, which is saved,
  returned by the list endpoint and shown as "Other: …" in chat. On reschedule, leaving `note` out keeps it; `""` clears it.
- Bookable purposes: records in `knowledge_base/knowledge_base.json` with a non-null `appointment_purpose`
  (`open_chequing`, `replace_debit`, `open_tfsa`, `general_appointment`).
- Checklist: `preparation_checklist` of that record; a generic fallback is used until the knowledge base adds it.

## Duplicate protection

- The same `request_id` sent twice returns the first response (no second booking or second cancel).
- A session can hold up to **3 confirmed bookings in the 15 days starting today** (`409 booking_limit_reached`).
  Cancelled bookings don't count; changing a booking doesn't count as a new one. Set in `availability_rules.json`
  (`max_active_bookings`, `limit_window_days`).
- Each booking needs a free slot (`409 slot_taken`). The database has a unique index on active slots,
  so two people can never hold the same time, even if their requests arrive together.
- Changing a booking frees the old time and holds the new one in one step. Cancelled bookings can't be changed
  (`409 booking_cancelled`); picking the same time gives `422 nothing_changed`.
- Cancelling frees the slot so anyone can book it again.
- Only the session that made a booking can cancel it; anyone else gets `404 booking_not_found`.
- Cancelling an already-cancelled booking with a new request gives `409 already_cancelled`.

## Errors

Every error uses `{ "error": { "code", "message", "field_errors" } }`.
Codes: `branch_not_found` (404), `session_expired` (404), `invalid_slot` (422),
`purpose_not_supported` (422), `nothing_changed` (422), `booking_not_found` (404), `already_cancelled` (409), `booking_cancelled` (409), `booking_limit_reached` (409), `slot_taken` (409), `request_conflict` (409).

## Frontend mapping

`frontend/src/lib/api/appointments.ts` maps task IDs to purposes:
`chequing → open_chequing`, `debit → replace_debit`, `tfsa → open_tfsa`, `general → general_appointment`.

## Booking panel flow (matches the team flow diagram)

1. **Branch** – purpose and branch (`AppointmentForm.tsx`, step `branch`).
2. **Date & time** – date picker and open slots from the API; "Next" stays disabled until a time is chosen.
3. **Review** – summary, then "Confirm simulated booking" posts to `/appointments`.
4. **Return to conversation** – `BookingConfirmation.tsx` shows the confirmation and the chat gets one acknowledgement.
5. **Book another appointment** – button on the confirmation screen starts a fresh booking.
6. **Your appointments** – `BookingList.tsx` lists active bookings with **Change** and **Cancel**; each action posts one chat
   message. Cancelled bookings disappear from the view (the backend keeps the record with status `simulated_cancelled`).
   "What brings you in?" options live in `frontend/src/lib/purposes.ts` (including **Other** with a short description).
   - **My appointments badge** – `MyAppointments.tsx` sits at the top right of the sticky header on every screen,
     showing the count and the next appointment. Its dropdown lists every booking with **Change** and **Cancel**;
     **Change** jumps to the form in change mode, and **Go to my appointments** scrolls to the list
     (`frontend/src/lib/reveal.ts` scrolls, focuses and briefly highlights the target).
7. **Change** – the 3-step form opens in change mode ("Changing your appointment at…"), review shows Was → New time.
8. **Saved for this browser** – the session ID is kept in `localStorage`, so after a refresh the panel reloads the
   bookings from `GET /sessions/{id}/appointments`. After a backend restart, sessions that own saved bookings come back.
