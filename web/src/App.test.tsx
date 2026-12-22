import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";
import type { MapViewProps } from "./components/MapView";
import { detail, fakeApi, HAMTA, UNNAMED } from "./test/fixtures";

// The real map needs WebGL. This stand-in reports the view once, and shows what it was given.
vi.mock("./components/MapView", async () => {
  const { useEffect } = await import("react");
  return {
    MapView: (props: MapViewProps) => {
      useEffect(() => props.onMove([77, 32, 77.5, 32.5]), []);
      return (
        <div data-testid="map">
          <span data-testid="map-selected">{props.selected?.id ?? "none"}</span>
          <span data-testid="map-hover">{props.hoverPoint?.join(",") ?? "none"}</span>
          <span data-testid="map-filter">{JSON.stringify(props.filters.difficulty)}</span>
          <button onClick={() => props.onSelect(UNNAMED.id)}>Click trail on map</button>
        </div>
      );
    },
  };
});

const PAGE = { total: 2, limit: 20, offset: 0, items: [HAMTA, UNNAMED] };

function start(routes: Record<string, unknown> = {}) {
  const api = fakeApi({
    "/api/trails": PAGE,
    [`/api/trails/${HAMTA.id}`]: detail(HAMTA),
    [`/api/trails/${UNNAMED.id}`]: detail(UNNAMED, { profile: null }),
    ...routes,
  });
  vi.stubGlobal("fetch", vi.fn(api.fetch));
  render(<App />);
  return api;
}

beforeEach(() => window.history.replaceState(null, "", "/"));
afterEach(() => vi.unstubAllGlobals());

describe("App", () => {
  it("lists the trails in view", async () => {
    const api = start();
    expect(await screen.findByText("Hamta Pass Trek")).toBeInTheDocument();
    expect(screen.getByText("Unnamed track")).toBeInTheDocument();
    expect(screen.getByText("2 trails in this area")).toBeInTheDocument();
    expect(api.calls).toContain(
      "/api/trails?bbox=77.00000%2C32.00000%2C77.50000%2C32.50000&limit=20",
    );
  });

  it("filters both the list and the map", async () => {
    const api = start();
    await screen.findByText("Hamta Pass Trek");
    await userEvent.click(screen.getByRole("button", { name: "Hard" }));
    await waitFor(() => expect(api.calls.at(-1)).toContain("difficulty=hard"));
    expect(screen.getByTestId("map-filter")).toHaveTextContent('["hard"]');

    await userEvent.click(screen.getByRole("button", { name: "Clear search and filters" }));
    await waitFor(() => expect(api.calls.at(-1)).not.toContain("difficulty"));
  });

  it("opens a trail from the list and goes back", async () => {
    start();
    await userEvent.click(await screen.findByText("Hamta Pass Trek"));
    expect(await screen.findByRole("heading", { name: "Hamta Pass Trek" })).toBeInTheDocument();
    expect(window.location.search).toBe(`?trail=${HAMTA.id}`);
    expect(screen.getByTestId("map-selected")).toHaveTextContent(String(HAMTA.id));

    await userEvent.click(screen.getByRole("button", { name: "← All trails" }));
    expect(await screen.findByText("2 trails in this area")).toBeInTheDocument();
    expect(window.location.search).toBe("");
    expect(screen.getByTestId("map-selected")).toHaveTextContent("none");
  });

  it("follows the browser's Back button", async () => {
    start();
    await userEvent.click(await screen.findByText("Hamta Pass Trek"));
    await screen.findByRole("heading", { name: "Hamta Pass Trek" });
    act(() => {
      window.history.pushState(null, "", "/");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(await screen.findByText("2 trails in this area")).toBeInTheDocument();
  });

  it("opens the trail named in a shared link", async () => {
    window.history.replaceState(null, "", `/?trail=${HAMTA.id}`);
    start();
    expect(await screen.findByRole("heading", { name: "Hamta Pass Trek" })).toBeInTheDocument();
  });

  it("opens a trail clicked on the map", async () => {
    start();
    await userEvent.click(screen.getByRole("button", { name: "Click trail on map" }));
    expect(await screen.findByRole("heading", { name: "Unnamed track" })).toBeInTheDocument();
  });

  it("marks the map where the pointer is on the elevation chart", async () => {
    start();
    await userEvent.click(await screen.findByText("Hamta Pass Trek"));
    const chart = await screen.findByRole("img", { name: /Elevation profile/ });
    chart.getBoundingClientRect = () => ({ left: 0, width: 100 }) as DOMRect;
    fireEvent.pointerMove(chart, { clientX: 100 }); // the end of the trail
    expect(screen.getByTestId("map-hover")).toHaveTextContent("77,32.01");
    fireEvent.pointerLeave(chart);
    expect(screen.getByTestId("map-hover")).toHaveTextContent("none");
  });

  it("explains when the API can't be reached", async () => {
    start({ "/api/trails": new TypeError("Failed to fetch") });
    expect(
      await screen.findByText("Can't reach the HimTrails API. Is it running?"),
    ).toBeInTheDocument();
  });

  it("explains when a shared trail no longer exists", async () => {
    window.history.replaceState(null, "", "/?trail=999");
    start();
    expect(await screen.findByText("This trail doesn't exist (any more).")).toBeInTheDocument();
    const panel = screen.getByRole("complementary");
    await userEvent.click(within(panel).getByRole("button", { name: "← All trails" }));
    expect(await screen.findByText("2 trails in this area")).toBeInTheDocument();
  });
});
