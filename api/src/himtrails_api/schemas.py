"""Shapes of API responses."""

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class Difficulty(StrEnum):
    easy = "easy"
    moderate = "moderate"
    hard = "hard"
    very_hard = "very_hard"


# Stored as 1 to 4 by the pipeline
DIFFICULTY_LEVELS = {1: Difficulty.easy, 2: Difficulty.moderate, 3: Difficulty.hard}
DIFFICULTY_LEVELS[4] = Difficulty.very_hard


class RouteRef(BaseModel):
    id: int = Field(description="OpenStreetMap relation id")
    name: str


class Place(BaseModel):
    osm_type: str = Field(description="node or way")
    osm_id: int
    kind: str = Field(description="pass, peak, camp_site, viewpoint or water")
    name: str
    ele_m: int | None = Field(description="Height above sea level, if mapped")
    lon: float
    lat: float
    osm_url: str


class Description(BaseModel):
    text: str = Field(description="The opening of an English Wikipedia article")
    title: str = Field(
        description="The article's title. It may be about a related place, such as the pass a"
        " peak is named after"
    )
    url: str
    license: str
    license_url: str
    retrieved_at: datetime = Field(description="When the text was copied from Wikipedia")


class PlaceDetail(Place):
    name: str | None = Field(description="Missing for many water sources and viewpoints")
    description: Description | None = Field(
        description="From Wikipedia; null if no article describes the place"
    )
    attribution: list[str]


class TrailSummary(BaseModel):
    id: int = Field(description="OpenStreetMap way id")
    name: str | None = Field(description="The trail's own name; often missing, see routes")
    highway: str = Field(description="OpenStreetMap highway type, such as path or track")
    length_m: float
    gain_m: float | None = Field(description="Total ascent; null if elevation is unavailable")
    loss_m: float | None
    max_ele_m: float | None = Field(description="Highest point, in metres above sea level")
    difficulty: Difficulty | None
    routes: list[RouteRef] = Field(description="Named hiking routes that use this trail")
    bbox: tuple[float, float, float, float] = Field(
        description="min_lon, min_lat, max_lon, max_lat"
    )


class TrailPage(BaseModel):
    total: int = Field(description="Number of trails matching the filters")
    limit: int
    offset: int
    items: list[TrailSummary]


class TrailDetail(TrailSummary):
    surface: str | None
    sac_scale: str | None = Field(description="OpenStreetMap hiking difficulty scale")
    access: str | None
    min_ele_m: float | None
    max_grade_pct: float | None = Field(description="Steepest stretch of at least 200 m")
    tags: dict[str, str] = Field(description="All OpenStreetMap tags")
    osm_url: str
    geometry: dict[str, Any] = Field(description="GeoJSON LineString")
    profile: list[tuple[float, float]] | None = Field(
        description="[distance_m, elevation_m] about every 30 m from the start"
    )
    attribution: list[str]
