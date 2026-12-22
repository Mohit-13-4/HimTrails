import { describe, expect, it } from "vitest";

import { INITIAL_VIEW } from "./config";
import { initialView } from "./mapHash";

describe("initialView", () => {
  it("reads the map position from the URL hash", () => {
    expect(initialView("#map=11.5/32.27/77.22")).toEqual({ center: [77.22, 32.27], zoom: 11.5 });
    expect(initialView("#other=1&map=10/31/77/20/30")).toEqual({ center: [77, 31], zoom: 10 });
  });

  it.each(["", "#map=", "#map=a/b/c", "#map=11/32", "#map=40/32/77", "#map=10/95/77"])(
    "falls back to the default view for %j",
    (hash) => expect(initialView(hash)).toEqual(INITIAL_VIEW),
  );
});
