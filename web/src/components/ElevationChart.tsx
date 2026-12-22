import { type PointerEvent, useMemo, useState } from "react";

import { formatDistance, formatHeight } from "../format";

const WIDTH = 320;
const HEIGHT = 120;
const PAD = { top: 8, right: 4, bottom: 4, left: 4 };

interface Props {
  /** [distance_m, elevation_m] pairs, in order along the trail */
  profile: [number, number][];
  /** Called with the distance under the pointer, or null when it leaves */
  onHover?: (distance: number | null) => void;
}

/** Elevation along a trail, with a readout that follows the pointer. */
export function ElevationChart({ profile, onHover }: Props) {
  const [active, setActive] = useState<number | null>(null);

  const scale = useMemo(() => {
    const length = profile[profile.length - 1][0] || 1;
    const heights = profile.map(([, h]) => h);
    const low = Math.min(...heights);
    // At least 50 m of range, so a nearly flat trail doesn't look like a cliff.
    const high = Math.max(Math.max(...heights), low + 50);
    const x = (d: number) => PAD.left + (d / length) * (WIDTH - PAD.left - PAD.right);
    const y = (h: number) =>
      PAD.top + ((high - h) / (high - low)) * (HEIGHT - PAD.top - PAD.bottom);
    return { length, low, high, x, y };
  }, [profile]);

  const line = profile.map(
    ([d, h], i) => `${i ? "L" : "M"}${scale.x(d).toFixed(1)},${scale.y(h).toFixed(1)}`,
  );
  const area = `${line.join("")}L${scale.x(scale.length)},${HEIGHT}L${scale.x(0)},${HEIGHT}Z`;

  function onPointerMove(event: PointerEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const ratio = Math.min(1, Math.max(0, (event.clientX - box.left) / box.width));
    const distance = ratio * scale.length;
    // The nearest sample, so the readout shows a measured height
    let nearest = 0;
    for (let i = 1; i < profile.length; i++) {
      if (Math.abs(profile[i][0] - distance) < Math.abs(profile[nearest][0] - distance))
        nearest = i;
    }
    setActive(nearest);
    onHover?.(profile[nearest][0]);
  }

  function onPointerLeave() {
    setActive(null);
    onHover?.(null);
  }

  const point = active === null ? null : profile[active];
  return (
    <figure className="chart">
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        preserveAspectRatio="none"
        role="img"
        aria-label={`Elevation profile from ${formatHeight(profile[0][1])} to ${formatHeight(profile[profile.length - 1][1])}, between ${formatHeight(scale.low)} and ${formatHeight(Math.max(...profile.map(([, h]) => h)))}`}
        onPointerMove={onPointerMove}
        onPointerLeave={onPointerLeave}
      >
        <path d={area} className="chart-area" />
        <path d={line.join("")} className="chart-line" vectorEffect="non-scaling-stroke" />
        {point && (
          <line
            x1={scale.x(point[0])}
            x2={scale.x(point[0])}
            y1={0}
            y2={HEIGHT}
            className="chart-cursor"
            vectorEffect="non-scaling-stroke"
          />
        )}
      </svg>
      <figcaption className="chart-caption">
        {point ? (
          <span data-testid="chart-readout">
            {formatDistance(point[0])} · {formatHeight(point[1])}
          </span>
        ) : (
          <>
            <span>{formatDistance(0)}</span>
            <span>
              {formatHeight(scale.low)} to {formatHeight(Math.max(...profile.map(([, h]) => h)))}
            </span>
            <span>{formatDistance(scale.length)}</span>
          </>
        )}
      </figcaption>
    </figure>
  );
}
