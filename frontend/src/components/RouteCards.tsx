import type { RouteResult } from "../types";
import { LEVELS, fmtDateTime, fmtDuration, fmtMi1, fmtMiles } from "../format";

interface Props { routes: RouteResult[]; selectedId: string; onSelect: (id: string) => void }

export default function RouteCards({ routes, selectedId, onSelect }: Props) {
  return (
    <ul className="routes" aria-label="Route options, best first">
      {routes.map((r) => {
        const m = r.stats.miles_by_level;
        const total = Object.values(m).reduce((a, b) => a + b, 0) || 1;
        return (
          <li key={r.id}>
            <button
              type="button"
              className={`route-card${r.id === selectedId ? " selected" : ""}`}
              aria-pressed={r.id === selectedId}
              onClick={() => onSelect(r.id)}
            >
              <span className="route-head">
                <strong>{r.label}</strong>
                {r.recommended && <span className="badge">Recommended</span>}
                <span className="grow" />
                <span className="num">{fmtMiles(r.distance_mi)}</span>
                <span className="num">{fmtDuration(r.duration_s)}</span>
              </span>
              <span className="bar" role="img"
                    aria-label={LEVELS.map((l) => `${fmtMi1(m[l.key])} ${l.label}`).join(", ")}>
                {LEVELS.map((l) => m[l.key] > 0 && (
                  <span key={l.key} style={{ width: `${(m[l.key] / total) * 100}%`, background: l.color }} />
                ))}
              </span>
              <span className="route-meta">
                <span>Severe {fmtMi1(m.severe)}</span>
                <span>High {fmtMi1(m.high)}</span>
                <span>Avg risk {r.stats.avg_risk.toFixed(2)}</span>
                <span>Arrive {fmtDateTime(r.arrival)}</span>
              </span>
              {m.no_travel > 0 && (
                <span className="no-travel">No Travel conditions on {fmtMi1(m.no_travel)} of this route</span>
              )}
            </button>
          </li>
        );
      })}
    </ul>
  );
}
