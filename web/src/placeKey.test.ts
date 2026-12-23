import { describe, expect, it } from "vitest";

import { isPlaceKey, placeKey, placePath } from "./placeKey";
import { PIN_PARVATI } from "./test/fixtures";

describe("placeKey", () => {
  it("identifies a place by its OpenStreetMap type and id", () => {
    expect(placeKey(PIN_PARVATI)).toBe("node-5522512858");
    expect(placePath("node-5522512858")).toBe("node/5522512858");
  });

  it("is null for a map feature without an id", () => {
    expect(placeKey({})).toBeNull();
    expect(placeKey({ osm_type: "node" })).toBeNull();
  });

  it("rejects anything else, as it may come from the URL", () => {
    for (const key of ["", "node", "node-0", "node-1x", "area-1", "node-1/../../trails"]) {
      expect(isPlaceKey(key)).toBe(false);
    }
  });
});
