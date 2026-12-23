"use client";

import { useEffect, useRef, useState } from "react";
import {
  AppointmentApiError,
  BACKEND_ENABLED,
  BOOKABLE_PURPOSES,
  createBooking,
  createSession,
  fetchSlots,
  type ApiSlot,
} from "@/lib/api/appointments";
import { demoBranches, demoTimes } from "@/lib/demo/appointments";
import { firstDemoDate } from "@/lib/dates";
import type { DemoBooking, TaskId } from "@/types/demo";

const DEMO_DELAY_MS = 400;
const GENERIC_ERROR = "We couldn't confirm that booking. Please try again.";

/**
 * Keep only purposes the backend can book; anything else becomes a general appointment.
 * @param value Frontend task ID.
 * @returns A bookable task ID.
 */
function toBookable(value: TaskId): TaskId {
  return BOOKABLE_PURPOSES[value] ? value : "general";
}

/**
 * Booking-panel state. Uses the FastAPI backend when NEXT_PUBLIC_API_BASE_URL is set,
 * otherwise the local demo times.
 * @param onConfirm Called once per confirmed booking so the chat can acknowledge it.
 * @returns Form values, slots, status flags, and actions for the panel.
 */
export function useAppointmentBooking(onConfirm: (booking: DemoBooking) => void) {
  const [branchId, setBranchId] = useState(demoBranches[0].id);
  const [date, setDate] = useState(firstDemoDate);
  const [time, setTime] = useState("");
  const [purpose, setPurpose] = useState<TaskId>("general");
  const [confirmation, setConfirmation] = useState<DemoBooking | null>(null);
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

  /** Clear the panel and forget the backend session (used by "New conversation"). */
  const reset = () => {
    generation.current += 1;
    submitting.current = false;
    sessionId.current = null;
    requestId.current = null;
    setBranchId(demoBranches[0].id);
    setDate(firstDemoDate());
    setTime("");
    setPurpose("general");
    setConfirmation(null);
    setError(null);
    setPending(false);
  };

  /**
   * Pre-select the purpose the chat is talking about.
   * @param value Task ID from the chat.
   */
  const prefill = (value: TaskId) => {
    const next = toBookable(value);
    if (next !== purpose && !submitting.current) {
      setPurpose(next);
      setTime("");
      setConfirmation(null);
      setError(null);
      requestId.current = null;
    }
  };

  /**
   * Confirm on the backend. The same requestId is reused on retry, so a double-click books once.
   * @returns The backend booking ID.
   */
  const bookOnBackend = async (): Promise<string> => {
    const slot = apiSlots.find((item) => item.label === time);
    if (!slot)
      throw new AppointmentApiError(
        "invalid_slot",
        "Choose an available time before confirming.",
      );
    sessionId.current ??= await createSession();
    requestId.current ??= crypto.randomUUID();
    const result = await createBooking({
      sessionId: sessionId.current,
      requestId: requestId.current,
      branchId,
      slotId: slot.id,
      purpose,
    });
    return result.id;
  };

  /**
   * Confirm locally without a backend (demo mode).
   * @returns A random local booking ID.
   */
  const bookInDemo = async (): Promise<string> => {
    await new Promise((resolve) => setTimeout(resolve, DEMO_DELAY_MS));
    return crypto.randomUUID();
  };

  /** Validate, confirm once, and tell the chat. */
  const confirm = async () => {
    if (submitting.current || confirmation) return;
    if (!slots.includes(time)) {
      setError("Choose an available time before confirming.");
      return;
    }
    submitting.current = true;
    setPending(true);
    setError(null);
    const currentGeneration = generation.current;
    try {
      const id = BACKEND_ENABLED ? await bookOnBackend() : await bookInDemo();
      if (currentGeneration !== generation.current) return;
      const booking: DemoBooking = {
        id,
        branch: demoBranches.find((branch) => branch.id === branchId)!,
        date,
        time,
        purpose,
        timezone: "America/Toronto",
        status: "simulated_confirmed",
      };
      setConfirmation(booking);
      onConfirm(booking);
    } catch (caught) {
      if (currentGeneration !== generation.current) return;
      const apiError = caught instanceof AppointmentApiError ? caught : null;
      setError(apiError?.message ?? GENERIC_ERROR);
      if (apiError?.code === "slot_taken") {
        setTime("");
        requestId.current = null;
        setReloadCount((count) => count + 1);
      }
      if (apiError?.code === "session_expired") {
        sessionId.current = null;
        requestId.current = null;
      }
    } finally {
      if (currentGeneration === generation.current) {
        setPending(false);
        submitting.current = false;
      }
    }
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
   * Pick an appointment purpose; clears the chosen time.
   * @param value Frontend task ID.
   */
  const choosePurpose = (value: TaskId) => change(() => setPurpose(value));

  /**
   * Pick a time slot. A new time means a new booking attempt (new requestId).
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
    confirmation,
    pending,
    error,
    slots,
    slotsLoading,
    slotsError,
    confirm,
    reset,
    prefill,
    setBranch: chooseBranch,
    setDate: chooseDate,
    setPurpose: choosePurpose,
    setTime: chooseTime,
  };
}
