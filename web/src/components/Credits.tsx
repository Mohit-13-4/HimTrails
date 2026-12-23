import { DEM_NOTICE, OSM_COPYRIGHT } from "../config";

/** Data credits, always visible, as the data licences require. */
export function Credits() {
  return (
    <footer className="credits" id="credits">
      Trail and map data © <a href={OSM_COPYRIGHT}>OpenStreetMap</a> contributors (ODbL), basemap by{" "}
      <a href="https://protomaps.com">Protomaps</a>, place descriptions from{" "}
      <a href="https://en.wikipedia.org/">Wikipedia</a> (CC BY-SA 4.0). {DEM_NOTICE}
    </footer>
  );
}
