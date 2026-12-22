import { describe, expect, it } from "vitest";

import { contains, haversine, inset, pointAtDistance } from "./geometry";
import type { LngLat } from "./types";

describe("haversine", () => {
  it("measures a degree of latitude as about 111 km", () => {
    expect(haversine([77, 32], [77, 33])).toBeCloseTo(111195, -1);
  });
});

describe("pointAtDistance", () => {
  const line: LngLat[] = [
    [77, 32],
    [77, 32.01],
    [77.01, 32.01],
  ];
  const first = haversine(line[0], line[1]);

  it("finds a point part-way along a segment", () => {
    const [lon, lat] = pointAtDistance(line, first / 2);
    expect(lon).toBeCloseTo(77, 6);
    expect(lat).toBeCloseTo(32.005, 6);
  });

  it("continues onto later segments", () => {
    const [lon, lat] = pointAtDistance(line, first + haversine(line[1], line[2]) / 2);
    expect(lon).toBeCloseTo(77.005, 6);
    expect(lat).toBeCloseTo(32.01, 6);
  });

  it("clamps to the ends", () => {
    expect(pointAtDistance(line, -5)).toEqual([77, 32]);
    expect(pointAtDistance(line, 1e9)).toEqual([77.01, 32.01]);
  });
});

describe("inset", () => {
  it("shrinks a box on every side", () => {
    expect(inset([0, 0, 10, 20], 0.1)).toEqual([1, 2, 9, 18]);
  });
});

describe("contains", () => {
  it("compares boxes", () => {
    expect(contains([0, 0, 10, 10], [1, 1, 9, 9])).toBe(true);
    expect(contains([0, 0, 10, 10], [1, 1, 11, 9])).toBe(false);
  });
});
