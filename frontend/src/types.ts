export type LevelKey = "low" | "moderate" | "high" | "severe" | "no_travel";
export type Coord = [number, number];

export interface Place { label: string; lat: number; lon: number }
export interface Weather { wind_mph: number; rain_in_hr: number; snow_in_hr: number }

export interface Checkpoint {
  index: number; mile: number; lat: number; lon: number; eta: string;
  weather: Weather; level: number; level_key: LevelKey; level_label: string;
  reasons: string[]; forecast_clamped: boolean;
}
export interface Segment { level: number; level_key: LevelKey; coords: Coord[] }
export interface RouteStats {
  miles_by_level: Record<LevelKey, number>; avg_risk: number; max_level: number; max_level_key: LevelKey;
}
export interface RouteResult {
  id: string; label: string; rank: number; recommended: boolean;
  distance_mi: number; duration_s: number; arrival: string;
  geometry: Coord[]; segments: Segment[]; checkpoints: Checkpoint[]; stats: RouteStats;
}
export interface HeatPoint { lat: number; lon: number; risk: number[] }
export interface AnalyzeResponse {
  request: { departure: string; weight_lb: number; interval_mi: number; requested_interval_mi: number };
  notice: string | null;
  recommendation: { route_id: string; reason: string };
  routes: RouteResult[];
  heatmap: { start: string; hours: number; points: HeatPoint[] };
}
export interface AnalyzeInput {
  origin: Place; destination: Place; departure: string; weight_lb: number; interval_mi: number;
}
