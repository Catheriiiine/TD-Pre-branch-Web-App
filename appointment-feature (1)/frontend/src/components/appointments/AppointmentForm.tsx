"use client";

import { useState } from "react";
import { CalendarDays, Clock3, Info, MapPin } from "lucide-react";
import { Button } from "@/components/ui/button";
import { demoBranches } from "@/lib/demo/appointments";
import { getTask, tasks } from "@/lib/demo/scenarios";
import { addDays, formatBookingDate, localDemoDate } from "@/lib/dates";
import { BOOKABLE_PURPOSES } from "@/lib/api/appointments";
import type { useAppointmentBooking } from "@/hooks/useAppointmentBooking";
import type { TaskId } from "@/types/demo";

export type AppointmentState = ReturnType<typeof useAppointmentBooking>;

/** How many days ahead the date picker allows (matches backend horizon_days). */
const BOOKING_HORIZON_DAYS = 14;

/** The three screens from the team flow diagram: branch → date and time → review and confirm. */
const STEPS = [
  { id: "branch", label: "Branch" },
  { id: "time", label: "Date & time" },
  { id: "review", label: "Review" },
] as const;

type StepId = (typeof STEPS)[number]["id"];

/**
 * Three-step booking flow for a simulated appointment.
 * Choices live in useAppointmentBooking, so closing the panel keeps them.
 * @param props Component props.
 * @param props.booking State and actions from useAppointmentBooking.
 * @param props.disabled Disables the form while the chat is busy.
 * @returns The booking flow.
 */
export function AppointmentForm({
  booking,
  disabled,
}: {
  booking: AppointmentState;
  disabled: boolean;
}) {
  const [step, setStep] = useState<StepId>("branch");
  const branch = demoBranches.find((item) => item.id === booking.branchId)!;
  const stepIndex = STEPS.findIndex((item) => item.id === step);
  const busy = booking.pending || disabled;

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        // Enter on an earlier screen moves forward instead of booking.
        if (step === "branch") setStep("time");
        else if (step === "time" && booking.time) setStep("review");
        else if (step === "review") void booking.confirm();
      }}
    >
      <ol className="mb-5 grid grid-cols-3 gap-2" aria-label="Booking steps">
        {STEPS.map((item, index) => (
          <li
            key={item.id}
            aria-current={item.id === step ? "step" : undefined}
            className={`border-t-2 pt-2 text-[10px] font-medium ${
              index <= stepIndex
                ? "border-primary text-primary"
                : "border-line text-muted"
            }`}
          >
            {index + 1}. {item.label}
          </li>
        ))}
      </ol>

      <fieldset disabled={busy} className="space-y-5 disabled:opacity-60">
        {step === "branch" && (
          <>
            <div>
              <label className="field-label" htmlFor="appointment-purpose">
                What brings you in?
              </label>
              <select
                id="appointment-purpose"
                value={booking.purpose}
                onChange={(event) => booking.setPurpose(event.target.value as TaskId)}
                className="form-control"
              >
                {tasks
                  .filter((task) => BOOKABLE_PURPOSES[task.id])
                  .map((task) => (
                    <option key={task.id} value={task.id}>
                      {task.title}
                    </option>
                  ))}
              </select>
            </div>
            <div>
              <label className="field-label" htmlFor="appointment-branch">
                Choose a branch
              </label>
              <select
                id="appointment-branch"
                value={booking.branchId}
                onChange={(event) => booking.setBranch(event.target.value)}
                className="form-control"
              >
                {demoBranches.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name} · {item.neighbourhood}
                  </option>
                ))}
              </select>
              <p className="mt-2 flex items-start gap-1.5 text-[10px] leading-5 text-muted">
                <MapPin size={12} className="mt-1 shrink-0" />
                {branch.address}
                <br />
                Fictional location
              </p>
            </div>
            <Button type="submit" className="w-full text-xs">
              Next: choose a time
            </Button>
          </>
        )}

        {step === "time" && (
          <>
            <div>
              <label
                className="field-label flex items-center gap-1.5"
                htmlFor="appointment-date"
              >
                <CalendarDays size={13} />
                Choose a date
              </label>
              <input
                id="appointment-date"
                type="date"
                value={booking.date}
                min={addDays(localDemoDate(), 1)}
                max={addDays(localDemoDate(), BOOKING_HORIZON_DAYS)}
                onChange={(event) => booking.setDate(event.target.value)}
                required
                className="form-control"
              />
              <p className="mt-1.5 text-[10px] text-muted">
                Weekdays in the next 14 days.
              </p>
            </div>
            <fieldset>
              <legend className="field-label flex items-center gap-1.5">
                <Clock3 size={13} />
                Available times{" "}
                <span className="ml-1 font-normal text-muted">Toronto time</span>
              </legend>
              {booking.slotsLoading ? (
                <p
                  role="status"
                  className="rounded-lg bg-surface p-3 text-xs leading-5 text-muted"
                >
                  Loading available times…
                </p>
              ) : booking.slotsError ? (
                <p
                  role="alert"
                  className="rounded-lg bg-red-50 p-3 text-xs leading-5 text-red-800"
                >
                  {booking.slotsError}
                </p>
              ) : booking.slots.length ? (
                <div className="grid grid-cols-3 gap-2">
                  {booking.slots.map((slot) => (
                    <label key={slot} className="relative block cursor-pointer">
                      <input
                        type="radio"
                        name="appointment-time"
                        value={slot}
                        checked={booking.time === slot}
                        onChange={() => booking.setTime(slot)}
                        className="peer absolute inset-0 z-10 size-full cursor-pointer opacity-0"
                      />
                      <span className="flex h-10 items-center justify-center rounded-lg border border-line text-xs font-medium text-muted transition-colors peer-hover:border-primary/50 peer-checked:border-primary peer-checked:bg-primary peer-checked:text-white peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-primary">
                        {slot}
                      </span>
                    </label>
                  ))}
                </div>
              ) : (
                <p
                  role="status"
                  className="rounded-lg bg-surface p-3 text-xs leading-5 text-muted"
                >
                  No sample times for this date. Choose a weekday within the next 14
                  days.
                </p>
              )}
            </fieldset>
            <div className="flex gap-2">
              <Button
                type="button"
                variant="outline"
                className="flex-1 text-xs"
                onClick={() => setStep("branch")}
              >
                Back
              </Button>
              <Button type="submit" className="flex-1 text-xs" disabled={!booking.time}>
                Next: review
              </Button>
            </div>
          </>
        )}

        {step === "review" && (
          <>
            <dl className="space-y-3 rounded-xl border border-line bg-[#fafbf8] p-4 text-xs">
              <div>
                <dt className="text-muted">Purpose</dt>
                <dd className="font-semibold text-ink">
                  {getTask(booking.purpose).title}
                </dd>
              </div>
              <div>
                <dt className="text-muted">Branch</dt>
                <dd className="font-semibold text-ink">{branch.name}</dd>
                <dd className="text-muted">{branch.address}</dd>
              </div>
              <div>
                <dt className="text-muted">When</dt>
                <dd className="font-semibold text-ink">
                  {formatBookingDate(booking.date)} at {booking.time}
                </dd>
                <dd className="text-muted">30 minutes · Toronto time</dd>
              </div>
            </dl>
            <div className="flex gap-2 rounded-lg bg-[#f5f6ef] p-3 text-[10px] leading-[1.7] text-muted">
              <Info size={13} className="mt-0.5 shrink-0" />
              <p>
                This is a simulated appointment. No branch will be contacted and no real
                time will be reserved.
              </p>
            </div>
            {booking.error && (
              <p role="alert" className="text-xs text-red-700">
                {booking.error}
              </p>
            )}
            <div className="flex gap-2">
              <Button
                type="button"
                variant="outline"
                className="flex-1 text-xs"
                onClick={() => setStep("time")}
              >
                Back
              </Button>
              <Button type="submit" className="flex-1 text-xs" disabled={busy}>
                {booking.pending ? "Confirming…" : "Confirm simulated booking"}
              </Button>
            </div>
          </>
        )}
      </fieldset>
    </form>
  );
}
