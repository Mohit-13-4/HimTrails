"""Elevation profiles, climb, steepness and a first difficulty rating for each trail."""

import math
from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np

from himtrails_pipeline.dem import Dem, tiles_for
from himtrails_pipeline.graph import WGS84
from himtrails_pipeline.osm import Coordinate, Way

STEP_M = 30  # sampling interval, about one DEM pixel
CLIMB_THRESHOLD_M = 5  # height changes smaller than this are treated as DEM noise
GRADE_WINDOW_M = 200  # steepness is measured over stretches at least this long

DIFFICULTY_LABELS = {1: "easy", 2: "moderate", 3: "hard", 4: "very hard"}

# Minimum difficulty for each OpenStreetMap sac_scale value
SAC_SCALE_MINIMUM = {
    "hiking": 1,
    "mountain_hiking": 2,
    "demanding_mountain_hiking": 3,
    "alpine_hiking": 4,
    "demanding_alpine_hiking": 4,
    "difficult_alpine_hiking": 4,
}


@dataclass(frozen=True)
class Profile:
    distances: np.ndarray  # metres from the start of the trail
    heights: np.ndarray  # metres above sea level
    gain_m: float
    loss_m: float
    max_grade_pct: float

    @property
    def length_m(self) -> float:
        return float(self.distances[-1])


def densify(coordinates: list[Coordinate], step_m: float = STEP_M):
    """Points along a line no more than `step_m` apart, with their distance from the start.

    Returns (lons, lats, distances). Each edge keeps its own vertices, so no corner is cut.
    """
    lons, lats = np.array(coordinates).T
    _, _, edges = WGS84.inv(lons[:-1], lats[:-1], lons[1:], lats[1:])
    edges = np.atleast_1d(edges)
    out_lon, out_lat, out_dist = [lons[:1]], [lats[:1]], [np.zeros(1)]
    start = 0.0
    for i, edge in enumerate(edges):
        parts = max(1, math.ceil(edge / step_m))
        f = np.arange(1, parts + 1) / parts
        out_lon.append(lons[i] + (lons[i + 1] - lons[i]) * f)
        out_lat.append(lats[i] + (lats[i + 1] - lats[i]) * f)
        out_dist.append(start + edge * f)
        start += edge
    return np.concatenate(out_lon), np.concatenate(out_lat), np.concatenate(out_dist)


def climb(heights: np.ndarray, threshold_m: float = CLIMB_THRESHOLD_M) -> tuple[float, float]:
    """Total ascent and descent, ignoring wiggles smaller than the threshold.

    Adding up every small change would count DEM noise as climbing and inflate the totals.
    """
    gain = loss = 0.0
    reference = heights[0]
    for height in heights[1:]:
        change = height - reference
        if abs(change) >= threshold_m:
            gain += max(change, 0)
            loss += max(-change, 0)
            reference = height
    # The end of the trail is a real point, not noise, so count the last stretch to it in full.
    final = heights[-1] - reference
    return gain + max(final, 0), loss + max(-final, 0)


def max_grade(
    distances: np.ndarray, heights: np.ndarray, window_m: float = GRADE_WINDOW_M
) -> float:
    """Steepest average grade, in percent, over any stretch at least `window_m` long.

    Trails shorter than the window are measured end to end.
    """
    if distances[-1] <= window_m:
        return abs(heights[-1] - heights[0]) / distances[-1] * 100 if distances[-1] else 0.0
    ends = np.searchsorted(distances, distances + window_m)
    starts = np.nonzero(ends < len(distances))[0]
    ends = ends[starts]
    grades = np.abs(heights[ends] - heights[starts]) / (distances[ends] - distances[starts])
    return float(grades.max() * 100)


def make_profile(distances: np.ndarray, heights: np.ndarray) -> Profile:
    gain, loss = climb(heights)
    return Profile(distances, heights, gain, loss, max_grade(distances, heights))


def trail_profiles(
    ways: Iterable[Way], nodes: dict[int, Coordinate], dem: Dem
) -> dict[int, Profile]:
    """Elevation profile of each way. Ways with any point missing from the DEM are left out."""
    samples = [(way.id, densify([nodes[n] for n in way.node_ids])) for way in ways]
    if not samples:
        return {}
    lons = np.concatenate([lon for _, (lon, _, _) in samples])
    lats = np.concatenate([lat for _, (_, lat, _) in samples])
    dem.download(tiles_for(lons, lats))
    all_heights = dem.heights(lons, lats)

    profiles = {}
    start = 0
    for way_id, (lon, _, distances) in samples:
        heights = all_heights[start : start + len(lon)]
        start += len(lon)
        if not np.isnan(heights).any():
            profiles[way_id] = make_profile(distances, heights)
    return profiles


def difficulty(p: Profile, sac_scale: str | None) -> int:
    """Difficulty from 1 (easy) to 4 (very hard). Version 1: simple, explainable rules.

    Effort counts 100 m of climbing like 1 km of walking, as in Naismith's rule. Steep ground,
    high altitude and OpenStreetMap's sac_scale can only raise the result.
    """
    effort_km = p.length_m / 1000 + p.gain_m / 100
    level = 1 if effort_km < 5 else 2 if effort_km < 10 else 3 if effort_km < 20 else 4
    if p.max_grade_pct >= 25:
        level = max(level, 2)
    if p.max_grade_pct >= 40:
        level = max(level, 3)
    if p.heights.max() >= 4000:  # risk of altitude sickness
        level = max(level, 3)
    # Values such as "mountain_hiking;hiking" are ambiguous; use the hardest.
    for value in (sac_scale or "").split(";"):
        level = max(level, SAC_SCALE_MINIMUM.get(value.strip(), 1))
    return level
