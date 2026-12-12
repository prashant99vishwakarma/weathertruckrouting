import type { AnalyzeInput, AnalyzeResponse, Place } from "./types";

const BASE = import.meta.env.VITE_API_URL ?? "";

async function request<T>(path: string, init?: RequestInit, signal?: AbortSignal): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, { ...init, signal });
  const body = await resp.json().catch(() => ({}));
  if (!resp.ok) throw new Error(body.error ?? `Request failed (${resp.status})`);
  return body as T;
}

export async function searchPlaces(q: string, signal: AbortSignal): Promise<Place[]> {
  const data = await request<{ results: Place[] }>(`/api/geocode?q=${encodeURIComponent(q)}`, undefined, signal);
  return data.results;
}

export function analyze(input: AnalyzeInput): Promise<AnalyzeResponse> {
  return request<AnalyzeResponse>("/api/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      origin: { lat: input.origin.lat, lon: input.origin.lon },
      destination: { lat: input.destination.lat, lon: input.destination.lon },
      departure: input.departure,
      weight_lb: input.weight_lb,
      interval_mi: input.interval_mi,
    }),
  });
}
