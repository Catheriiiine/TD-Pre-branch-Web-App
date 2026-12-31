"use client";

import { useEffect, useRef, useState } from "react";
import {
  AppointmentApiError,
  BACKEND_ENABLED,
  BOOKABLE_PURPOSES,
  cancelBooking,
  createBooking,
  createSession,
  fetchSlots,
  listBookings,
  rememberSession,
  rememberedSession,
  rescheduleBooking,
  type ApiSlot,
} from "@/lib/api/appointments";
import { demoBranches, demoTimes } from "@/lib/demo/appointments";
import { firstDemoDate } from "@/lib/dates";
import { NOTE_MAX_LENGTH, NOTE_MIN_LENGTH, type PurposeChoice } from "@/lib/purposes";
import type { DemoBooking, TaskId } from "@/types/demo";

const DEMO_DELAY_MS = 400;
const GENERIC_ERROR = "We couldn't confirm that booking. Please try again.";

/** Mirrors the backend rule (availability_rules.json): at most 3 active bookings in 15 days. */
export const MAX_ACTIVE_BOOKINGS = 3;
export const LIMIT_WINDOW_DAYS = 15;

/**
 * Keep only purposes the backend can book; anything else becomes a general appointment.
 * @param value Frontend task ID.
 * @returns A bookable task ID.
 */
function toBookable(value: TaskId): TaskId {
  return BOOKABLE_PURPOSES[value] ? value : "general";
}

/**
 * Look up a demo branch by ID (falls back to the first branch).
 * @param id Branch ID.
 * @returns The branch.
 */
function branchById(id: string) {
  return demoBranches.find((branch) => branch.id === id) ?? demoBranches[0];
}

/**
 * Booking-panel state. Uses the FastAPI backend when NEXT_PUBLIC_API_BASE_URL is set,
 * otherwise the local demo times.
 * @param onConfirm Called once per new booking so the chat can acknowledge it.
 * @param onCancel Called once per cancelled booking, with the booking the chat should fall back to.
 * @param onChange Called once per changed booking, with the booking before the change.
 * @returns Form values, slots, bookings, status flags, and actions for the panel.
 */
export function useAppointmentBooking(
  onConfirm: (booking: DemoBooking) => void,
  onCancel: (booking: DemoBooking, next: DemoBooking | null) => void,
  onChange: (booking: DemoBooking, previous: DemoBooking) => void,
) {
  const [branchId, setBranchId] = useState(demoBranches[0].id);
  const [date, setDate] = useState(firstDemoDate);
  const [time, setTime] = useState("");
  const [purpose, setPurpose] = useState<TaskId>("general");
  const [other, setOther] = useState(false);
  const [note, setNote] = useState("");
  const [confirmation, setConfirmation] = useState<DemoBooking | null>(null);
  const [lastAction, setLastAction] = useState<"booked" | "changed">("booked");
  const [bookings, setBookings] = useState<DemoBooking[]>([]);
  const [changingId, setChangingId] = useState<string | null>(null);
  const [cancellingId, setCancellingId] = useState<string | null>(null);
  const [cancelError, setCancelError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reloadCount, setReloadCount] = useState(0);
  const [loaded, setLoaded] = useState<{
    key: string;
    slots: ApiSlot[];
    error: string | null;
  }>({ key: "", slots: [], error: null });
  const submitting = useRef(false);
  const generation = useRef(0);
  const sessionId = useRef<string | null>(null);
  const requestId = useRef<string | null>(null);

  // Bring back bookings saved on the backend for this browser (e.g. after a refresh).
  useEffect(() => {
    if (!BACKEND_ENABLED) return;
    const saved = rememberedSession();
    if (!saved) return;
    let cancelled = false;
    listBookings(saved)
      .then((items) => {
        if (cancelled) return;
        sessionId.current = saved;
        setBookings(
          items
            .filter((item) => item.status === "simulated_confirmed")
            .map((item) => ({
              id: item.id,
              branch: branchById(item.branchId),
              date: item.date,
              time: item.time,
              purpose: item.purpose,
              timezone: "America/Toronto",
              status: item.status,
              note: item.note,
            })),
        );
      })
      .catch(() => {
        if (!cancelled) rememberSession(null); // expired or unknown: start fresh
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Load real availability whenever the branch, date, or reload counter changes.
  const slotKey = `${branchId}|${date}|${reloadCount}`;
  useEffect(() => {
    if (!BACKEND_ENABLED) return;
    let cancelled = false;
    fetchSlots(branchId, date)
      .then((slots) => {
        if (!cancelled) setLoaded({ key: slotKey, slots, error: null });
      })
      .catch((caught: unknown) => {
        if (!cancelled)
          setLoaded({
            key: slotKey,
            slots: [],
            error: caught instanceof Error ? caught.message : GENERIC_ERROR,
          });
      });
    return () => {
      cancelled = true;
    };
  }, [branchId, date, slotKey]);

  const slotsLoading = BACKEND_ENABLED && loaded.key !== slotKey;
  const apiSlots = BACKEND_ENABLED && !slotsLoading ? loaded.slots : [];
  const slotsError = BACKEND_ENABLED && !slotsLoading ? loaded.error : null;
  const slots = BACKEND_ENABLED
    ? apiSlots.map((slot) => slot.label)
    : demoTimes(branchId, date);

  const activeCount = bookings.filter(
    (item) => item.status === "simulated_confirmed",
  ).length;
  const trimmedNote = note.trim();
  const noteValid = !other || trimmedNote.length >= NOTE_MIN_LENGTH;
  const changing = bookings.find((item) => item.id === changingId) ?? null;

  /**
   * Apply a form change and clear anything that depended on the old choice.
   * @param update The state change to apply.
   */
  const change = (update: () => void) => {
    update();
    setTime("");
    setError(null);
    setConfirmation(null);
    requestId.current = null;
  };

  /** Clear the form for a new conversation. Saved bookings stay: they belong to this browser. */
  const reset = () => {
    generation.current += 1;
    submitting.current = false;
    requestId.current = null;
    setBranchId(demoBranches[0].id);
    setDate(firstDemoDate());
    setTime("");
    setPurpose("general");
    setOther(false);
    setNote("");
    setConfirmation(null);
    setChangingId(null);
    setCancellingId(null);
    setCancelError(null);
    setError(null);
    setPending(false);
  };

  /**
   * Pre-select the purpose the chat is talking about.
   * @param value Task ID from the chat.
   */
  const prefill = (value: TaskId) => {
    const next = toBookable(value);
    if (next !== purpose && !submitting.current && !changingId) {
      setPurpose(next);
      setOther(false);
      setTime("");
      setConfirmation(null);
      setError(null);
      requestId.current = null;
    }
  };

  /**
   * Make sure there is a backend session, remembered in this browser.
   * @returns The session ID.
   */
  const ensureSession = async (): Promise<string> => {
    if (!sessionId.current) {
      sessionId.current = await createSession();
      rememberSession(sessionId.current);
    }
    return sessionId.current;
  };

  /**
   * Book or change on the backend. The same requestId is reused on retry, so a double-click acts once.
   * @returns The booking ID.
   */
  const saveOnBackend = async (): Promise<string> => {
    const slot = apiSlots.find((item) => item.label === time);
    if (!slot)
      throw new AppointmentApiError(
        "invalid_slot",
        "Choose an available time before confirming.",
      );
    const session = await ensureSession();
    requestId.current ??= crypto.randomUUID();
    if (changing) {
      await rescheduleBooking({
        sessionId: session,
        requestId: requestId.current,
        bookingId: changing.id,
        branchId,
        slotId: slot.id,
        purpose,
        note: other ? trimmedNote : "",
      });
      return changing.id;
    }
    const result = await createBooking({
      sessionId: session,
      requestId: requestId.current,
      branchId,
      slotId: slot.id,
      purpose,
      note: other ? trimmedNote : undefined,
    });
    return result.id;
  };

  /**
   * Book or change locally without a backend (demo mode).
   * @returns The booking ID.
   */
  const saveInDemo = async (): Promise<string> => {
    await new Promise((resolve) => setTimeout(resolve, DEMO_DELAY_MS));
    return changing?.id ?? crypto.randomUUID();
  };

  /** Validate, book (or change) once, and tell the chat. */
  const confirm = async () => {
    if (submitting.current || confirmation) return;
    if (!slots.includes(time)) {
      setError("Choose an available time before confirming.");
      return;
    }
    if (!noteValid) {
      setError("Tell us briefly what you'd like to discuss.");
      return;
    }
    if (!changing && activeCount >= MAX_ACTIVE_BOOKINGS) {
      setError(
        `You can have up to ${MAX_ACTIVE_BOOKINGS} appointments in the next ${LIMIT_WINDOW_DAYS} days. Cancel or change one to book another.`,
      );
      return;
    }
    submitting.current = true;
    setPending(true);
    setError(null);
    const currentGeneration = generation.current;
    const previous = changing;
    try {
      const id = BACKEND_ENABLED ? await saveOnBackend() : await saveInDemo();
      if (currentGeneration !== generation.current) return;
      const booking: DemoBooking = {
        id,
        branch: branchById(branchId),
        date,
        time,
        purpose,
        timezone: "America/Toronto",
        status: "simulated_confirmed",
        note: other ? trimmedNote : undefined,
      };
      setConfirmation(booking);
      requestId.current = null; // the next booking is a new attempt
      setReloadCount((count) => count + 1); // refresh which times are free
      if (previous) {
        setBookings((list) => list.map((item) => (item.id === id ? booking : item)));
        setChangingId(null);
        setLastAction("changed");
        onChange(booking, previous);
      } else {
        setBookings((list) => [...list, booking]);
        setLastAction("booked");
        onConfirm(booking);
      }
    } catch (caught) {
      if (currentGeneration !== generation.current) return;
      const apiError = caught instanceof AppointmentApiError ? caught : null;
      setError(apiError?.message ?? GENERIC_ERROR);
      if (apiError?.code === "slot_taken") {
        setTime("");
        requestId.current = null;
        setReloadCount((count) => count + 1);
      }
      if (
        previous &&
        (apiError?.code === "booking_not_found" ||
          apiError?.code === "booking_cancelled")
      ) {
        // The booking being changed no longer exists: drop it and start a fresh booking.
        setBookings((list) => list.filter((item) => item.id !== previous.id));
        setChangingId(null);
        setError("That appointment no longer exists. You can book a new time instead.");
      }
      if (apiError?.code === "session_expired") {
        sessionId.current = null;
        rememberSession(null);
        requestId.current = null;
        if (previous) {
          setBookings([]);
          setChangingId(null);
          setError("Your saved appointments have expired. You can book a new time.");
        }
      }
    } finally {
      if (currentGeneration === generation.current) {
        setPending(false);
        submitting.current = false;
      }
    }
  };

  /** Leave the confirmation screen and start a fresh booking (keeps branch, date and purpose). */
  const bookAnother = () => {
    setConfirmation(null);
    setChangingId(null);
    setTime("");
    setError(null);
    requestId.current = null;
  };

  /**
   * Start changing an existing booking: the form opens with its branch, date and purpose.
   * @param id Booking ID to change.
   */
  const startChange = (id: string) => {
    const target = bookings.find((item) => item.id === id);
    if (!target || target.status !== "simulated_confirmed") return;
    setChangingId(id);
    setBranchId(target.branch.id);
    setDate(target.date);
    setPurpose(target.purpose);
    setOther(Boolean(target.note));
    setNote(target.note ?? "");
    setTime("");
    setConfirmation(null);
    setError(null);
    requestId.current = null;
  };

  /** Stop changing and keep the original appointment. */
  const stopChange = () => {
    setChangingId(null);
    setTime("");
    setError(null);
    requestId.current = null;
  };

  /**
   * Cancel one booking on the backend (or locally in demo mode) and tell the chat.
   * @param id Booking ID to cancel.
   */
  const cancel = async (id: string) => {
    const target = bookings.find((item) => item.id === id);
    if (!target || target.status === "simulated_cancelled" || cancellingId) return;
    setCancellingId(id);
    setCancelError(null);
    const currentGeneration = generation.current;
    try {
      if (BACKEND_ENABLED && sessionId.current) {
        await cancelBooking({
          sessionId: sessionId.current,
          requestId: crypto.randomUUID(),
          bookingId: id,
        });
      } else {
        await new Promise((resolve) => setTimeout(resolve, DEMO_DELAY_MS));
      }
    } catch (caught) {
      const apiError = caught instanceof AppointmentApiError ? caught : null;
      // Already cancelled, or the backend no longer has it (e.g. demo data was reset):
      // treat it as gone. Anything else: show the error.
      const gone = ["already_cancelled", "booking_not_found", "session_expired"];
      if (!gone.includes(apiError?.code ?? "")) {
        if (currentGeneration === generation.current) {
          setCancelError(
            apiError?.message ??
              "We couldn't cancel that appointment. Please try again.",
          );
          setCancellingId(null);
        }
        return;
      }
    }
    if (currentGeneration !== generation.current) return;
    const cancelled: DemoBooking = { ...target, status: "simulated_cancelled" };
    // Cancelled bookings disappear from the view (the backend still keeps the record).
    const remaining = bookings.filter((item) => item.id !== id);
    const next = remaining.at(-1) ?? null;
    setBookings(remaining);
    if (confirmation?.id === id) setConfirmation(null);
    if (changingId === id) setChangingId(null);
    setCancellingId(null);
    setReloadCount((count) => count + 1); // the freed slot shows up again
    onCancel(cancelled, next);
  };

  /**
   * Pick a branch; clears the chosen time.
   * @param value Branch ID.
   */
  const chooseBranch = (value: string) => change(() => setBranchId(value));

  /**
   * Pick a date; clears the chosen time.
   * @param value Date as YYYY-MM-DD.
   */
  const chooseDate = (value: string) => change(() => setDate(value));

  /**
   * Pick what brings them in. "Other" is sent as a general appointment with a short note.
   * @param value A bookable task ID or "other".
   */
  const choosePurpose = (value: PurposeChoice) =>
    change(() => {
      setOther(value === "other");
      setPurpose(value === "other" ? "general" : value);
    });

  /**
   * Type the "Other" description (capped at the backend's limit).
   * @param value What they'd like to discuss.
   */
  const chooseNote = (value: string) => {
    setNote(value.slice(0, NOTE_MAX_LENGTH));
    setError(null);
    requestId.current = null;
  };

  /**
   * Pick a time slot. A new time means a new attempt (new requestId).
   * @param value Time label such as "14:00".
   */
  const chooseTime = (value: string) => {
    setTime(value);
    setError(null);
    requestId.current = null;
  };

  return {
    branchId,
    date,
    time,
    purpose,
    purposeChoice: (other ? "other" : purpose) as PurposeChoice,
    note,
    noteValid,
    confirmation,
    lastAction,
    bookings,
    hasActive: activeCount > 0,
    atLimit: activeCount >= MAX_ACTIVE_BOOKINGS,
    changing,
    cancellingId,
    cancelError,
    pending,
    error,
    slots,
    slotsLoading,
    slotsError,
    confirm,
    cancel,
    bookAnother,
    startChange,
    stopChange,
    reset,
    prefill,
    setBranch: chooseBranch,
    setDate: chooseDate,
    setPurpose: choosePurpose,
    setNote: chooseNote,
    setTime: chooseTime,
  };
}
