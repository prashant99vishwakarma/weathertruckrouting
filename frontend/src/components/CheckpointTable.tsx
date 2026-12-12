import type { Checkpoint } from "../types";
import { LEVEL_COLORS, fmtDateTime } from "../format";

interface Props { checkpoints: Checkpoint[]; onFocus: (cp: Checkpoint) => void }

export default function CheckpointTable({ checkpoints, onFocus }: Props) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr><th>Mile</th><th>ETA</th><th>Wind</th><th>Rain</th><th>Snow</th><th>Risk</th></tr>
        </thead>
        <tbody>
          {checkpoints.map((c) => (
            <tr key={c.index} tabIndex={0} onClick={() => onFocus(c)}
                onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && onFocus(c)}
                title={c.reasons.join("\n") || "No adverse weather"}>
              <td className="num">{c.mile.toFixed(0)}</td>
              <td>{fmtDateTime(c.eta)}</td>
              <td className="num">{c.weather.wind_mph.toFixed(0)} mph</td>
              <td className="num">{c.weather.rain_in_hr.toFixed(2)}</td>
              <td className="num">{c.weather.snow_in_hr.toFixed(2)}</td>
              <td><span className="chip" style={{ background: LEVEL_COLORS[c.level] }}>{c.level_label}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="table-note">Rain and snow in inches per hour at the truck's estimated arrival time.</p>
    </div>
  );
}
