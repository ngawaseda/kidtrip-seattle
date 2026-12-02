import { useEffect, useMemo, useRef, useState } from "react";

interface Option {
  value: string;
  label?: string;
}

interface Props {
  label: string;
  options: Array<string | Option>;
  selected: string[];
  onChange: (next: string[]) => void;
  placeholder?: string;
  searchable?: boolean;
}

function norm(o: string | Option): Option {
  return typeof o === "string" ? { value: o, label: o } : { value: o.value, label: o.label ?? o.value };
}

export function MultiSelect({
  label,
  options,
  selected,
  onChange,
  placeholder = "Any",
  searchable = false,
}: Props) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);

  const opts = useMemo(() => options.map(norm), [options]);
  const labelOf = useMemo(() => new Map(opts.map((o) => [o.value, o.label as string])), [opts]);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const shown = useMemo(() => {
    const t = q.trim().toLowerCase();
    return t ? opts.filter((o) => (o.label as string).toLowerCase().includes(t)) : opts;
  }, [opts, q]);

  const toggle = (v: string) =>
    onChange(selected.includes(v) ? selected.filter((x) => x !== v) : [...selected, v]);

  const summary =
    selected.length === 0
      ? placeholder
      : selected.length <= 2
        ? selected.map((v) => labelOf.get(v) ?? v).join(", ")
        : `${selected.length} selected`;

  return (
    <div className="ms" ref={rootRef}>
      <span className="ms-label">{label}</span>
      <button
        type="button"
        className={`ms-trigger ${selected.length ? "active" : ""}`}
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
      >
        <span className="ms-summary">{summary}</span>
        {selected.length > 0 && <span className="ms-count">{selected.length}</span>}
        <span className="ms-caret" aria-hidden>
          ▾
        </span>
      </button>

      {open && (
        <div className="ms-menu" role="listbox" aria-multiselectable="true">
          {searchable && (
            <input
              className="ms-search"
              type="search"
              autoFocus
              placeholder={`Search ${label.toLowerCase()}…`}
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          )}
          <div className="ms-actions">
            <button type="button" className="link" onClick={() => onChange([])}>
              Clear
            </button>
            <span className="muted">
              {shown.length} option{shown.length === 1 ? "" : "s"}
            </span>
          </div>
          <ul className="ms-list">
            {shown.length === 0 && <li className="muted ms-empty">No matches</li>}
            {shown.map((o) => (
              <li key={o.value}>
                <label className="ms-item">
                  <input
                    type="checkbox"
                    checked={selected.includes(o.value)}
                    onChange={() => toggle(o.value)}
                  />
                  <span>{o.label}</span>
                </label>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
