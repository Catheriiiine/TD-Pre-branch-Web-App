import { CalendarDays, Check, MapPin } from "lucide-react";
import { formatBookingDate } from "@/lib/dates";
import { getTask } from "@/lib/demo/scenarios";
import type { DemoBooking } from "@/types/demo";

import { BOOKING_REFERENCE_LENGTH } from "@/lib/demo/appointments";

/** Displays the details and preparation checklist for a simulated booking. */
export function BookingConfirmation({ booking }: { booking: DemoBooking }) {
  return (
    <div>
      <div role="status" className="mb-6 text-center">
        <span className="mx-auto mb-4 flex size-14 items-center justify-center rounded-full bg-selected text-primary">
          <Check size={24} />
        </span>
        <h3 className="text-lg font-medium text-heading">
          Your demo visit is planned.
        </h3>
        <p className="mt-2 text-support leading-5 text-muted">
          A little preparation goes a long way.
          <br />
          This is a simulation, not a real booking.
        </p>
      </div>
      <div className="space-y-4 rounded-sm border border-line bg-highlight p-4">
        <div className="flex gap-3">
          <MapPin size={18} className="mt-0.5 shrink-0 text-primary" />
          <div>
            <p className="text-body font-semibold">{booking.branch.name}</p>
            <p className="mt-1 text-support leading-5 text-muted">
              {booking.branch.address}
              <br />
              Fictional branch
            </p>
          </div>
        </div>
        <div className="flex gap-3">
          <CalendarDays size={18} className="mt-0.5 shrink-0 text-primary" />
          <div>
            <p className="text-support font-semibold">
              {formatBookingDate(booking.date)}
            </p>
            <p className="mt-1 text-support text-muted">
              {booking.time} · 30 minutes · Toronto time
            </p>
          </div>
        </div>
        <p className="border-t border-line pt-3 text-support leading-5 text-muted">
          Purpose:{" "}
          <span className="font-medium text-ink">{getTask(booking.purpose).title}</span>
        </p>
      </div>
      <p className="my-5 text-support leading-6 text-muted">
        Your sample preparation checklist is ready in the conversation. This
        confirmation disappears when you refresh the page.
      </p>
      <p className="mt-4 text-center text-support text-muted">
        Demo reference: {booking.id.slice(0, BOOKING_REFERENCE_LENGTH).toUpperCase()}
      </p>
    </div>
  );
}
