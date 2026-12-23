import { act, render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { DEFAULT_FILTERS } from "../filters";
import { CHANSHAL, UNNAMED } from "../test/fixtures";
import { MapView, type MapViewProps } from "./MapView";

/**
 * Stands in for MapLibre, which can't draw anything in these tests. Events happen only when a test
 * fires them.
 */
const { FakeMap } = vi.hoisted(() => {
  type Listener = (event?: unknown) => void;
  class FakeMap {
    static current: FakeMap;
    listeners: Record<string, Listener[]> = {};
    /** What is under the pointer, by layer */
    drawn: Record<string, object[]> = {};
    flyTo = vi.fn();
    constructor() {
      FakeMap.current = this;
    }
    on(type: string, listener: Listener) {
      (this.listeners[type] ??= []).push(listener);
    }
    once(type: string, listener: Listener) {
      this.on(type, listener);
    }
    fire(type: string, event?: unknown) {
      for (const listener of this.listeners[type] ?? []) listener(event);
    }
    getBounds() {
      return { getWest: () => 77, getSouth: () => 32, getEast: () => 77.5, getNorth: () => 32.5 };
    }
    getZoom() {
      return 8.3;
    }
    getSource() {
      return { setData: () => {} };
    }
    queryRenderedFeatures(_area: unknown, { layers }: { layers: string[] }) {
      return layers.flatMap((layer) => this.drawn[layer] ?? []);
    }
    addControl() {}
    setFilter() {}
    remove() {}
  }
  return { FakeMap };
});

vi.mock("maplibre-gl", () => ({
  Map: FakeMap,
  GeolocateControl: class {},
  NavigationControl: class {},
  ScaleControl: class {},
  addProtocol: () => {},
  setWorkerUrl: () => {},
}));

function start(changes: Partial<MapViewProps> = {}) {
  const props: MapViewProps = {
    filters: DEFAULT_FILTERS,
    selected: null,
    highlightedId: null,
    hoverPoint: null,
    place: null,
    zoomToPlace: false,
    onMove: vi.fn(),
    onSelect: vi.fn(),
    onSelectPlace: vi.fn(),
    ...changes,
  };
  const { rerender } = render(<MapView {...props} />);
  const update = (next: Partial<MapViewProps>) => rerender(<MapView {...props} {...next} />);
  return { ...props, map: FakeMap.current, update };
}

// MapLibre fires "load" only once every tile in view has arrived, which can take very long on a
// slow connection or computer. It is never fired here: the map has to work without it.
describe("MapView while tiles are still loading", () => {
  it("reports what it shows, so the trails there can be listed", () => {
    const { map, onMove } = start();
    act(() => map.fire("style.load"));
    expect(onMove).toHaveBeenCalledWith([77, 32, 77.5, 32.5]);
  });

  it("moves to a place picked from the search", () => {
    const { map, update } = start();
    act(() => map.fire("style.load"));
    update({ place: CHANSHAL, zoomToPlace: true });
    expect(map.flyTo).toHaveBeenCalledWith({ center: [CHANSHAL.lon, CHANSHAL.lat], zoom: 13 });
  });

  it("moves to a place that was open before the map had any layers", () => {
    const { map } = start({ place: CHANSHAL });
    expect(map.flyTo).not.toHaveBeenCalled();
    act(() => map.fire("style.load"));
    expect(map.flyTo).toHaveBeenCalledOnce();
  });

  it("opens the trails and places drawn so far", () => {
    const { map, onSelect, onSelectPlace } = start();
    act(() => map.fire("style.load"));
    const click = () => map.fire("click", { point: { x: 10, y: 10 } });

    map.drawn["ht-trails"] = [{ id: UNNAMED.id }];
    click();
    expect(onSelect).toHaveBeenCalledWith(UNNAMED.id);

    // Places are drawn over trails.
    map.drawn["ht-pois"] = [{ properties: { osm_type: "node", osm_id: 5 } }];
    click();
    expect(onSelectPlace).toHaveBeenCalledWith("node-5");
    expect(onSelect).toHaveBeenCalledOnce();
  });
});
