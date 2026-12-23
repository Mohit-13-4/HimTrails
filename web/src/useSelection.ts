import { useCallback, useEffect, useState } from "react";

import { isPlaceKey } from "./placeKey";

interface Selection {
  trailId: number | null;
  /** See placeKey.ts */
  placeKey: string | null;
}

function readSelection(): Selection {
  const params = new URLSearchParams(window.location.search);
  const id = Number(params.get("trail"));
  const key = params.get("place");
  return {
    trailId: Number.isSafeInteger(id) && id > 0 ? id : null,
    placeKey: key !== null && isPlaceKey(key) ? key : null,
  };
}

/**
 * The open trail and place, kept in the URL (?trail=123, ?place=node-456) so they can be shared and
 * Back works. A trail opened from a place keeps the place, to return to when the trail is closed.
 */
export function useSelection() {
  const [selection, setSelection] = useState(readSelection);

  useEffect(() => {
    const onPopState = () => setSelection(readSelection());
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const change = useCallback((params: Record<string, string | null>) => {
    const url = new URL(window.location.href);
    for (const [name, value] of Object.entries(params)) {
      if (value === null) url.searchParams.delete(name);
      else url.searchParams.set(name, value);
    }
    if (url.href === window.location.href) return; // already open: don't add a step to Back
    window.history.pushState(window.history.state, "", url);
    setSelection(readSelection());
  }, []);

  const selectTrail = useCallback(
    (id: number | null) => change({ trail: id === null ? null : String(id) }),
    [change],
  );
  const selectPlace = useCallback(
    (key: string | null) => change({ place: key, trail: null }),
    [change],
  );

  return { ...selection, selectTrail, selectPlace };
}
