import { fmtHour } from "../format";

interface Props {
  enabled: boolean; hour: number; maxHour: number; startMs: number;
  onToggle: (on: boolean) => void; onHour: (h: number) => void;
}

export default function HeatControl({ enabled, hour, maxHour, startMs, onToggle, onHour }: Props) {
  return (
    <div className="heat-control">
      <label className="toggle">
        <input type="checkbox" checked={enabled} onChange={(e) => onToggle(e.target.checked)} />
        Weather heatmap
      </label>
      <div className="slider" aria-disabled={!enabled}>
        <input type="range" min={0} max={maxHour} step={1} value={hour} disabled={!enabled}
               aria-label="Forecast hour after departure" aria-valuetext={`${hour} hours after departure`}
               onChange={(e) => onHour(Number(e.target.value))} />
        <div className="slider-read">
          <span>{hour === 0 ? "At departure" : `+${hour} h`}</span>
          <span>{fmtHour(startMs + hour * 3600_000)}</span>
        </div>
      </div>
    </div>
  );
}
