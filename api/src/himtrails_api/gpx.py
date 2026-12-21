"""Build GPX files, the format GPS devices and hiking apps exchange tracks in."""

from bisect import bisect_left
from xml.etree import ElementTree as ET

NAMESPACE = "http://www.topografix.com/GPX/1/1"


def interpolate(distance: float, profile: list[tuple[float, float]]) -> float:
    """Elevation at `distance` along the trail, by linear interpolation of the profile."""
    distances = [d for d, _ in profile]
    i = bisect_left(distances, distance)
    if i == 0:
        return profile[0][1]
    if i == len(profile):
        return profile[-1][1]
    (d0, e0), (d1, e1) = profile[i - 1], profile[i]
    return e0 if d1 == d0 else e0 + (e1 - e0) * (distance - d0) / (d1 - d0)


def build(
    name: str,
    link: str,
    points: list[tuple[float, float, float]],
    profile: list[tuple[float, float]] | None,
    attribution: str,
) -> bytes:
    """GPX 1.1 track. `points` are (lon, lat, distance_m from start)."""
    ET.register_namespace("", NAMESPACE)

    def element(parent, tag, text=None, **attributes):
        node = ET.SubElement(parent, f"{{{NAMESPACE}}}{tag}", attributes)
        node.text = text
        return node

    gpx = ET.Element(f"{{{NAMESPACE}}}gpx", version="1.1", creator="HimTrails")
    metadata = element(gpx, "metadata")
    element(metadata, "name", name)
    element(metadata, "desc", attribution)
    element(element(metadata, "link", href=link), "text", "OpenStreetMap")
    track = element(gpx, "trk")
    element(track, "name", name)
    segment = element(track, "trkseg")
    for lon, lat, distance in points:
        point = element(segment, "trkpt", lat=f"{lat:.7f}", lon=f"{lon:.7f}")
        if profile:
            element(point, "ele", f"{interpolate(distance, profile):.0f}")
    return ET.tostring(gpx, encoding="utf-8", xml_declaration=True)
