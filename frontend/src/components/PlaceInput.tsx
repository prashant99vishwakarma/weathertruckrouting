import { useEffect, useId, useRef, useState } from "react";
import { searchPlaces } from "../api";
import type { Place } from "../types";

interface Props {
  label: string;
  value: Place | null;
  onChange: (place: Place | null) => void;
}

/** Type-ahead place search. A trip needs a *selected* place so coordinates are never guessed. */
export default function PlaceInput({ label, value, onChange }: Props) {
  const id = useId();
  const [text, setText] = useState(value?.label ?? "");
  const [options, setOptions] = useState<Place[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [status, setStatus] = useState<"idle" | "loading" | "empty" | "error">("idle");
  const abort = useRef<AbortController | null>(null);

  useEffect(() => {
    const q = text.trim();
    if (q.length < 3 || q === value?.label) {
      setOptions([]);
      setStatus("idle");
      return;
    }
    const timer = setTimeout(async () => {
      abort.current?.abort();
      abort.current = new AbortController();
      setStatus("loading");
      try {
        const found = await searchPlaces(q, abort.current.signal);
        setOptions(found);
        setStatus(found.length ? "idle" : "empty");
        setActive(-1);
        setOpen(true);
      } catch (err) {
        if ((err as Error).name !== "AbortError") setStatus("error");
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [text, value?.label]);

  const pick = (p: Place) => {
    setText(p.label);
    setOpen(false);
    onChange(p);
  };

  const onKey = (e: React.KeyboardEvent) => {
    if (!open || !options.length) return;
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => (a + 1) % options.length); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => (a <= 0 ? options.length - 1 : a - 1)); }
    else if (e.key === "Enter" && active >= 0) { e.preventDefault(); pick(options[active]); }
    else if (e.key === "Escape") setOpen(false);
  };

  return (
    <div className="field place">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="text"
        autoComplete="off"
        role="combobox"
        aria-expanded={open}
        aria-controls={`${id}-list`}
        aria-activedescendant={active >= 0 ? `${id}-opt-${active}` : undefined}
        placeholder="City, address or place"
        value={text}
        className={value ? "picked" : ""}
        onChange={(e) => { setText(e.target.value); if (value) onChange(null); }}
        onFocus={() => options.length && setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 120)}
        onKeyDown={onKey}
      />
      {status === "loading" && <span className="hint">Searching…</span>}
      {status === "empty" && <span className="hint">No matches. Try a nearby city or add the state.</span>}
      {status === "error" && <span className="hint warn">Place search is unavailable. Try again in a moment.</span>}
      {open && options.length > 0 && (
        <ul id={`${id}-list`} role="listbox" className="options">
          {options.map((o, i) => (
            <li
              key={`${o.lat},${o.lon},${i}`}
              id={`${id}-opt-${i}`}
              role="option"
              aria-selected={i === active}
              className={i === active ? "active" : ""}
              onMouseDown={(e) => { e.preventDefault(); pick(o); }}
            >
              {o.label}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
