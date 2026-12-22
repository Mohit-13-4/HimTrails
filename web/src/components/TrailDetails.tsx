import { gpxUrl } from "../api";
import {
  formatDistance,
  formatHeight,
  HIGHWAY_LABELS,
  SAC_SCALE_LABELS,
  trailTitle,
} from "../format";
import type { TrailDetail } from "../types";
import { DifficultyBadge } from "./DifficultyBadge";
import { ElevationChart } from "./ElevationChart";

interface Props {
  trail: TrailDetail;
  onClose: () => void;
  onHoverDistance: (distance: number | null) => void;
}

export function TrailDetails({ trail, onClose, onHoverDistance }: Props) {
  const facts: [string, string | null][] = [
    ["Type", HIGHWAY_LABELS[trail.highway] ?? trail.highway],
    ["Surface", trail.surface],
    ["Hiking scale", trail.sac_scale && (SAC_SCALE_LABELS[trail.sac_scale] ?? trail.sac_scale)],
    ["Access", trail.access],
  ];
  return (
    <article className="details" aria-labelledby="trail-title">
      <button type="button" className="link-button" onClick={onClose}>
        ← All trails
      </button>
      <h2 id="trail-title">{trailTitle(trail)}</h2>
      {trail.routes.length > 0 && (
        <p className="routes">Part of {trail.routes.map((route) => route.name).join(", ")}</p>
      )}
      <DifficultyBadge difficulty={trail.difficulty} />

      <dl className="stats">
        <div>
          <dt>Length</dt>
          <dd>{formatDistance(trail.length_m)}</dd>
        </div>
        <div>
          <dt>Ascent</dt>
          <dd>{formatHeight(trail.gain_m)}</dd>
        </div>
        <div>
          <dt>Descent</dt>
          <dd>{formatHeight(trail.loss_m)}</dd>
        </div>
        <div>
          <dt>Highest point</dt>
          <dd>{formatHeight(trail.max_ele_m)}</dd>
        </div>
        <div>
          <dt>Lowest point</dt>
          <dd>{formatHeight(trail.min_ele_m)}</dd>
        </div>
        <div>
          <dt>Steepest 200 m</dt>
          <dd>{trail.max_grade_pct === null ? "–" : `${Math.round(trail.max_grade_pct)}%`}</dd>
        </div>
      </dl>

      {trail.profile ? (
        <ElevationChart profile={trail.profile} onHover={onHoverDistance} />
      ) : (
        <p className="message">No elevation data for this trail.</p>
      )}

      <p className="actions">
        <a className="button" href={gpxUrl(trail.id)} download>
          Download GPX
        </a>
        <a className="link-button" href={trail.osm_url} target="_blank" rel="noreferrer">
          View on OpenStreetMap
        </a>
      </p>

      <dl className="facts">
        {facts
          .filter((fact): fact is [string, string] => Boolean(fact[1]))
          .map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
      </dl>
      <p className="note">
        Ascent and descent follow the direction the trail was drawn in OpenStreetMap; walked the
        other way, they swap. Mapped trails can be wrong, closed or dangerous, so check locally
        before you go.
      </p>
    </article>
  );
}
