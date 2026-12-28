export const ISO_DATE_LENGTH = 10;
export const SATURDAY = 6;

/** Returns the Toronto calendar date in YYYY-MM-DD format. */
export function localDemoDate(now = new Date()): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/Toronto",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(now);
  return ["year", "month", "day"]
    .map((part) => parts.find((item) => item.type === part)!.value)
    .join("-");
}

/** Adds calendar days to a YYYY-MM-DD date. */
export function addDays(value: string, amount: number): string {
  const date = new Date(`${value}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() + amount);
  return date.toISOString().slice(0, ISO_DATE_LENGTH);
}

/** Formats a booking date with the weekday, month, and day. */
export function formatBookingDate(value: string): string {
  return new Intl.DateTimeFormat("en-CA", {
    weekday: "long",
    month: "long",
    day: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${value}T12:00:00Z`));
}

/** Returns the first weekday after today in Toronto. */
export function firstDemoDate(): string {
  let date = addDays(localDemoDate(), 1);
  while ([0, SATURDAY].includes(new Date(`${date}T12:00:00Z`).getUTCDay()))
    date = addDays(date, 1);
  return date;
}
