import { describe, expect, it } from "vitest";

import {
  DEFAULT_FILTERS,
  type Filters,
  isDefault,
  mapFilter,
  searchText,
  trailsQuery,
} from "./filters";

const ALL: Filters = {
  q: " hampta ",
  difficulty: ["hard", "very_hard"],
  highway: ["path"],
  named: true,
  minLengthKm: 2,
  maxLengthKm: 20,
  minGainM: 500,
  maxGainM: 2000,
  sort: "-length",
};

describe("trailsQuery", () => {
  it("sends only the page size by default", () => {
    expect(trailsQuery(DEFAULT_FILTERS, null)).toBe("limit=20");
  });

  it("sends every filter the API understands", () => {
    const params = new URLSearchParams(trailsQuery(ALL, [77, 32, 77.5, 32.5], 40));
    expect(params.get("q")).toBe("hampta");
    expect(params.get("bbox")).toBe("77.00000,32.00000,77.50000,32.50000");
    expect(params.getAll("difficulty")).toEqual(["hard", "very_hard"]);
    expect(params.getAll("highway")).toEqual(["path"]);
    expect(params.get("named")).toBe("true");
    expect(params.get("min_length_km")).toBe("2");
    expect(params.get("max_gain_m")).toBe("2000");
    expect(params.get("sort")).toBe("-length");
    expect(params.get("offset")).toBe("40");
  });

  it("leaves out searches too short for the API", () => {
    expect(trailsQuery({ ...DEFAULT_FILTERS, q: "h" }, null)).toBe("limit=20");
  });
});

describe("searchText", () => {
  it("trims the search, and ignores one too short for the API", () => {
    expect(searchText({ ...DEFAULT_FILTERS, q: "  pin parvati " })).toBe("pin parvati");
    expect(searchText({ ...DEFAULT_FILTERS, q: " p " })).toBe("");
  });
});

describe("mapFilter", () => {
  it("is empty by default", () => expect(mapFilter(DEFAULT_FILTERS)).toBeNull());

  it("matches tile properties", () => {
    expect(mapFilter(ALL)).toEqual([
      "all",
      ["in", ["get", "difficulty"], ["literal", [3, 4]]],
      ["in", ["get", "highway"], ["literal", ["path"]]],
      ["has", "name"],
      [">=", ["get", "length_m"], 2000],
      ["<=", ["get", "length_m"], 20000],
      ["all", ["has", "gain_m"], [">=", ["get", "gain_m"], 500]],
      ["all", ["has", "gain_m"], ["<=", ["get", "gain_m"], 2000]],
    ]);
  });
});

describe("isDefault", () => {
  it("notices any change", () => {
    expect(isDefault(DEFAULT_FILTERS)).toBe(true);
    expect(isDefault({ ...DEFAULT_FILTERS, named: true })).toBe(false);
  });
});
