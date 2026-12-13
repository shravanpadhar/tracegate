export const REPO_URL = "https://github.com/shravanpadhar/tracegate";

export const pct = (v: number | null | undefined) => (v == null ? "n/a" : `${(v * 100).toFixed(1)}%`);

export const delta = (v: number | null | undefined) =>
  v == null ? "n/a" : `${v > 0 ? "+" : ""}${(v * 100).toFixed(1)} pts`;

/** Fixed locale and time zone so server and browser render the same text. */
export const when = (iso: string | Date) =>
  new Intl.DateTimeFormat("en-GB", {
    day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata",
  }).format(new Date(iso)) + " IST";

export const shortSha = (sha: string | null) => (sha ? sha.slice(0, 7) : "n/a");
