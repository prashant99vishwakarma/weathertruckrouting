import { useMemo, useState } from "react";
import { analyze } from "./api";
import CheckpointTable from "./components/CheckpointTable";
import HeatControl from "./components/HeatControl";
import MapView from "./components/MapView";
import RouteCards from "./components/RouteCards";
import TripForm from "./components/TripForm";
import { LEVELS, fmtDateTime, fmtDuration, fmtMi1 } from "./format";
import type { AnalyzeInput, AnalyzeResponse, Checkpoint } from "./types";

export default function App() {
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [selectedId, setSelectedId] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [heatOn, setHeatOn] = useState(true);
  const [hour, setHour] = useState(0);
  const [focus, setFocus] = useState<{ cp: Checkpoint; n: number } | null>(null);

  const submit = async (input: AnalyzeInput) => {
    setLoading(true);
    setError(null);
    try {
      const data = await analyze(input);
      setResult(data);
      setSelectedId(data.recommendation.route_id);
      setHour(0);
      setFocus(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  const route = useMemo(() => result?.routes.find((r) => r.id === selectedId), [result, selectedId]);

  return (
    <div className="app">
      <aside className="panel">
        <header>
          <h1>Storm-safe routing</h1>
          <p>Compare three truck routes by the weather you'll actually meet, at the time you'll meet it.</p>
        </header>
        <TripForm loading={loading} onSubmit={submit} />
        {error && <p className="banner error" role="alert">{error}</p>}

        {!result && !error && !loading && (
          <p className="empty">Enter a trip to see three routes, the weather at each checkpoint, and which route to take.</p>
        )}

        {result && route && (
          <>
            <section className="recommendation" aria-live="polite">
              <h2>Recommended: {result.routes[0].label}</h2>
              <p>{result.recommendation.reason}</p>
            </section>
            {result.notice && <p className="banner">{result.notice}</p>}
            <RouteCards routes={result.routes} selectedId={selectedId} onSelect={setSelectedId} />

            <section className="detail">
              <h2>{route.label} summary</h2>
              <dl className="stats">
                <div><dt>Distance</dt><dd>{fmtMi1(route.distance_mi)}</dd></div>
                <div><dt>Drive time</dt><dd>{fmtDuration(route.duration_s)}</dd></div>
                <div><dt>Arrival</dt><dd>{fmtDateTime(route.arrival)}</dd></div>
                <div><dt>Worst risk</dt><dd>{LEVELS[route.stats.max_level].label}</dd></div>
              </dl>
              <ul className="miles">
                {LEVELS.map((l) => (
                  <li key={l.key}><i style={{ background: l.color }} />{l.label}<b>{fmtMi1(route.stats.miles_by_level[l.key])}</b></li>
                ))}
              </ul>
              <h3>Checkpoints</h3>
              <CheckpointTable checkpoints={route.checkpoints} onFocus={(cp) => setFocus({ cp, n: Date.now() })} />
            </section>
          </>
        )}
      </aside>

      <main className="stage">
        <MapView result={result} selectedId={selectedId} onSelect={setSelectedId}
                 heatOn={heatOn} hour={hour} focus={focus} />
        {result && (
          <HeatControl enabled={heatOn} hour={hour} maxHour={result.heatmap.hours}
                       startMs={new Date(result.heatmap.start).getTime()}
                       onToggle={setHeatOn} onHour={setHour} />
        )}
        {loading && <div className="loading" role="status">Fetching routes and forecasts…</div>}
      </main>
    </div>
  );
}
