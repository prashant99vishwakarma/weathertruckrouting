import type { LevelKey } from "./types";

export const LEVELS: { key: LevelKey; label: string; color: string }[] = [
  { key: "low", label: "Low", color: "#2f9e5b" },
  { key: "moderate", label: "Moderate", color: "#e2b100" },
  { key: "high", label: "High", color: "#ee8a1f" },
  { key: "severe", label: "Severe", color: "#d43a31" },
  { key: "no_travel", label: "No Travel", color: "#5a1d6e" },
];
export const LEVEL_COLORS = LEVELS.map((l) => l.color);

export const fmtDuration = (s: number) => {
  const m = Math.round(s / 60);
  return `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, "0")}m`;
};
export const fmtMiles = (mi: number) => `${mi.toLocaleString(undefined, { maximumFractionDigits: 0 })} mi`;
export const fmtMi1 = (mi: number) => `${mi.toLocaleString(undefined, { maximumFractionDigits: 1 })} mi`;

export const fmtDateTime = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { weekday: "short", hour: "numeric", minute: "2-digit" });
export const fmtHour = (ms: number) =>
  new Date(ms).toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric" });

/** Value for a <input type="datetime-local"> in the browser's timezone. */
export function toLocalInput(d: Date): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}
