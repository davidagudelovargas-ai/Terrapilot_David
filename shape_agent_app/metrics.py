from __future__ import annotations

import math
from dataclasses import replace

from .state import DesignState
from .utils import bounds, clamp, polygon_area, polygon_perimeter


def calculate_metrics(state: DesignState) -> DesignState:
    if not state.has_geometry:
        return state
    site_area = polygon_area(state.site_polygon)
    footprint_area = max(0.0, polygon_area(state.footprint_vertices) - state.courtyard_area)
    gfa = footprint_area * state.floors
    fsr = gfa / max(site_area, 0.01)
    coverage = footprint_area / max(site_area, 0.01)
    open_space = max(0.0, site_area - footprint_area)
    perimeter = polygon_perimeter(state.footprint_vertices)
    compactness = clamp(4.0 * math.pi * footprint_area / max(perimeter**2, 0.01) * 100.0, 0.0, 100.0)

    orientation_distance = abs((state.rotation % 90.0) - 35.0)
    orientation_score = 100.0 * (1.0 - min(orientation_distance, 45.0) / 45.0)
    _, _, min_y, max_y = bounds(state.footprint_vertices)
    depth_score = 100.0 * (1.0 - clamp(((max_y - min_y) - 6.0) / 18.0, 0.0, 1.0))
    open_space_ratio = open_space / max(site_area, 0.01)
    courtyard_bonus = clamp(state.courtyard_area / max(footprint_area, 1.0), 0.0, 0.35) * 100.0
    daylight = clamp(
        0.35 * orientation_score
        + 0.35 * depth_score
        + 0.22 * open_space_ratio * 100.0
        + 0.08 * courtyard_bonus,
        0.0,
        100.0,
    )
    coverage_score = clamp(100.0 - abs(coverage - 0.42) * 135.0, 0.0, 100.0)
    fsr_score = clamp(100.0 - max(0.0, fsr - 2.2) * 45.0, 0.0, 100.0)
    overall = clamp(0.35 * coverage_score + 0.25 * fsr_score + 0.20 * compactness + 0.20 * daylight, 0.0, 100.0)

    return replace(
        state,
        site_area=round(site_area, 1),
        footprint_area=round(footprint_area, 1),
        gfa=round(gfa, 1),
        fsr=round(fsr, 2),
        site_coverage=round(coverage, 3),
        open_space=round(open_space, 1),
        perimeter=round(perimeter, 1),
        compactness=round(compactness, 1),
        daylight_score=round(daylight, 1),
        overall_score=round(overall, 1),
        height=round(state.floors * state.floor_height + state.roof_height, 1),
    )


def metrics_dict(state: DesignState) -> dict[str, float]:
    measured = calculate_metrics(state)
    return {
        "site_area": measured.site_area,
        "footprint_area": measured.footprint_area,
        "gfa": measured.gfa,
        "fsr": measured.fsr,
        "site_coverage": measured.site_coverage,
        "open_space": measured.open_space,
        "perimeter": measured.perimeter,
        "compactness": measured.compactness,
        "daylight_score": measured.daylight_score,
        "overall_score": measured.overall_score,
    }
