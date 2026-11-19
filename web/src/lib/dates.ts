// Date formatting shared by the UI: dd/mm/yyyy, calendar dates in Europe/Madrid.
const DATE_ONLY = /^(\d{4})-(\d{2})-(\d{2})$/;

const madrid = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Europe/Madrid",
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
});

/** A date-only field (YYYY-MM-DD) keeps its calendar date; a timestamp is read in Europe/Madrid. */
export function formatDate(value: string): string {
  const m = DATE_ONLY.exec(value);
  if (m) return `${m[3]}/${m[2]}/${m[1]}`;
  return madrid.format(new Date(value));
}
