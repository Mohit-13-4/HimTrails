import { formatHeight, PLACE_KIND_LABELS, placeTitle } from "../format";
import type { PlaceDetail } from "../types";

interface Props {
  place: PlaceDetail;
  onClose: () => void;
}

/** A place picked on the map or from the search, with what Wikipedia says about it, if anything. */
export function PlaceDetails({ place, onClose }: Props) {
  const { description } = place;
  return (
    <article className="details place-card" aria-labelledby="place-title">
      <button type="button" className="link-button" onClick={onClose}>
        Close
      </button>
      <h2 id="place-title">{placeTitle(place)}</h2>
      <p className="trail-item-stats">
        <span>{PLACE_KIND_LABELS[place.kind] ?? place.kind}</span>
        {place.ele_m !== null && <span>{formatHeight(place.ele_m)}</span>}
      </p>
      {description && (
        <>
          <p className="description">{description.text}</p>
          {/* The license asks for the source, a link to it, and that this is only a part of it. */}
          <p className="note">
            Excerpt from Wikipedia:{" "}
            <a href={description.url} target="_blank" rel="noreferrer">
              {description.title}
            </a>
            ,{" "}
            <a href={description.license_url} target="_blank" rel="noreferrer">
              {description.license}
            </a>
          </p>
        </>
      )}
      <a className="link-button" href={place.osm_url} target="_blank" rel="noreferrer">
        View on OpenStreetMap
      </a>
    </article>
  );
}
