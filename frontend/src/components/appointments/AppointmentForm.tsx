"use client";

import { useState } from "react";
import {
  ArrowRight,
  CalendarDays,
  Clock3,
  Info,
  MapPin,
  PencilLine,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { demoBranches } from "@/lib/demo/appointments";
import { addDays, formatBookingDate, localDemoDate } from "@/lib/dates";
import {
  NOTE_MAX_LENGTH,
  NOTE_MIN_LENGTH,
  PURPOSE_OPTIONS,
  purposeLabel,
  type PurposeChoice,
} from "@/lib/purposes";
import type { useAppointmentBooking } from "@/hooks/useAppointmentBooking";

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
  const changing = booking.changing;
  const blocked = !changing && booking.atLimit;

  return (
    <form
      id="appointment-form"
      tabIndex={-1}
      className="scroll-mt-28 rounded-lg outline-none transition-shadow"
      onSubmit={(event) => {
        event.preventDefault();
        // Enter on an earlier screen moves forward instead of booking.
        if (step === "branch" && !blocked && booking.noteValid) setStep("time");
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

      {changing && (
        <div className="mb-5 flex items-start justify-between gap-2 rounded-lg border border-primary/30 bg-[#f1f6ec] p-3 text-xs">
          <p className="flex items-start gap-1.5 text-ink">
            <PencilLine size={13} className="mt-0.5 shrink-0 text-primary" />
            <span>
              Changing your appointment at <strong>{changing.branch.name}</strong> on{" "}
              {formatBookingDate(changing.date)} at {changing.time}
            </span>
          </p>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            className="h-7 shrink-0 px-2 text-[10px]"
            onClick={booking.stopChange}
          >
            Keep original
          </Button>
        </div>
      )}

      <fieldset disabled={busy} className="space-y-5 disabled:opacity-60">
        {step === "branch" && (
          <>
            <div>
              <label className="field-label" htmlFor="appointment-purpose">
                What brings you in?
              </label>
              <select
                id="appointment-purpose"
                value={booking.purposeChoice}
                onChange={(event) =>
                  booking.setPurpose(event.target.value as PurposeChoice)
                }
                className="form-control"
              >
                {PURPOSE_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
            {booking.purposeChoice === "other" && (
              <div>
                <label className="field-label" htmlFor="appointment-note">
                  What would you like to discuss?
                </label>
                <textarea
                  id="appointment-note"
                  value={booking.note}
                  onChange={(event) => booking.setNote(event.target.value)}
                  maxLength={NOTE_MAX_LENGTH}
                  rows={3}
                  placeholder="For example: adding someone to my account"
                  aria-describedby="appointment-note-hint"
                  className="form-control h-auto min-h-20 resize-none py-2 leading-5"
                />
                <p
                  id="appointment-note-hint"
                  className="mt-1.5 flex justify-between gap-2 text-[10px] text-muted"
                >
                  <span>Don&apos;t include account numbers, passwords or PINs.</span>
                  <span>
                    {booking.note.length}/{NOTE_MAX_LENGTH}
                  </span>
                </p>
              </div>
            )}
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
            {blocked && (
              <p
                role="alert"
                className="rounded-lg bg-amber-50 p-3 text-xs leading-5 text-amber-900"
              >
                You already have 3 appointments in the next 15 days. Cancel or change
                one below to book another.
              </p>
            )}
            <Button
              type="submit"
              className="w-full text-xs"
              disabled={blocked || !booking.noteValid}
            >
              Next: choose a time
            </Button>
            {!booking.noteValid && (
              <p className="-mt-3 text-center text-[10px] text-muted">
                Describe your visit in at least {NOTE_MIN_LENGTH} characters to
                continue.
              </p>
            )}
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
                  {purposeLabel({
                    purpose: booking.purpose,
                    note:
                      booking.purposeChoice === "other"
                        ? booking.note.trim()
                        : undefined,
                  })}
                </dd>
              </div>
              <div>
                <dt className="text-muted">Branch</dt>
                <dd className="font-semibold text-ink">{branch.name}</dd>
                <dd className="text-muted">{branch.address}</dd>
              </div>
              {changing && (
                <div>
                  <dt className="text-muted">Was</dt>
                  <dd className="text-muted line-through">
                    {changing.branch.name} · {formatBookingDate(changing.date)} at{" "}
                    {changing.time}
                  </dd>
                </div>
              )}
              <div>
                <dt className="flex items-center gap-1 text-muted">
                  {changing && <ArrowRight size={11} />}
                  {changing ? "New time" : "When"}
                </dt>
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
                {booking.pending
                  ? "Confirming…"
                  : changing
                    ? "Confirm new time"
                    : "Confirm simulated booking"}
              </Button>
            </div>
          </>
        )}
      </fieldset>
    </form>
  );
}
