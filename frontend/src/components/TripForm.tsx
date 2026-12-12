import { useState } from "react";
import type { AnalyzeInput, Place } from "../types";
import { toLocalInput } from "../format";
import PlaceInput from "./PlaceInput";

interface Props { loading: boolean; onSubmit: (input: AnalyzeInput) => void }

const INTERVALS = [10, 25, 50];

export default function TripForm({ loading, onSubmit }: Props) {
  const [origin, setOrigin] = useState<Place | null>(null);
  const [destination, setDestination] = useState<Place | null>(null);
  const [departure, setDeparture] = useState(() => {
    const d = new Date(Date.now() + 3600_000);
    d.setMinutes(0, 0, 0);
    return toLocalInput(d);
  });
  const [weight, setWeight] = useState("40000");
  const [interval, setInterval] = useState(25);
  const [problem, setProblem] = useState<string | null>(null);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const w = Number(weight);
    const when = new Date(departure);
    if (!origin || !destination) return setProblem("Pick the origin and destination from the suggestions.");
    if (Number.isNaN(when.getTime())) return setProblem("Enter a departure date and time.");
    if (!(w > 0 && w <= 200000)) return setProblem("Load weight must be between 1 and 200,000 lb.");
    setProblem(null);
    onSubmit({ origin, destination, departure: when.toISOString(), weight_lb: w, interval_mi: interval });
  };

  return (
    <form className="trip" onSubmit={submit} noValidate>
      <PlaceInput label="Origin" value={origin} onChange={setOrigin} />
      <PlaceInput label="Destination" value={destination} onChange={setDestination} />
      <div className="row">
        <div className="field">
          <label htmlFor="departure">Departure</label>
          <input id="departure" type="datetime-local" value={departure} onChange={(e) => setDeparture(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="weight">Load weight (lb)</label>
          <input id="weight" type="number" inputMode="numeric" min={1} max={200000} step={500}
                 value={weight} onChange={(e) => setWeight(e.target.value)} />
        </div>
      </div>
      <fieldset className="field segmented">
        <legend>Weather checkpoint every</legend>
        <div>
          {INTERVALS.map((n) => (
            <label key={n} className={n === interval ? "on" : ""}>
              <input type="radio" name="interval" checked={n === interval} onChange={() => setInterval(n)} />
              {n} mi
            </label>
          ))}
        </div>
      </fieldset>
      {problem && <p className="form-error" role="alert">{problem}</p>}
      <button type="submit" className="primary" disabled={loading}>
        {loading ? "Checking weather along 3 routes…" : "Find safest route"}
      </button>
    </form>
  );
}
