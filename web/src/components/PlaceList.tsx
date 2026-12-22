import { formatHeight, PLACE_KIND_LABELS } from "../format";
import type { Place } from "../types";

interface Props {
  places: Place[];
  onChoose: (place: Place) => void;
}

/** Places matching the search. Choosing one shows it on the map, with the trails around it. */
export function PlaceList({ places, onChoose }: Props) {
  if (!places.length) return null;
  return (
    <section className="places" aria-label="Places">
      <p className="results-count">Places: pick one to see the trails around it</p>
      <ul className="trail-list">
        {places.map((place) => (
          <li key={`${place.osm_type}/${place.osm_id}`}>
            <button type="button" className="trail-item" onClick={() => onChoose(place)}>
              <span className="trail-item-title">{place.name}</span>
              <span className="trail-item-stats">
                <span>{PLACE_KIND_LABELS[place.kind] ?? place.kind}</span>
                {place.ele_m !== null && <span>{formatHeight(place.ele_m)}</span>}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
