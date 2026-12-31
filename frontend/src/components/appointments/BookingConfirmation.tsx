import { CalendarDays, Check, MapPin } from "lucide-react";
import { Button } from "@/components/ui/button";
import { formatBookingDate } from "@/lib/dates";
import { purposeLabel } from "@/lib/purposes";

/** How many characters of the booking ID to show as the demo reference. */
const REFERENCE_LENGTH = 8;
import type { DemoBooking } from "@/types/demo";

/**
 * Confirmation screen shown right after a booking.
 * @param props Component props.
 * @param props.booking The booking just confirmed.
 * @param props.onClose Returns to the conversation.
 * @param props.onBookAnother Starts a new booking in the panel.
 * @returns The confirmation view.
 */
export function BookingConfirmation({ booking, onClose, onBookAnother, changed = false, atLimit = false }: { booking: DemoBooking; onClose: () => void; onBookAnother: () => void; changed?: boolean; atLimit?: boolean }) {
  return <div>
    <div role="status" className="mb-6 text-center"><span className="mx-auto mb-4 flex size-14 items-center justify-center rounded-full bg-[#eaf2e3] text-primary"><Check size={26} /></span><h3 className="text-lg font-semibold tracking-tight text-ink">{changed ? "Your demo visit is updated." : "Your demo visit is planned."}</h3><p className="mt-2 text-xs leading-5 text-muted">A little preparation goes a long way.<br />This is a simulation, not a real booking.</p></div>
    <div className="space-y-4 rounded-xl border border-line bg-[#fafbf8] p-4">
      <div className="flex gap-3"><MapPin size={17} className="mt-0.5 shrink-0 text-primary" /><div><p className="text-sm font-semibold">{booking.branch.name}</p><p className="mt-1 text-xs leading-5 text-muted">{booking.branch.address}<br />Fictional branch</p></div></div>
      <div className="flex gap-3"><CalendarDays size={17} className="mt-0.5 shrink-0 text-primary" /><div><p className="text-xs font-semibold">{formatBookingDate(booking.date)}</p><p className="mt-1 text-xs text-muted">{booking.time} · 30 minutes · Toronto time</p></div></div>
      <p className="border-t border-line pt-3 text-xs leading-5 text-muted">Purpose: <span className="font-medium text-ink">{purposeLabel(booking)}</span></p>
    </div>
    <p className="my-5 text-xs leading-6 text-muted">Your sample preparation checklist is ready in the conversation. Your appointments are saved, so they are still here if you refresh.</p>
    <Button className="w-full text-xs" onClick={onClose}>Back to conversation</Button>
    <Button variant="outline" className="mt-2 w-full text-xs" onClick={onBookAnother} disabled={atLimit}>Book another appointment</Button>
    {atLimit && <p className="mt-2 text-center text-[10px] text-muted">You have 3 appointments in the next 15 days. Cancel or change one to book another.</p>}
    <p className="mt-4 text-center text-[10px] text-muted">Demo reference: {booking.id.slice(0, REFERENCE_LENGTH).toUpperCase()}</p>
  </div>;
}
