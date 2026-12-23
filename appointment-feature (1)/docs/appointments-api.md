# Appointment API (mock)

Owner: appointment teammate. Reviewers: backend and frontend teammates.

All data is fictional and kept in memory. Restarting the backend clears bookings.

## Endpoints (base `/api/v1`)

| Method | Path | Body / query | Returns |
|---|---|---|---|
| POST | `/sessions` | — | `{ session_id, expires_at }` (temporary; chat teammate owns sessions) |
| GET | `/branches` | — | `Branch[]` |
| GET | `/branches/{branch_id}/availability` | `?date=YYYY-MM-DD` | `Availability` with open `slots` |
| POST | `/appointments` | `BookingRequest` | `BookingResponse` = `booking` + `event` + `chat_turn` |

Schemas live in `backend/app/schemas/appointments.py`.

## Rules

- Slots: Monday–Friday, 09:00–16:00 Toronto time, 30 minutes, tomorrow to 14 days ahead (`backend/app/data/availability_rules.json`).
- Slot ID format: `{branch_id}:{YYYY-MM-DD}T{HH:MM}`, e.g. `harbour:2026-12-17T14:00`.
- Bookable purposes: records in `knowledge_base/knowledge_base.json` with a non-null `appointment_purpose`
  (`open_chequing`, `replace_debit`, `open_tfsa`, `general_appointment`).
- Checklist: `preparation_checklist` of that record; a generic fallback is used until the knowledge base adds it.

## Duplicate protection

- The same `request_id` sent twice returns the first response (no second booking).
- One booking per session (`409 already_booked`).
- A reserved slot cannot be booked again (`409 slot_taken`).

## Errors

Every error uses `{ "error": { "code", "message", "field_errors" } }`.
Codes: `branch_not_found` (404), `session_expired` (404), `invalid_slot` (422),
`purpose_not_supported` (422), `already_booked` (409), `slot_taken` (409), `request_conflict` (409).

## Frontend mapping

`frontend/src/lib/api/appointments.ts` maps task IDs to purposes:
`chequing → open_chequing`, `debit → replace_debit`, `tfsa → open_tfsa`, `general → general_appointment`.

## Booking panel flow (matches the team flow diagram)

1. **Branch** – purpose and branch (`AppointmentForm.tsx`, step `branch`).
2. **Date & time** – date picker and open slots from the API; "Next" stays disabled until a time is chosen.
3. **Review** – summary, then "Confirm simulated booking" posts to `/appointments`.
4. **Return to conversation** – `BookingConfirmation.tsx` shows the confirmation and the chat gets one acknowledgement.
