import { useCallback, useEffect, useState } from "react";

function readTrailId(): number | null {
  const value = Number(new URLSearchParams(window.location.search).get("trail"));
  return Number.isSafeInteger(value) && value > 0 ? value : null;
}

/** The selected trail, kept in the URL (?trail=123) so it can be shared and Back works. */
export function useSelectedTrail(): [number | null, (id: number | null) => void] {
  const [id, setId] = useState(readTrailId);

  useEffect(() => {
    const onPopState = () => setId(readTrailId());
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const select = useCallback((next: number | null) => {
    const url = new URL(window.location.href);
    if (next === null) url.searchParams.delete("trail");
    else url.searchParams.set("trail", String(next));
    window.history.pushState(window.history.state, "", url);
    setId(next);
  }, []);

  return [id, select];
}
