import type { TaskId } from "@/types/demo";

/**
 * Backend base URL, e.g. http://127.0.0.1:8000/api/v1.
 * When it is not set, the booking panel keeps using the local demo times.
 */
const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ?? "";

export const BACKEND_ENABLED = API_BASE.length > 0;

/** Frontend task IDs mapped to the backend's appointment purposes. */
export const BOOKABLE_PURPOSES: Partial<Record<TaskId, string>> = {
  chequing: "open_chequing",
  debit: "replace_debit",
  tfsa: "open_tfsa",
  general: "general_appointment",
};

export interface ApiSlot {
  id: string;
  label: string;
}

export interface ApiBooking {
  id: string;
  slotId: string;
}

/** Error carrying the backend's error code, e.g. "slot_taken". */
export class AppointmentApiError extends Error {
  code: string;

  /**
   * Store the backend's code next to its customer-facing message.
   * @param code Backend error code.
   * @param message Message safe to show to the customer.
   */
  constructor(code: string, message: string) {
    super(message);
    this.code = code;
  }
}

/**
 * Send one JSON request and turn backend errors into AppointmentApiError.
 * @param path Path after the API base, starting with "/".
 * @param init Optional fetch options.
 * @returns The parsed JSON body.
 */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch {
    throw new AppointmentApiError(
      "network_error",
      "We couldn't reach the booking service. Check that the backend is running and try again.",
    );
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new AppointmentApiError(
      body?.error?.code ?? "http_error",
      body?.error?.message ?? "Something went wrong. Please try again.",
    );
  }
  return body as T;
}

/**
 * Start a backend session. Bookings are tied to a session.
 * @returns The new session ID.
 */
export async function createSession(): Promise<string> {
  const body = await request<{ session_id: string }>("/sessions", { method: "POST" });
  return body.session_id;
}

/**
 * Load the open times for one branch on one day.
 * @param branchId Branch ID such as "harbour".
 * @param date Local date as YYYY-MM-DD.
 * @returns Slots with their ID and an "HH:MM" label.
 */
export async function fetchSlots(branchId: string, date: string): Promise<ApiSlot[]> {
  const body = await request<{ slots: { id: string }[] }>(
    `/branches/${encodeURIComponent(branchId)}/availability?date=${encodeURIComponent(date)}`,
  );
  return body.slots.map((slot) => ({
    id: slot.id,
    label: slot.id.split("T").pop() ?? slot.id,
  }));
}

/**
 * Confirm a simulated booking. Sending the same requestId again returns the same booking.
 * @param input Session, request, branch, slot and purpose for the booking.
 * @param input.sessionId Backend session ID.
 * @param input.requestId One ID per booking attempt; reused on retry.
 * @param input.branchId Branch ID such as "harbour".
 * @param input.slotId Slot ID from fetchSlots.
 * @param input.purpose Frontend task ID; must be bookable.
 * @returns The confirmed booking ID and slot ID.
 * @param input.note Optional "Other" topic.
 */
export async function createBooking(input: {
  sessionId: string;
  requestId: string;
  branchId: string;
  slotId: string;
  purpose: TaskId;
  note?: string;
}): Promise<ApiBooking> {
  const purpose = BOOKABLE_PURPOSES[input.purpose];
  if (!purpose)
    throw new AppointmentApiError(
      "purpose_not_supported",
      "Choose an appointment type before confirming.",
    );
  const body = await request<{ booking: { id: string } }>("/appointments", {
    method: "POST",
    body: JSON.stringify({
      session_id: input.sessionId,
      request_id: input.requestId,
      branch_id: input.branchId,
      slot_id: input.slotId,
      purpose,
      note: input.note ?? null,
    }),
  });
  return { id: body.booking.id, slotId: input.slotId };
}

/**
 * Cancel a simulated booking. Sending the same requestId again returns the same result.
 * @param input Session, request and booking IDs.
 * @param input.sessionId Backend session that made the booking.
 * @param input.requestId One ID per cancel attempt.
 * @param input.bookingId The booking to cancel.
 */
export async function cancelBooking(input: {
  sessionId: string;
  requestId: string;
  bookingId: string;
}): Promise<void> {
  await request(`/appointments/${encodeURIComponent(input.bookingId)}/cancel`, {
    method: "POST",
    body: JSON.stringify({ session_id: input.sessionId, request_id: input.requestId }),
  });
}

/** A saved booking as the backend returns it. */
export interface ApiSavedBooking {
  id: string;
  branchId: string;
  purpose: TaskId;
  date: string;
  time: string;
  status: "simulated_confirmed" | "simulated_cancelled";
  note?: string;
}

/**
 * Backend purpose (e.g. "open_tfsa") back to the frontend task ID (e.g. "tfsa").
 * @param purpose Backend appointment purpose.
 * @returns The matching frontend task ID, or "general".
 */
function toTaskId(purpose: string): TaskId {
  const match = Object.entries(BOOKABLE_PURPOSES).find(
    ([, value]) => value === purpose,
  );
  return (match?.[0] as TaskId | undefined) ?? "general";
}

/**
 * Load every booking this session has made (they are saved on the backend).
 * @param sessionId Backend session ID.
 * @returns Saved bookings, earliest first.
 */
export async function listBookings(sessionId: string): Promise<ApiSavedBooking[]> {
  const body = await request<
    {
      id: string;
      branch_id: string;
      purpose: string;
      starts_at: string;
      status: ApiSavedBooking["status"];
      note?: string | null;
    }[]
  >(`/sessions/${encodeURIComponent(sessionId)}/appointments`);
  return body.map((item) => ({
    id: item.id,
    branchId: item.branch_id,
    purpose: toTaskId(item.purpose),
    // starts_at is Toronto local time with its offset, e.g. 2026-12-14T09:00:00-05:00
    date: item.starts_at.split("T")[0],
    time: item.starts_at.split("T")[1].split(":").slice(0, 2).join(":"),
    status: item.status,
    note: item.note ?? undefined,
  }));
}

/**
 * Move a booking to a new branch, slot or purpose. The old time becomes free.
 * @param input Session, request, booking and the new choice.
 * @param input.sessionId Backend session that made the booking.
 * @param input.requestId One ID per change attempt; reused on retry.
 * @param input.bookingId The booking to change.
 * @param input.branchId New branch ID.
 * @param input.slotId New slot ID from fetchSlots.
 * @param input.purpose Frontend task ID; must be bookable.
 * @param input.note "Other" topic; an empty string clears it.
 */
export async function rescheduleBooking(input: {
  sessionId: string;
  requestId: string;
  bookingId: string;
  branchId: string;
  slotId: string;
  purpose: TaskId;
  note?: string;
}): Promise<void> {
  await request(`/appointments/${encodeURIComponent(input.bookingId)}/reschedule`, {
    method: "POST",
    body: JSON.stringify({
      session_id: input.sessionId,
      request_id: input.requestId,
      branch_id: input.branchId,
      slot_id: input.slotId,
      purpose: BOOKABLE_PURPOSES[input.purpose] ?? "general_appointment",
      note: input.note ?? "",
    }),
  });
}

const SESSION_KEY = "prebranch.appointmentSession";

/**
 * Remember the booking session in this browser so saved bookings come back after a refresh.
 * Storage can be unavailable (private mode), so failures are ignored.
 * @param value Session ID to keep, or null to forget it.
 */
export function rememberSession(value: string | null): void {
  try {
    if (value) localStorage.setItem(SESSION_KEY, value);
    else localStorage.removeItem(SESSION_KEY);
  } catch {
    // Storage unavailable: bookings still work, they just won't reload after a refresh.
  }
}

/**
 * The booking session remembered in this browser, if any.
 * @returns Session ID or null.
 */
export function rememberedSession(): string | null {
  try {
    return localStorage.getItem(SESSION_KEY);
  } catch {
    return null;
  }
}
