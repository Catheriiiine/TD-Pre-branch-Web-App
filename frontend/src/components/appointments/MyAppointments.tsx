"use client";

import { useEffect, useId, useRef, useState } from "react";
import { CalendarCheck2, CalendarPlus, ChevronDown, MapPin } from "lucide-react";
import { Button } from "@/components/ui/button";
import { formatBookingDate } from "@/lib/dates";
import { purposeLabel } from "@/lib/purposes";
import type { DemoBooking } from "@/types/demo";

/**
 * Always-visible "My appointments" button for the top-right of the header.
 * Shows how many appointments are booked and the next one; opens a list on click.
 * @param props Component props.
 * @param props.bookings Active (not cancelled) bookings.
 * @param props.onManage Opens the booking panel at the "Your appointments" list.
 * @param props.onChange Opens the booking panel in change mode for one booking.
 * @param props.onCancel Cancels one booking.
 * @param props.cancellingId The booking currently being cancelled, if any.
 * @returns The header button and its dropdown.
 */
export function MyAppointments({
  bookings,
  onManage,
  onChange,
  onCancel,
  cancellingId,
}: {
  bookings: DemoBooking[];
  onManage: () => void;
  onChange: (id: string) => void;
  onCancel: (id: string) => void;
  cancellingId: string | null;
}) {
  const [open, setOpen] = useState(false);
  const wrapper = useRef<HTMLDivElement>(null);
  const listId = useId();
  const upcoming = [...bookings].sort((a, b) =>
    `${a.date}T${a.time}`.localeCompare(`${b.date}T${b.time}`),
  );
  const next = upcoming[0];

  // Close on Escape or a click outside.
  useEffect(() => {
    if (!open) return;
    /**
     * Close when Escape is pressed.
     * @param event Keyboard event.
     */
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    /**
     * Close when clicking outside the dropdown.
     * @param event Mouse event.
     */
    const onClick = (event: MouseEvent) => {
      if (!wrapper.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onClick);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onClick);
    };
  }, [open]);

  /** Close the dropdown and jump to "Your appointments" in the booking panel. */
  const manage = () => {
    setOpen(false);
    onManage();
  };

  /**
   * Close the dropdown and jump to the form, ready to change this booking.
   * @param id Booking ID.
   */
  const change = (id: string) => {
    setOpen(false);
    onChange(id);
  };

  return (
    <div ref={wrapper} className="relative">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={listId}
        aria-label={`My appointments: ${bookings.length} booked${
          next ? `, next on ${formatBookingDate(next.date)} at ${next.time}` : ""
        }`}
        onClick={() => setOpen((value) => !value)}
        className={`flex h-10 items-center gap-2 rounded-full border px-3 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary ${
          bookings.length
            ? "border-primary bg-primary text-white hover:bg-primary/90"
            : "border-line bg-white text-ink hover:border-primary/50"
        }`}
      >
        <CalendarCheck2 size={17} className="shrink-0" />
        <span className="hidden flex-col leading-tight md:flex">
          <span className="text-[11px] font-semibold">My appointments</span>
          <span
            className={`text-[10px] ${bookings.length ? "text-white/85" : "text-muted"}`}
          >
            {next
              ? `Next: ${formatBookingDate(next.date)} · ${next.time}`
              : "None booked yet"}
          </span>
        </span>
        <span
          className={`flex size-5 items-center justify-center rounded-full text-[10px] font-bold ${
            bookings.length ? "bg-white text-primary" : "bg-surface text-muted"
          }`}
        >
          {bookings.length}
        </span>
        <ChevronDown
          size={13}
          className={`shrink-0 transition-transform ${open ? "rotate-180" : ""}`}
        />
      </button>

      {open && (
        <div
          id={listId}
          role="region"
          aria-label="My appointments list"
          className="absolute right-0 top-full z-50 mt-2 w-[min(320px,calc(100vw-2.5rem))] rounded-xl border border-line bg-white p-3 shadow-[0_12px_32px_-12px_rgba(33,60,33,.35)]"
        >
          <p className="px-1 pb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
            Your simulated appointments
          </p>
          {upcoming.length ? (
            <ul className="space-y-1.5">
              {upcoming.map((item) => (
                <li key={item.id} className="rounded-lg bg-[#f7f9f3] p-2.5 text-xs">
                  <p className="font-semibold text-ink">
                    {formatBookingDate(item.date)} · {item.time}
                  </p>
                  <p className="mt-0.5 flex items-center gap-1 text-muted">
                    <MapPin size={11} className="shrink-0" />
                    {item.branch.name}
                  </p>
                  <p className="mt-0.5 truncate text-muted">{purposeLabel(item)}</p>
                  <div className="mt-2 flex gap-1.5">
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-7 flex-1 bg-white text-[11px]"
                      disabled={cancellingId !== null}
                      onClick={() => change(item.id)}
                      aria-label={`Change ${item.branch.name} at ${item.time} on ${formatBookingDate(item.date)}`}
                    >
                      Change
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-7 flex-1 bg-white text-[11px]"
                      disabled={cancellingId !== null}
                      onClick={() => onCancel(item.id)}
                      aria-label={`Cancel ${item.branch.name} at ${item.time} on ${formatBookingDate(item.date)}`}
                    >
                      {cancellingId === item.id ? "Cancelling…" : "Cancel"}
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="rounded-lg bg-surface p-3 text-xs leading-5 text-muted">
              No appointments yet. Book a simulated branch visit in a few steps.
            </p>
          )}
          <Button className="mt-3 w-full text-xs" onClick={manage}>
            {upcoming.length ? (
              "Go to my appointments"
            ) : (
              <>
                <CalendarPlus size={14} />
                Book a visit
              </>
            )}
          </Button>
        </div>
      )}
    </div>
  );
}
