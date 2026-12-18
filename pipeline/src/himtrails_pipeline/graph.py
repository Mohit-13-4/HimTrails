"""Turn OpenStreetMap ways into a graph: nodes are junctions and ends, edges are segments."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise

from pyproj import Geod

from himtrails_pipeline.osm import Coordinate, Way

WGS84 = Geod(ellps="WGS84")


@dataclass(frozen=True)
class Segment:
    way_id: int
    seq: int  # position within the way, from 0
    from_node: int
    to_node: int
    coordinates: tuple[Coordinate, ...]
    length_m: float
    tags: dict[str, str]

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        """(min_lon, min_lat, max_lon, max_lat)"""
        lons, lats = zip(*self.coordinates, strict=True)
        return min(lons), min(lats), max(lons), max(lats)


def length_m(coordinates: Iterable[Coordinate]) -> float:
    """Horizontal length in metres on the WGS84 ellipsoid. Ignores elevation change."""
    lons, lats = zip(*coordinates, strict=True)
    return WGS84.line_length(lons, lats)


def _without_repeats(node_ids: tuple[int, ...]) -> list[int]:
    """Drop consecutive duplicate nodes, a common mapping slip that creates zero-length edges."""
    return [n for i, n in enumerate(node_ids) if i == 0 or n != node_ids[i - 1]]


def split_ways(ways: Iterable[Way], nodes: dict[int, Coordinate]) -> list[Segment]:
    """Split ways at every node used more than once, by another way or by the same one.

    Ways that cross without sharing a node (a bridge over a path, say) are not connected in
    OpenStreetMap, so they are not split here either.
    """
    cleaned = [(way, _without_repeats(way.node_ids)) for way in ways]
    uses = Counter(node for _, node_ids in cleaned for node in node_ids)

    segments = []
    for way, node_ids in cleaned:
        last = len(node_ids) - 1
        if last < 1:
            continue
        cuts = [i for i, node in enumerate(node_ids) if i in (0, last) or uses[node] > 1]
        for seq, (start, end) in enumerate(pairwise(cuts)):
            part = node_ids[start : end + 1]
            coordinates = tuple(nodes[node] for node in part)
            segments.append(
                Segment(
                    way.id, seq, part[0], part[-1], coordinates, length_m(coordinates), way.tags
                )
            )
    return segments


def node_degrees(segments: Iterable[Segment]) -> Counter[int]:
    """Number of segment ends at each graph node: 1 is a dead end, 3 or more a junction."""
    return Counter(node for s in segments for node in (s.from_node, s.to_node))


def count_components(segments: Iterable[Segment]) -> int:
    """Number of separate networks, i.e. groups of segments with no trail between them."""
    parent: dict[int, int] = {}

    def find(node: int) -> int:
        parent.setdefault(node, node)
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for segment in segments:
        parent[find(segment.from_node)] = find(segment.to_node)
    return sum(node == root for node, root in parent.items())
