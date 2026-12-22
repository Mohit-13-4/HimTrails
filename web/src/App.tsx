import { useCallback, useEffect, useMemo, useState } from "react";

import { ApiError, fetchTrail, fetchTrails, isAbort } from "./api";
import { Credits } from "./components/Credits";
import { MapView } from "./components/MapView";
import { SearchFilters } from "./components/SearchFilters";
import { TrailDetails } from "./components/TrailDetails";
import { TrailList } from "./components/TrailList";
import { DEFAULT_FILTERS, type Filters } from "./filters";
import { pointAtDistance } from "./geometry";
import type { Bbox, TrailDetail, TrailSummary } from "./types";
import { useSelectedTrail } from "./useSelectedTrail";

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
  const [loading, setLoading] = useState(false);
  const [listError, setListError] = useState<string | null>(null);
  const [highlightedId, setHighlightedId] = useState<number | null>(null);

  const [selectedId, select] = useSelectedTrail();
  const [selected, setSelected] = useState<TrailDetail | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [hoverDistance, setHoverDistance] = useState<number | null>(null);

  // The list: trails in view that match the filters
  useEffect(() => {
    if (!bbox) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setLoading(true);
      fetchTrails(filters, bbox, 0, controller.signal)
        .then((page) => {
          setItems(page.items);
          setTotal(page.total);
          setListError(null);
        })
        .catch((error) => isAbort(error) || setListError(message(error)))
        .finally(() => controller.signal.aborted || setLoading(false));
    }, DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [filters, bbox]);

  const loadMore = useCallback(() => {
    setLoading(true);
    fetchTrails(filters, bbox, items.length)
      .then((page) => {
        setItems((current) => [...current, ...page.items]);
        setTotal(page.total);
      })
      .catch((error) => setListError(message(error)))
      .finally(() => setLoading(false));
  }, [filters, bbox, items.length]);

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
  return (
    <div className="app">
      <aside className="sidebar">
        <header className="brand">
          <h1>HimTrails</h1>
          <p>Free trail maps for Himachal Pradesh</p>
        </header>
        <div className="panel">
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
              <SearchFilters filters={filters} onChange={setFilters} />
              <TrailList
                items={items}
                total={total}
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
        onMove={setBbox}
        onSelect={select}
      />
    </div>
  );
}
