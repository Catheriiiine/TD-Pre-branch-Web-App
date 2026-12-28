"use client";

import { CalendarDays, X } from "lucide-react";
import {
  AppointmentForm,
  type AppointmentState,
} from "@/components/appointments/AppointmentForm";
import { BookingConfirmation } from "@/components/appointments/BookingConfirmation";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { useMediaQuery } from "@/hooks/useMediaQuery";

/** Shows the appointment form or confirmation in the responsive panel. */
export function AppointmentPanel({
  open,
  onClose,
  booking,
  disabled,
}: {
  open: boolean;
  onClose: () => void;
  booking: AppointmentState;
  disabled: boolean;
}) {
  const mobile = useMediaQuery("(max-width: 1023px)");
  const formId = "simulated-appointment-form";
  const body = (
    <>
      <div
        key={booking.confirmation ? "summary" : "form"}
        className="chat-scroll min-h-0 flex-1 overflow-y-auto p-4"
      >
        {booking.confirmation ? (
          <BookingConfirmation booking={booking.confirmation} />
        ) : (
          <AppointmentForm id={formId} booking={booking} disabled={disabled} />
        )}
      </div>
      <footer className="shrink-0 border-t border-line bg-white px-4 py-3">
        {!booking.confirmation && booking.error && (
          <p role="alert" className="mb-2 text-support text-error">
            {booking.error}
          </p>
        )}
        {booking.confirmation ? (
          <Button className="w-full" onClick={onClose}>
            Back to conversation
          </Button>
        ) : (
          <Button
            type="submit"
            form={formId}
            className="w-full"
            disabled={booking.pending || disabled}
          >
            {booking.pending
              ? "Preparing your confirmation…"
              : "Confirm simulated booking"}
          </Button>
        )}
      </footer>
    </>
  );
  if (mobile)
    return (
      <Dialog
        open={open}
        onOpenChange={(value) => {
          if (!value) onClose();
        }}
      >
        <DialogContent
          sheet
          className="flex flex-col overflow-hidden p-0"
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            document.getElementById("chat-message")?.focus();
          }}
        >
          <div className="shrink-0 border-b border-line px-4 py-3">
            <DialogTitle className="pr-10 text-[22px] leading-[31px] font-medium text-heading">
              Plan a branch visit
            </DialogTitle>
            <DialogDescription className="mt-2 text-support leading-5 text-muted">
              Fictional branches. Simulated appointments.
            </DialogDescription>
          </div>
          {body}
        </DialogContent>
      </Dialog>
    );
  if (!open) return null;
  return (
    <Card
      className="flex min-h-0 min-w-0 flex-col overflow-hidden rounded-sm"
      role="region"
      aria-label="Appointment booking"
    >
      <div className="flex shrink-0 items-start justify-between gap-3 border-b border-line bg-white px-4 py-3">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-medium text-heading">
            <CalendarDays
              size={18}
              className="shrink-0 text-primary"
              aria-hidden="true"
            />
            Plan a branch visit
          </h2>
          <p className="mt-1.5 text-support leading-5 text-muted">
            Fictional branches. Simulated appointments.
          </p>
        </div>
        <Button
          size="icon"
          variant="ghost"
          className="-mr-2 -mt-1 size-11 shrink-0"
          onClick={onClose}
          aria-label="Close appointment panel"
        >
          <X size={16} />
        </Button>
      </div>
      {body}
    </Card>
  );
}
