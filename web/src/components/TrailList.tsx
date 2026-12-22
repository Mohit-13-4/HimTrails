import { formatDistance, formatHeight, trailTitle } from "../format";
import type { TrailSummary } from "../types";
import { DifficultyBadge } from "./DifficultyBadge";

interface Props {
  items: TrailSummary[];
  /** null until the first answer arrives */
  total: number | null;
  loading: boolean;
  error: string | null;
  onSelect: (id: number) => void;
  onHighlight: (id: number | null) => void;
  onLoadMore: () => void;
}

const count = new Intl.NumberFormat("en-IN");

export function TrailList({
  items,
  total,
  loading,
  error,
  onSelect,
  onHighlight,
  onLoadMore,
}: Props) {
  if (error) return <p className="message error">{error}</p>;
  return (
    <section className="results" aria-label="Trails" aria-busy={loading}>
      <p className="results-count">
        {total === null || (loading && !items.length)
          ? "Looking for trails…"
          : total === 0
            ? "No trails here match. Try moving the map or clearing filters."
            : `${count.format(total)} ${total === 1 ? "trail" : "trails"} in this area`}
      </p>
      <ul className="trail-list">
        {items.map((trail) => (
          <li key={trail.id}>
            <button
              type="button"
              className="trail-item"
              onClick={() => onSelect(trail.id)}
              onMouseEnter={() => onHighlight(trail.id)}
              onMouseLeave={() => onHighlight(null)}
              onFocus={() => onHighlight(trail.id)}
              onBlur={() => onHighlight(null)}
            >
              <span className="trail-item-title">{trailTitle(trail)}</span>
              {trail.name && trail.routes.length > 0 && (
                <span className="trail-item-route">
                  {trail.routes.map((r) => r.name).join(", ")}
                </span>
              )}
              <span className="trail-item-stats">
                <DifficultyBadge difficulty={trail.difficulty} />
                <span>{formatDistance(trail.length_m)}</span>
                {trail.gain_m !== null && <span>↗ {formatHeight(trail.gain_m)}</span>}
              </span>
            </button>
          </li>
        ))}
      </ul>
      {total !== null && items.length < total && (
        <button type="button" className="button" onClick={onLoadMore} disabled={loading}>
          {loading ? "Loading…" : `Show more (${count.format(total - items.length)} left)`}
        </button>
      )}
    </section>
  );
}
