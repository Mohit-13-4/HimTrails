import { DEFAULT_FILTERS, type Filters, isDefault, type Sort } from "../filters";
import { DIFFICULTIES, DIFFICULTY, HIGHWAY_LABELS, HIGHWAYS } from "../format";

interface Props {
  filters: Filters;
  onChange: (filters: Filters) => void;
}

function toggle<T>(list: T[], item: T): T[] {
  return list.includes(item) ? list.filter((x) => x !== item) : [...list, item];
}

function numberOrNull(value: string): number | null {
  const number = Number(value);
  return value.trim() === "" || !Number.isFinite(number) || number < 0 ? null : number;
}

const SORTS: [Sort, string][] = [
  ["name", "Name"],
  ["-length", "Longest first"],
  ["length", "Shortest first"],
  ["-gain", "Most climbing first"],
  ["gain", "Least climbing first"],
];

export function SearchFilters({ filters, onChange }: Props) {
  const set = (changes: Partial<Filters>) => onChange({ ...filters, ...changes });
  const numberInput = (
    key: "minLengthKm" | "maxLengthKm" | "minGainM" | "maxGainM",
    label: string,
  ) => (
    <label className="field">
      <span>{label}</span>
      <input
        type="number"
        min={0}
        inputMode="decimal"
        value={filters[key] ?? ""}
        onChange={(event) => set({ [key]: numberOrNull(event.target.value) })}
      />
    </label>
  );

  return (
    <section className="filters" aria-label="Search and filters">
      <input
        type="search"
        className="search"
        placeholder="Search trails and places, e.g. Hampta"
        aria-label="Search trails and places"
        value={filters.q}
        onChange={(event) => set({ q: event.target.value })}
      />
      <div className="chips" role="group" aria-label="Difficulty">
        {DIFFICULTIES.map((level) => (
          <button
            key={level}
            type="button"
            className="chip"
            aria-pressed={filters.difficulty.includes(level)}
            style={{ "--dot": DIFFICULTY[level].color } as React.CSSProperties}
            onClick={() => set({ difficulty: toggle(filters.difficulty, level) })}
          >
            {DIFFICULTY[level].label}
          </button>
        ))}
      </div>
      <label className="checkbox">
        <input
          type="checkbox"
          checked={filters.named}
          onChange={(event) => set({ named: event.target.checked })}
        />
        Named trails only
      </label>
      <details className="more-filters">
        <summary>More filters</summary>
        <div className="field-row">
          {numberInput("minLengthKm", "Min length (km)")}
          {numberInput("maxLengthKm", "Max length (km)")}
        </div>
        <div className="field-row">
          {numberInput("minGainM", "Min ascent (m)")}
          {numberInput("maxGainM", "Max ascent (m)")}
        </div>
        <div className="chips" role="group" aria-label="Trail type">
          {HIGHWAYS.map((type) => (
            <button
              key={type}
              type="button"
              className="chip"
              aria-pressed={filters.highway.includes(type)}
              onClick={() => set({ highway: toggle(filters.highway, type) })}
            >
              {HIGHWAY_LABELS[type]}
            </button>
          ))}
        </div>
        <label className="field">
          <span>Sort by</span>
          <select
            value={filters.sort}
            onChange={(event) => set({ sort: event.target.value as Sort })}
          >
            {SORTS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </details>
      {!isDefault(filters) && (
        <button type="button" className="link-button" onClick={() => onChange(DEFAULT_FILTERS)}>
          Clear search and filters
        </button>
      )}
    </section>
  );
}
