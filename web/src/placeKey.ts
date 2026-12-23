/** A place's OpenStreetMap type and id as one string, such as node-123, for the URL. */

const PLACE_KEY = /^(node|way|relation)-[1-9]\d*$/;

export function isPlaceKey(key: string): boolean {
  return PLACE_KEY.test(key);
}

/** The key of a place from the API or a map tile, or null if it doesn't say which place it is. */
export function placeKey(place: { osm_type?: unknown; osm_id?: unknown }): string | null {
  const key = `${place.osm_type}-${place.osm_id}`;
  return isPlaceKey(key) ? key : null;
}

/** The place's path in the API and on openstreetmap.org, such as node/123 */
export function placePath(key: string): string {
  return key.replace("-", "/");
}
