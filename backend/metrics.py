from __future__ import annotations

import math
from collections.abc import Sequence

try:
    from .schema import MetricSummary
except ImportError:  # Supports `uvicorn main:app` from backend/.
    from schema import MetricSummary


def polygon_area(points: Sequence[Sequence[float]]) -> float:
    if len(points) < 3:
        return 0
    return abs(sum(
        float(point[0]) * float(points[(index + 1) % len(points)][1])
        - float(points[(index + 1) % len(points)][0]) * float(point[1])
        for index, point in enumerate(points)
    )) / 2


def polygon_perimeter(points: Sequence[Sequence[float]]) -> float:
    if len(points) < 2:
        return 0
    return sum(
        math.hypot(
            float(points[(index + 1) % len(points)][0]) - float(point[0]),
            float(points[(index + 1) % len(points)][1]) - float(point[1]),
        )
        for index, point in enumerate(points)
    )


def calculate_gfa(footprint_area: float, floors: int) -> float:
    return footprint_area * floors


def calculate_fsr(gfa: float, site_area: float) -> float:
    return gfa / site_area if site_area else 0


def calculate_site_coverage(footprint_area: float, site_area: float) -> float:
    return footprint_area / site_area if site_area else 0


def calculate_open_space(site_area: float, footprint_area: float) -> float:
    return max(0, site_area - footprint_area)


def calculate_metrics(
    footprint_area: float,
    perimeter: float,
    floors: int,
    height_m: float,
    site_area: float | None = None,
) -> MetricSummary:
    effective_site_area = site_area or footprint_area * 2.2
    gfa = calculate_gfa(footprint_area, floors)
    return MetricSummary(
        siteArea=round(effective_site_area, 3),
        footprintArea=round(footprint_area, 3),
        gfa=round(gfa, 3),
        fsr=round(calculate_fsr(gfa, effective_site_area), 4),
        siteCoverage=round(
            calculate_site_coverage(footprint_area, effective_site_area), 4
        ),
        openSpace=round(
            calculate_open_space(effective_site_area, footprint_area), 3
        ),
        perimeter=round(perimeter, 3),
        height=round(height_m, 3),
    )


def metric_delta(before: MetricSummary, after: MetricSummary) -> dict[str, float]:
    before_values = before.model_dump()
    after_values = after.model_dump()
    return {
        key: round(float(after_values[key]) - float(before_values[key]), 4)
        for key in after_values
    }
