import { describe, expect, it } from "vitest";

import { buildStyle, TRAIL_LAYERS } from "./mapStyle";

const options = {
  basemapUrl: "http://localhost/basemap/himachal.pmtiles",
  tilesUrl: "http://localhost/api/tiles/{z}/{x}/{y}.mvt",
  filter: null,
};

describe("buildStyle", () => {
  const style = buildStyle(options);
  const ids = style.layers.map((layer) => layer.id);

  it("uses the local basemap and the API's tiles", () => {
    expect(style.sources.protomaps).toMatchObject({
      url: "pmtiles://http://localhost/basemap/himachal.pmtiles",
    });
    expect(style.sources.trails).toMatchObject({ tiles: [options.tilesUrl], minzoom: 8 });
  });

  it("credits OpenStreetMap and Protomaps", () => {
    const credits = Object.values(style.sources)
      .map((source) => ("attribution" in source ? source.attribution : ""))
      .join(" ");
    expect(credits).toContain("OpenStreetMap");
    expect(credits).toContain("Protomaps");
    expect(credits).toContain("Copernicus");
  });

  it("has no duplicate layer ids", () => {
    // MapLibre refuses a style with two layers of the same id, leaving a blank map.
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("only uses sources it defines", () => {
    for (const layer of style.layers) {
      if ("source" in layer) expect(style.sources).toHaveProperty([layer.source]);
    }
  });

  it("draws trails under the basemap's place names", () => {
    const firstBasemapLabel = style.layers.findIndex(
      (layer) => layer.type === "symbol" && "source" in layer && layer.source === "protomaps",
    );
    expect(firstBasemapLabel).toBeGreaterThan(0);
    expect(ids.indexOf("ht-trails")).toBeLessThan(firstBasemapLabel);
    expect(ids.indexOf("ht-trail-labels")).toBeGreaterThan(firstBasemapLabel);
  });

  it("applies the filter to every trail layer", () => {
    const filter = ["has", "name"] as const;
    const filtered = buildStyle({ ...options, filter: [...filter] });
    for (const id of TRAIL_LAYERS) {
      expect(filtered.layers.find((layer) => layer.id === id)).toMatchObject({ filter });
    }
    expect(style.layers.find((layer) => layer.id === "ht-trails")).not.toHaveProperty("filter");
  });
});
