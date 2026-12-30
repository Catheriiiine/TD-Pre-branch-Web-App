import { getTask } from "@/lib/demo/scenarios";
import type { DemoBooking, TaskId } from "@/types/demo";

/** What the dropdown stores: a bookable task, or "other" (sent as a general appointment with a note). */
export type PurposeChoice = TaskId | "other";

/** Options for "What brings you in?". Values match the bookable knowledge-base records. */
export const PURPOSE_OPTIONS: { value: PurposeChoice; label: string }[] = [
  { value: "chequing", label: "Open a chequing account" },
  { value: "debit", label: "Replace a debit card" },
  { value: "tfsa", label: "Open or ask about a TFSA" },
  { value: "general", label: "General banking question" },
  { value: "other", label: "Other" },
];

/** Longest "Other" description the backend accepts. */
export const NOTE_MAX_LENGTH = 200;
/** Shortest "Other" description we accept, so the branch knows what it's about. */
export const NOTE_MIN_LENGTH = 3;

/**
 * Human label for a booking's purpose, e.g. "Open a TFSA" or "Other: Joint account question".
 * @param booking The booking (or just its purpose and note).
 * @param booking.purpose Frontend task ID.
 * @param booking.note Free-text topic for "Other".
 * @returns The label to show.
 */
export function purposeLabel(booking: Pick<DemoBooking, "purpose" | "note">): string {
  if (booking.note) return `Other: ${booking.note}`;
  return (
    PURPOSE_OPTIONS.find((option) => option.value === booking.purpose)?.label ??
    getTask(booking.purpose).title
  );
}
