import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ApiError, fetchPlace, fetchPlaces, fetchTrail, fetchTrails, isAbort } from "./api";
import { Credits } from "./components/Credits";
import { MapView } from "./components/MapView";
import { PlaceDetails } from "./components/PlaceDetails";
import { PlaceList } from "./components/PlaceList";
import { SearchFilters } from "./components/SearchFilters";
import { TrailDetails } from "./components/TrailDetails";
import { TrailList } from "./components/TrailList";
import { DEFAULT_FILTERS, type Filters, searchText } from "./filters";
import { pointAtDistance } from "./geometry";
import { placeKey as keyOf } from "./placeKey";
import type { Bbox, Place, PlaceDetail, TrailDetail, TrailSummary } from "./types";
import { useSelection } from "./useSelection";

/** Wait this long after the last change to the map or filters before asking the API. */
const DEBOUNCE_MS = 250;

function message(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong. Please try again.";
}

export function App() {
  const [filters, setFilters] = useState<Filters>(DEFAULT_FILTERS);
  const [bbox, setBbox] = useState<Bbox | null>(null);
  const [items, setItems] = useState<TrailSummary[]>([]);
  const [total, setTotal] = useState<number | null>(null);
  /** Whether the list holds search results, rather than the trails in view */
  const [listIsSearch, setListIsSearch] = useState(false);
  const [loading, setLoading] = useState(false);
  const [listError, setListError] = useState<string | null>(null);
  const [highlightedId, setHighlightedId] = useState<number | null>(null);
  const [places, setPlaces] = useState<Place[]>([]);

  const { trailId: selectedId, placeKey, selectTrail: select, selectPlace } = useSelection();
  const [place, setPlace] = useState<PlaceDetail | null>(null);
  const [placeError, setPlaceError] = useState<string | null>(null);
  /** The place last picked from the search, which the map zooms to */
  const [picked, setPicked] = useState<Place | null>(null);
  const panel = useRef<HTMLDivElement>(null);
  const [selected, setSelected] = useState<TrailDetail | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [hoverDistance, setHoverDistance] = useState<number | null>(null);

  // A search covers the whole state. Without one, the list shows the trails in view.
  const query = searchText(filters);
  const listBbox = query ? null : bbox;

  // The list: trails that match the filters
  useEffect(() => {
    if (!query && !listBbox) return; // wait for the map to report its view
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setLoading(true);
      fetchTrails(filters, listBbox, 0, controller.signal)
        .then((page) => {
          setItems(page.items);
          setTotal(page.total);
          setListIsSearch(Boolean(query));
          setListError(null);
        })
        .catch((error) => isAbort(error) || setListError(message(error)))
        .finally(() => controller.signal.aborted || setLoading(false));
    }, DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [filters, query, listBbox]);

  // Places matching the search, as many treks are known by a pass or peak on the way
  useEffect(() => {
    if (!query) {
      setPlaces([]);
      return;
    }
    const controller = new AbortController();
    const timer = setTimeout(() => {
      fetchPlaces(query, controller.signal)
        .then(setPlaces)
        .catch((error) => isAbort(error) || setPlaces([]));
    }, DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  const changeFilters = useCallback(
    (next: Filters) => {
      if (next.q !== filters.q) selectPlace(null);
      setFilters(next);
    },
    [filters.q, selectPlace],
  );

  // Show the place on the map, and list the trails around it instead of the search results.
  const choosePlace = useCallback(
    (chosen: Place) => {
      setPicked(chosen);
      selectPlace(keyOf(chosen));
      setFilters((current) => ({ ...current, q: "" }));
    },
    [selectPlace],
  );

  // A click on the map: the place is already in view, so the map stays where it is.
  const clickPlace = useCallback(
    (key: string) => {
      setPicked(null);
      selectPlace(key);
    },
    [selectPlace],
  );

  // The open place's details
  useEffect(() => {
    setPlace(null);
    setPlaceError(null);
    if (placeKey === null) {
      setPicked(null);
      return;
    }
    if (panel.current) panel.current.scrollTop = 0; // they are shown at the top
    const controller = new AbortController();
    fetchPlace(placeKey, controller.signal)
      .then(setPlace)
      .catch((error) => isAbort(error) || setPlaceError(message(error)));
    return () => controller.abort();
  }, [placeKey]);

  const loadMore = useCallback(() => {
    setLoading(true);
    fetchTrails(filters, listBbox, items.length)
      .then((page) => {
        setItems((current) => [...current, ...page.items]);
        setTotal(page.total);
      })
      .catch((error) => setListError(message(error)))
      .finally(() => setLoading(false));
  }, [filters, listBbox, items.length]);

  // The selected trail's details
  useEffect(() => {
    setHoverDistance(null);
    if (selectedId === null) {
      setSelected(null);
      setDetailError(null);
      return;
    }
    const controller = new AbortController();
    fetchTrail(selectedId, controller.signal)
      .then((trail) => {
        setSelected(trail);
        setDetailError(null);
      })
      .catch((error) => isAbort(error) || setDetailError(message(error)));
    return () => controller.abort();
  }, [selectedId]);

  const hoverPoint = useMemo(
    () =>
      selected && hoverDistance !== null
        ? pointAtDistance(selected.geometry.coordinates, hoverDistance)
        : null,
    [selected, hoverDistance],
  );

  const showDetails = selectedId !== null;
  const wasPicked = picked !== null && keyOf(picked) === placeKey;
  // Until the details of a newly opened place arrive, `place` may still be the one before it.
  const openPlace = place && keyOf(place) === placeKey ? place : null;
  return (
    <div className="app">
      <aside className="sidebar">
        <header className="brand">
          <h1>HimTrails</h1>
          <p>Free trail maps for Himachal Pradesh</p>
        </header>
        <div className="panel" ref={panel}>
          {showDetails ? (
            selected?.id === selectedId ? (
              <TrailDetails
                trail={selected}
                onClose={() => select(null)}
                onHoverDistance={setHoverDistance}
              />
            ) : detailError ? (
              <>
                <button type="button" className="link-button" onClick={() => select(null)}>
                  ← All trails
                </button>
                <p className="message error">{detailError}</p>
              </>
            ) : (
              <p className="message">Loading trail…</p>
            )
          ) : (
            <>
              {openPlace ? (
                <PlaceDetails place={openPlace} onClose={() => selectPlace(null)} />
              ) : placeError ? (
                <p className="message error">{placeError}</p>
              ) : (
                placeKey && <p className="message">Loading place…</p>
              )}
              <SearchFilters filters={filters} onChange={changeFilters} />
              {query && <PlaceList places={places} onChoose={choosePlace} />}
              <TrailList
                items={items}
                total={total}
                searching={listIsSearch}
                hasPlaces={places.length > 0}
                loading={loading}
                error={listError}
                onSelect={select}
                onHighlight={setHighlightedId}
                onLoadMore={loadMore}
              />
            </>
          )}
        </div>
        <Credits />
      </aside>
      <MapView
        filters={filters}
        selected={showDetails ? selected : null}
        highlightedId={highlightedId}
        hoverPoint={hoverPoint}
        place={openPlace ?? (wasPicked ? picked : null)}
        zoomToPlace={wasPicked}
        onMove={setBbox}
        onSelect={select}
        onSelectPlace={clickPlace}
      />
    </div>
  );
}
