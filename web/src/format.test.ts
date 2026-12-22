import { describe, expect, it } from "vitest";

import { formatDistance, formatHeight, trailTitle } from "./format";
import { HAMTA, UNNAMED } from "./test/fixtures";

describe("formatDistance", () => {
  it.each([
    [0, "0 m"],
    [950, "950 m"],
    [1234, "1.2 km"],
    [16285, "16 km"],
  ])("%d m is %s", (metres, text) => expect(formatDistance(metres)).toBe(text));
});

describe("formatHeight", () => {
  it("groups thousands", () => expect(formatHeight(4295)).toBe("4,295 m"));
  it("shows a dash when unknown", () => expect(formatHeight(null)).toBe("–"));
});

describe("trailTitle", () => {
  it("prefers the trail's own name", () => expect(trailTitle(HAMTA)).toBe("Hamta Pass Trek"));
  it("falls back to its route", () =>
    expect(trailTitle({ ...HAMTA, name: null })).toBe("Hampta Pass"));
  it("falls back to its type", () => expect(trailTitle(UNNAMED)).toBe("Unnamed track"));
});
