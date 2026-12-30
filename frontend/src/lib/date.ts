/** "14 Dec 2026". Empty for a missing or broken date. */
export function formatDate(value: string | null | undefined): string {
  return format(value, { dateStyle: "medium" });
}

/** "14 Dec 2026, 3:30 pm". */
export function formatDateTime(value: string | null | undefined): string {
  return format(value, { dateStyle: "medium", timeStyle: "short" });
}

/** "Friday, 8 January" for a day without a time, such as "2027-01-08". */
export function formatLongDate(day: string | null | undefined): string {
  return format(day, { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" });
}

function format(value: string | null | undefined, options: Intl.DateTimeFormatOptions): string {
  const date = new Date(value ?? "");
  return Number.isNaN(date.getTime()) ? "" : new Intl.DateTimeFormat("en-IN", options).format(date);
}
