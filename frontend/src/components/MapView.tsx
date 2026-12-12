import maplibregl, { type GeoJSONSource, type Map as MLMap } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef, useState } from "react";
import { LEVELS, LEVEL_COLORS, fmtDateTime } from "../format";
import type { AnalyzeResponse, Checkpoint, RouteResult } from "../types";

const STYLE = import.meta.env.VITE_MAP_STYLE ?? "https://tiles.openfreemap.org/styles/positron";
const EMPTY: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: [] };
const colorByLevel: maplibregl.ExpressionSpecification = [
  "match", ["get", "level"], ...LEVEL_COLORS.flatMap((c, i) => [i, c]), LEVEL_COLORS[0],
] as unknown as maplibregl.ExpressionSpecification;

interface Props {
  result: AnalyzeResponse | null;
  selectedId: string;
  onSelect: (id: string) => void;
  heatOn: boolean;
  hour: number;
  focus: { cp: Checkpoint; n: number } | null;
}

/** Heatmap weight for a forecast hour: each point carries its 49 hourly risk levels as r0..r48. */
const weightFor = (hour: number): maplibregl.ExpressionSpecification =>
  ["match", ["get", `r${hour}`], 0, 0.12, 1, 0.32, 2, 0.55, 3, 0.8, 4, 1, 0.12] as unknown as maplibregl.ExpressionSpecification;

function popupContent(route: RouteResult, cp: Checkpoint): HTMLElement {
  const el = document.createElement("div");
  el.className = "popup";
  const add = (tag: string, text: string, cls?: string) => {
    const n = document.createElement(tag);
    n.textContent = text;
    if (cls) n.className = cls;
    el.appendChild(n);
  };
  add("strong", `${route.label} · mile ${cp.mile.toFixed(0)}`);
  add("span", `ETA ${fmtDateTime(cp.eta)}`);
  add("span", `Wind ${cp.weather.wind_mph.toFixed(0)} mph · Rain ${cp.weather.rain_in_hr.toFixed(2)} in/hr · Snow ${cp.weather.snow_in_hr.toFixed(2)} in/hr`);
  const chip = document.createElement("span");
  chip.className = "chip";
  chip.style.background = LEVEL_COLORS[cp.level];
  chip.textContent = cp.level_label;
  el.appendChild(chip);
  cp.reasons.forEach((r) => add("span", r, "reason"));
  return el;
}

export default function MapView({ result, selectedId, onSelect, heatOn, hour, focus }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MLMap | null>(null);
  const markers = useRef<maplibregl.Marker[]>([]);
  const popup = useRef<maplibregl.Popup | null>(null);
  const [ready, setReady] = useState(false);
  // Click handlers are registered once, so they read the latest props through refs.
  const latest = useRef({ onSelect, result, selectedId });
  latest.current = { onSelect, result, selectedId };

  const showPopup = (cp: Checkpoint) => {
    const { result: res, selectedId: sel } = latest.current;
    const route = res?.routes.find((r) => r.id === sel);
    const map = mapRef.current;
    if (!route || !map) return;
    popup.current?.remove();
    popup.current = new maplibregl.Popup({ offset: 12, maxWidth: "280px" })
      .setLngLat([cp.lon, cp.lat]).setDOMContent(popupContent(route, cp)).addTo(map);
  };

  // --- one-time map setup ---------------------------------------------------
  useEffect(() => {
    const map = new maplibregl.Map({
      container: box.current!, style: STYLE, center: [-96, 38.5], zoom: 3.6,
      attributionControl: { compact: true },
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    mapRef.current = map;

    map.on("load", () => {
      for (const id of ["heat", "alt", "selected", "checkpoints"]) map.addSource(id, { type: "geojson", data: EMPTY });
      map.addLayer({
        id: "heat", type: "heatmap", source: "heat",
        layout: { visibility: "none" },
        paint: {
          "heatmap-weight": weightFor(0),
          "heatmap-intensity": 1,
          "heatmap-radius": ["interpolate", ["exponential", 2], ["zoom"], 3, 18, 6, 55, 8, 100, 10, 170, 12, 300],
          "heatmap-opacity": 0.72,
          "heatmap-color": ["interpolate", ["linear"], ["heatmap-density"],
            0, "rgba(47,158,91,0)", 0.08, "rgba(47,158,91,0.35)", 0.25, "rgba(226,177,0,0.6)",
            0.45, "rgba(238,138,31,0.75)", 0.65, "rgba(212,58,49,0.85)", 0.9, "rgba(90,29,110,0.95)"],
        },
      });
      map.addLayer({ id: "alt-hit", type: "line", source: "alt", paint: { "line-width": 16, "line-opacity": 0 },
                     layout: { "line-cap": "round" } });
      map.addLayer({ id: "alt", type: "line", source: "alt",
                     layout: { "line-cap": "round", "line-join": "round" },
                     paint: { "line-width": 4, "line-color": "#7b8a93", "line-opacity": 0.85, "line-dasharray": [2, 1.5] } });
      map.addLayer({ id: "selected-casing", type: "line", source: "selected",
                     layout: { "line-cap": "round", "line-join": "round" },
                     paint: { "line-width": 9, "line-color": "#ffffff" } });
      map.addLayer({ id: "selected", type: "line", source: "selected",
                     layout: { "line-cap": "round", "line-join": "round" },
                     paint: { "line-width": 5.5, "line-color": colorByLevel } });
      map.addLayer({ id: "checkpoints", type: "circle", source: "checkpoints",
                     paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 3, 3, 9, 6, 13, 8],
                              "circle-color": colorByLevel, "circle-stroke-width": 2, "circle-stroke-color": "#ffffff" } });

      map.on("click", "alt-hit", (e) => {
        const id = e.features?.[0]?.properties?.id;
        if (id) latest.current.onSelect(id);
      });
      map.on("click", "checkpoints", (e) => {
        const idx = e.features?.[0]?.properties?.index;
        const route = latest.current.result?.routes.find((r) => r.id === latest.current.selectedId);
        const cp = route?.checkpoints[idx];
        if (cp) showPopup(cp);
      });
      for (const layer of ["alt-hit", "checkpoints"]) {
        map.on("mouseenter", layer, () => (map.getCanvas().style.cursor = "pointer"));
        map.on("mouseleave", layer, () => (map.getCanvas().style.cursor = ""));
      }
      setReady(true);
    });
    return () => { map.remove(); mapRef.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // --- routes, checkpoints, endpoints ---------------------------------------
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    const src = (id: string) => map.getSource(id) as GeoJSONSource;
    const routes = result?.routes ?? [];
    const chosen = routes.find((r) => r.id === selectedId);

    src("alt").setData({
      type: "FeatureCollection",
      features: routes.filter((r) => r.id !== selectedId).map((r) => ({
        type: "Feature", properties: { id: r.id },
        geometry: { type: "LineString", coordinates: r.geometry },
      })),
    });
    src("selected").setData({
      type: "FeatureCollection",
      features: (chosen?.segments ?? []).map((s) => ({
        type: "Feature", properties: { level: s.level },
        geometry: { type: "LineString", coordinates: s.coords },
      })),
    });
    src("checkpoints").setData({
      type: "FeatureCollection",
      features: (chosen?.checkpoints ?? []).map((c) => ({
        type: "Feature", properties: { index: c.index, level: c.level },
        geometry: { type: "Point", coordinates: [c.lon, c.lat] },
      })),
    });
    popup.current?.remove();
  }, [ready, result, selectedId]);

  // --- fit to results + A/B markers (only when a new analysis arrives) --------
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    markers.current.forEach((m) => m.remove());
    markers.current = [];
    if (!result) return;
    const first = result.routes[0];
    const ends: [string, [number, number], string][] = [
      ["A", first.geometry[0], "Origin"],
      ["B", first.geometry[first.geometry.length - 1], "Destination"],
    ];
    for (const [text, lngLat, title] of ends) {
      const el = document.createElement("div");
      el.className = "pin";
      el.textContent = text;
      el.title = title;
      markers.current.push(new maplibregl.Marker({ element: el }).setLngLat(lngLat).addTo(map));
    }
    const bounds = new maplibregl.LngLatBounds();
    result.routes.forEach((r) => r.geometry.forEach((c) => bounds.extend(c)));
    map.fitBounds(bounds, { padding: { top: 60, bottom: 130, left: 60, right: 60 }, duration: 900, maxZoom: 11 });
  }, [ready, result]);

  // --- heatmap data (once per analysis) -------------------------------------
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    const features: GeoJSON.Feature[] = (result?.heatmap.points ?? []).map((p) => ({
      type: "Feature",
      properties: Object.fromEntries(p.risk.map((v, h) => [`r${h}`, v])),
      geometry: { type: "Point", coordinates: [p.lon, p.lat] },
    }));
    (map.getSource("heat") as GeoJSONSource).setData({ type: "FeatureCollection", features });
  }, [ready, result]);

  // --- slider + toggle: only a paint property changes, no data is refetched ---
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    map.setLayoutProperty("heat", "visibility", heatOn && result ? "visible" : "none");
    map.setPaintProperty("heat", "heatmap-weight", weightFor(hour));
  }, [ready, heatOn, hour, result]);

  // --- table row -> map ------------------------------------------------------
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map || !focus) return;
    map.flyTo({ center: [focus.cp.lon, focus.cp.lat], zoom: Math.max(map.getZoom(), 9), duration: 700 });
    showPopup(focus.cp);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [focus]);

  return (
    <div className="map-wrap">
      <div ref={box} className="map" />
      {result && (
        <div className="legend" aria-label="Risk legend">
          {LEVELS.map((l) => (
            <span key={l.key}><i style={{ background: l.color }} />{l.label}</span>
          ))}
        </div>
      )}
    </div>
  );
}
