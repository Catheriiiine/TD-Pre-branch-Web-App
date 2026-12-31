import { CalendarX2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { formatBookingDate } from "@/lib/dates";
import { purposeLabel } from "@/lib/purposes";
import type { AppointmentState } from "@/components/appointments/AppointmentForm";

/**
 * Every simulated appointment made in this conversation, with a Cancel button for active ones.
 * @param props Component props.
 * @param props.booking State and actions from useAppointmentBooking.
 * @returns The list, or nothing when there are no bookings yet.
 */
export function BookingList({ booking }: { booking: AppointmentState }) {
  if (!booking.bookings.length) return null;
  return (
    <section
      id="your-appointments"
      tabIndex={-1}
      aria-label="Your appointments"
      className="mt-6 scroll-mt-28 rounded-lg border-t border-line pt-5 outline-none transition-shadow"
    >
      <h3 className="field-label">Your appointments</h3>
      <p className="-mt-1 mb-2 text-[10px] text-muted">
        Saved for this browser · up to 3 in the next 15 days
      </p>
      {booking.cancelError && (
        <p role="alert" className="mb-2 text-xs text-red-700">
          {booking.cancelError}
        </p>
      )}
      <ul className="space-y-2">
        {booking.bookings.map((item) => {
          const cancelled = item.status === "simulated_cancelled";
          return (
            <li
              key={item.id}
              className={`flex items-center justify-between gap-3 rounded-lg border border-line p-3 text-xs ${
                cancelled ? "bg-surface text-muted" : "bg-white"
              }`}
            >
              <div>
                <p
                  className={`font-semibold ${cancelled ? "line-through" : "text-ink"}`}
                >
                  {item.branch.name} · {item.time}
                </p>
                <p className="mt-0.5 text-muted">
                  {formatBookingDate(item.date)} · {purposeLabel(item)}
                </p>
              </div>
              {cancelled ? (
                <span className="flex items-center gap-1 text-[10px] text-muted">
                  <CalendarX2 size={12} />
                  Cancelled
                </span>
              ) : (
                <div className="flex shrink-0 gap-1.5">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={
                      booking.cancellingId !== null || booking.changing?.id === item.id
                    }
                    onClick={() => booking.startChange(item.id)}
                    aria-label={`Change ${item.branch.name} at ${item.time} on ${formatBookingDate(item.date)}`}
                  >
                    {booking.changing?.id === item.id ? "Changing…" : "Change"}
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={booking.cancellingId !== null}
                    onClick={() => void booking.cancel(item.id)}
                    aria-label={`Cancel ${item.branch.name} at ${item.time} on ${formatBookingDate(item.date)}`}
                  >
                    {booking.cancellingId === item.id ? "Cancelling…" : "Cancel"}
                  </Button>
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
