"""TerraPilot Shape Agent MVP 2.

A standalone, rule-based, chat-first architectural massing prototype.

Install and run:
    pip install streamlit plotly numpy
    streamlit run shape_agent_mvp_2.py
"""

from __future__ import annotations

import copy
import json
import math
import re
from dataclasses import asdict, dataclass, field, replace
from typing import Callable

import numpy as np
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots


# =============================================================================
# Design state and result models
# =============================================================================


@dataclass
class DesignState:
    site_width: float = 20.0
    site_depth: float = 24.0
    site_shape: str = "Rectangle"
    site_area: float = 0.0
    site_polygon: list[tuple[float, float]] = field(default_factory=list)
    building_style: str = "Modern"
    building_type: str = "House"
    floors: int = 2
    floor_height: float = 3.3
    roof_height: float = 1.4
    roof_type: str = "Low pitch"
    footprint_vertices: list[tuple[float, float]] = field(default_factory=list)
    footprint_area: float = 0.0
    gfa: float = 0.0
    fsr: float = 0.0
    site_coverage: float = 0.0
    open_space: float = 0.0
    courtyard_area: float = 0.0
    rotation: float = 0.0
    height: float = 0.0
    daylight_score: float = 0.0
    compactness_score: float = 0.0
    feasibility_score: float = 0.0
    design_notes: list[str] = field(default_factory=list)
    iteration_number: int = 0


@dataclass
class AgentResult:
    prompt: str
    intent: str
    actions: list[str]
    reasoning: list[str]
    suggestions: list[str]
    before: DesignState
    after: DesignState
    response: str


Action = tuple[str, Callable[[DesignState], tuple[DesignState, str]]]


# =============================================================================
# Polygon utilities
# =============================================================================


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def polygon_area(vertices: list[tuple[float, float]]) -> float:
    if len(vertices) < 3:
        return 0.0
    points = np.asarray(vertices, dtype=float)
    return abs(
        float(
            np.dot(points[:, 0], np.roll(points[:, 1], -1))
            - np.dot(points[:, 1], np.roll(points[:, 0], -1))
        )
        / 2.0
    )


def signed_polygon_area(vertices: list[tuple[float, float]]) -> float:
    points = np.asarray(vertices, dtype=float)
    return float(
        np.dot(points[:, 0], np.roll(points[:, 1], -1))
        - np.dot(points[:, 1], np.roll(points[:, 0], -1))
    ) / 2.0


def polygon_perimeter(vertices: list[tuple[float, float]]) -> float:
    points = np.asarray(vertices, dtype=float)
    return float(np.linalg.norm(points - np.roll(points, 1, axis=0), axis=1).sum())


def polygon_centroid(vertices: list[tuple[float, float]]) -> tuple[float, float]:
    points = np.asarray(vertices, dtype=float)
    return float(points[:, 0].mean()), float(points[:, 1].mean())


def scale_polygon(
    vertices: list[tuple[float, float]], factor_x: float, factor_y: float | None = None
) -> list[tuple[float, float]]:
    factor_y = factor_x if factor_y is None else factor_y
    cx, cy = polygon_centroid(vertices)
    return [((x - cx) * factor_x + cx, (y - cy) * factor_y + cy) for x, y in vertices]


def rotate_polygon(
    vertices: list[tuple[float, float]], angle: float
) -> list[tuple[float, float]]:
    cx, cy = polygon_centroid(vertices)
    radians = math.radians(angle)
    cosine, sine = math.cos(radians), math.sin(radians)
    rotated = []
    for x, y in vertices:
        local_x, local_y = x - cx, y - cy
        rotated.append(
            (
                local_x * cosine - local_y * sine + cx,
                local_x * sine + local_y * cosine + cy,
            )
        )
    return rotated


def rectangle_polygon(width: float, depth: float) -> list[tuple[float, float]]:
    return [
        (-width / 2, -depth / 2),
        (width / 2, -depth / 2),
        (width / 2, depth / 2),
        (-width / 2, depth / 2),
    ]


def l_polygon(width: float, depth: float, notch_ratio: float = 0.42) -> list[tuple[float, float]]:
    x0, x1 = -width / 2, width / 2
    y0, y1 = -depth / 2, depth / 2
    notch_x = x0 + width * (1.0 - notch_ratio)
    notch_y = y0 + depth * (1.0 - notch_ratio)
    return [(x0, y0), (x1, y0), (x1, notch_y), (notch_x, notch_y), (notch_x, y1), (x0, y1)]


def bounds(vertices: list[tuple[float, float]]) -> tuple[float, float, float, float]:
    xs = [point[0] for point in vertices]
    ys = [point[1] for point in vertices]
    return min(xs), max(xs), min(ys), max(ys)


# =============================================================================
# Site and building generation
# =============================================================================


def create_rectangular_site(width: float, depth: float) -> list[tuple[float, float]]:
    return rectangle_polygon(width, depth)


def create_l_shaped_site(
    width: float, depth: float, notch_ratio: float = 0.42
) -> list[tuple[float, float]]:
    return l_polygon(width, depth, notch_ratio)


def fit_footprint_inside_site(state: DesignState) -> DesignState:
    """Conservatively fit the footprint inside the site's bounding extents."""

    sx0, sx1, sy0, sy1 = bounds(state.site_polygon)
    fx0, fx1, fy0, fy1 = bounds(state.footprint_vertices)
    available_width = max(3.0, (sx1 - sx0) - 2.4)
    available_depth = max(3.0, (sy1 - sy0) - 2.4)
    footprint_width = max(fx1 - fx0, 0.01)
    footprint_depth = max(fy1 - fy0, 0.01)
    factor = min(1.0, available_width / footprint_width, available_depth / footprint_depth)
    footprint = scale_polygon(state.footprint_vertices, factor)

    # On first adaptation, an L-site receives an L-footprint so the building
    # avoids the missing plot corner. Once it is L-shaped, later edits persist.
    if (
        state.site_shape == "L-shaped"
        and state.building_type != "Tower"
        and len(state.footprint_vertices) != 6
    ):
        target_width = min(available_width, state.site_width * 0.67)
        target_depth = min(available_depth, state.site_depth * 0.67)
        footprint = l_polygon(target_width, target_depth, 0.40)

    return replace(state, footprint_vertices=footprint)


def generate_basic_house_footprint(state: DesignState) -> DesignState:
    site_area = polygon_area(state.site_polygon)
    target_coverage = 0.40 if state.building_type == "House" else 0.34
    target_area = site_area * target_coverage
    aspect = 1.28 if state.building_type != "Bar building" else 3.2
    depth = math.sqrt(target_area / aspect)
    width = target_area / max(depth, 0.1)
    footprint = rectangle_polygon(width, depth)
    return fit_footprint_inside_site(replace(state, footprint_vertices=footprint))


def generate_french_house_on_site(state: DesignState) -> DesignState:
    state = replace(
        state,
        building_style="French",
        building_type="House",
        roof_type="Mansard-inspired",
        roof_height=max(state.roof_height, 2.6),
        floor_height=3.3,
    )
    site_area = polygon_area(state.site_polygon)
    target_area = site_area * (0.42 if state.site_shape == "Rectangle" else 0.34)
    aspect = 1.35
    depth = math.sqrt(target_area / aspect)
    width = target_area / max(depth, 0.1)
    footprint = rectangle_polygon(width, depth)
    state = replace(
        state,
        footprint_vertices=footprint,
        design_notes=[
            "Symmetrical French-style massing",
            "Mansard-inspired roof profile",
            "Garden setback retained around the house",
        ],
    )
    return fit_footprint_inside_site(state)


def create_roof_geometry(state: DesignState) -> dict[str, object]:
    """Return a simple roof description used by the 3D renderer."""

    points = np.asarray(state.footprint_vertices, dtype=float)
    min_x, max_x, min_y, max_y = bounds(state.footprint_vertices)
    base_z = state.floors * state.floor_height
    centre_x, centre_y = polygon_centroid(state.footprint_vertices)
    if state.roof_type in ("Mansard-inspired", "Pitched"):
        ridge_along_x = (max_x - min_x) >= (max_y - min_y)
        return {
            "kind": "ridge",
            "base_z": base_z,
            "top_z": base_z + state.roof_height,
            "ridge_along_x": ridge_along_x,
            "centre": (centre_x, centre_y),
            "bounds": (min_x, max_x, min_y, max_y),
        }
    return {
        "kind": "flat",
        "base_z": base_z,
        "top_z": base_z + state.roof_height,
        "points": points.tolist(),
    }


# =============================================================================
# Metrics
# =============================================================================


def calculate_metrics(
    state: DesignState,
    previous: DesignState | None = None,
    intent: str = "",
) -> DesignState:
    site_area = polygon_area(state.site_polygon)
    footprint_area = polygon_area(state.footprint_vertices)
    gfa = footprint_area * state.floors
    fsr = gfa / max(site_area, 0.01)
    coverage = footprint_area / max(site_area, 0.01)
    open_space = max(0.0, site_area - footprint_area)
    height = state.floors * state.floor_height + state.roof_height

    perimeter = polygon_perimeter(state.footprint_vertices)
    raw_compactness = 4.0 * math.pi * footprint_area / max(perimeter**2, 0.01)
    compactness_score = clamp(raw_compactness * 100.0, 0.0, 100.0)

    orientation_distance = abs((state.rotation % 90.0) - 35.0)
    orientation_score = 100.0 * (1.0 - min(orientation_distance, 45.0) / 45.0)
    open_space_ratio = open_space / max(site_area, 0.01)
    depth = bounds(state.footprint_vertices)[3] - bounds(state.footprint_vertices)[2]
    depth_score = 100.0 * (1.0 - clamp((depth - 6.0) / 18.0, 0.0, 1.0))
    courtyard_bonus = clamp(state.courtyard_area / max(footprint_area, 1.0), 0.0, 0.35) * 100
    daylight_score = (
        0.35 * orientation_score
        + 0.35 * depth_score
        + 0.22 * open_space_ratio * 100
        + 0.08 * courtyard_bonus
    )

    coverage_fit = 100.0 - abs(coverage - 0.42) * 135.0
    fsr_fit = 100.0 - max(0.0, fsr - 2.2) * 45.0
    boundary_fit = 100.0 if footprint_area <= site_area * 0.72 else 55.0
    feasibility = 0.40 * coverage_fit + 0.35 * fsr_fit + 0.25 * boundary_fit
    if state.site_shape == "L-shaped" and len(state.footprint_vertices) == 6:
        feasibility += 5.0

    return replace(
        state,
        site_area=round(site_area, 1),
        footprint_area=round(footprint_area, 1),
        gfa=round(gfa, 1),
        fsr=round(fsr, 2),
        site_coverage=round(coverage, 3),
        open_space=round(open_space, 1),
        height=round(height, 1),
        daylight_score=round(clamp(daylight_score, 0.0, 100.0), 1),
        compactness_score=round(compactness_score, 1),
        feasibility_score=round(clamp(feasibility, 0.0, 100.0), 1),
    )


# =============================================================================
# Manipulation functions
# =============================================================================


def change_site_to_l_shape(state: DesignState) -> tuple[DesignState, str]:
    site = create_l_shaped_site(state.site_width, state.site_depth, 0.42)
    updated = replace(
        state,
        site_shape="L-shaped",
        site_polygon=site,
        design_notes=state.design_notes + ["Building refitted to the L-shaped plot"],
    )
    updated = fit_footprint_inside_site(updated)
    return updated, "Changed the site to an L-shaped plot and refitted the remembered building."


def increase_floors(state: DesignState, target: int | None = None) -> tuple[DesignState, str]:
    floors = target if target is not None else state.floors + 1
    floors = max(1, floors)
    return replace(state, floors=floors), f"Set the building to {floors} floors."


def reduce_footprint_keep_gfa(state: DesignState) -> tuple[DesignState, str]:
    original_gfa = state.footprint_area * state.floors
    reduced = scale_polygon(state.footprint_vertices, 0.82)
    new_area = polygon_area(reduced)
    floors = max(state.floors, math.ceil(original_gfa / max(new_area, 0.1)))
    target_footprint_area = original_gfa / floors
    correction = math.sqrt(target_footprint_area / max(new_area, 0.01))
    reduced = scale_polygon(reduced, correction)
    return (
        replace(state, footprint_vertices=reduced, floors=floors),
        f"Reduced the footprint and increased the building to {floors} floors while retaining the same GFA.",
    )


def add_courtyard(state: DesignState) -> tuple[DesignState, str]:
    footprint_area = polygon_area(state.footprint_vertices)
    courtyard = max(8.0, footprint_area * 0.16)
    updated = replace(
        state,
        courtyard_area=courtyard,
        building_type="Courtyard house",
        design_notes=state.design_notes + ["Central open courtyard introduced"],
    )
    return updated, f"Added an approximately {courtyard:.1f} sqm courtyard within the mass."


def stretch_side_wing(state: DesignState) -> tuple[DesignState, str]:
    if len(state.footprint_vertices) != 6:
        footprint = l_polygon(
            min(state.site_width * 0.66, 18.0),
            min(state.site_depth * 0.66, 18.0),
            0.38,
        )
    else:
        min_x = min(x for x, _ in state.footprint_vertices)
        threshold = min_x + (bounds(state.footprint_vertices)[1] - min_x) * 0.35
        footprint = [
            (x - 2.0 if x <= threshold else x, y)
            for x, y in state.footprint_vertices
        ]
    return replace(state, footprint_vertices=footprint), "Extended one side wing while preserving the main volume."


def make_plan_l_shaped(state: DesignState) -> tuple[DesignState, str]:
    min_x, max_x, min_y, max_y = bounds(state.footprint_vertices)
    footprint = l_polygon(max_x - min_x, max_y - min_y, 0.38)
    return (
        replace(
            state,
            footprint_vertices=footprint,
            design_notes=state.design_notes + ["Plan reshaped into two connected wings"],
        ),
        "Reshaped the footprint into an L plan with two connected wings.",
    )


def rotate_house(state: DesignState, angle: float = 20.0) -> tuple[DesignState, str]:
    return replace(state, rotation=(state.rotation + angle) % 360), f"Rotated the house by {angle:g}°."


def increase_daylight(state: DesignState) -> tuple[DesignState, str]:
    target_rotation = 35.0 - (state.rotation % 90.0)
    footprint = scale_polygon(state.footprint_vertices, 1.05, 0.86)
    updated = replace(
        state,
        footprint_vertices=footprint,
        rotation=(state.rotation + target_rotation) % 360,
        courtyard_area=max(state.courtyard_area, state.footprint_area * 0.10),
        design_notes=state.design_notes + ["Shallower plate and improved solar orientation"],
    )
    return updated, "Made the plan shallower, rotated it toward 35°, and increased internal openness."


def adjust_to_coverage_limit(
    state: DesignState, coverage_limit: float
) -> tuple[DesignState, str]:
    target_area = polygon_area(state.site_polygon) * coverage_limit
    current_area = polygon_area(state.footprint_vertices)
    if current_area <= target_area:
        return (
            state,
            f"The current {current_area / max(polygon_area(state.site_polygon), 0.01):.0%} "
            f"coverage already complies with the {coverage_limit:.0%} maximum.",
        )
    factor = math.sqrt(target_area / max(current_area, 0.01))
    footprint = scale_polygon(state.footprint_vertices, factor)
    return (
        replace(state, footprint_vertices=footprint),
        f"Scaled the footprint to use {coverage_limit:.0%} site coverage.",
    )


def adjust_to_fsr_target(state: DesignState, target_fsr: float) -> tuple[DesignState, str]:
    target_gfa = polygon_area(state.site_polygon) * target_fsr
    target_footprint = target_gfa / max(state.floors, 1)
    current_area = polygon_area(state.footprint_vertices)
    factor = math.sqrt(target_footprint / max(current_area, 0.01))
    footprint = scale_polygon(state.footprint_vertices, factor)
    return (
        replace(state, footprint_vertices=footprint),
        f"Adjusted the footprint toward an FSR target of {target_fsr:.2f}.",
    )


def move_house(state: DesignState, distance: float, direction: str) -> tuple[DesignState, str]:
    vectors = {
        "left": (-1.0, 0.0), "west": (-1.0, 0.0),
        "right": (1.0, 0.0), "east": (1.0, 0.0),
        "north": (0.0, 1.0), "up": (0.0, 1.0),
        "south": (0.0, -1.0), "down": (0.0, -1.0),
    }
    dx, dy = vectors.get(direction, (1.0, 0.0))
    footprint = [(x + dx * distance, y + dy * distance) for x, y in state.footprint_vertices]
    return replace(state, footprint_vertices=footprint), f"Moved the house {distance:g} m {direction}."


def increase_roof_height(state: DesignState) -> tuple[DesignState, str]:
    return (
        replace(state, roof_height=state.roof_height + 1.2),
        "Raised the roof profile by 1.2 m while preserving the architectural style.",
    )


# =============================================================================
# Natural-language parsing and agent
# =============================================================================


NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "twelve": 12,
}


def parse_site_dimensions(text: str) -> tuple[float, float] | None:
    patterns = [
        r"(\d+(?:\.\d+)?)\s*m?\s*[x×]\s*(\d+(?:\.\d+)?)\s*m?",
        r"(\d+(?:\.\d+)?)\s*m?\s+by\s+(\d+(?:\.\d+)?)\s*m?",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return float(match.group(1)), float(match.group(2))
    return None


def parse_floors(text: str) -> int | None:
    match = re.search(r"(\d+)\s*[- ]?(?:storey|story|floors?)", text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    for word, value in NUMBER_WORDS.items():
        if re.search(rf"\b{word}\s*[- ]?(?:storey|story|floors?)", text, re.IGNORECASE):
            return value
    return None


def parse_style(text: str) -> tuple[str, str] | None:
    lower = text.lower()
    if "french" in lower:
        return "French", "House"
    if "modern" in lower:
        return "Modern", "House"
    if "courtyard house" in lower:
        return "Courtyard", "Courtyard house"
    if "tower" in lower:
        return "Contemporary", "Tower"
    if "bar building" in lower or "linear building" in lower:
        return "Contemporary", "Bar building"
    return None


def parse_coverage_limit(text: str) -> float | None:
    match = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:site\s*)?coverage", text, re.IGNORECASE)
    if not match:
        match = re.search(r"(?:coverage|use only)\D{0,12}(\d+(?:\.\d+)?)\s*%", text, re.IGNORECASE)
    return clamp(float(match.group(1)) / 100.0, 0.10, 0.85) if match else None


def parse_fsr_target(text: str) -> float | None:
    match = re.search(r"(?:fsr|floor\s*space\s*ratio)\D{0,12}(\d+(?:\.\d+)?)", text, re.IGNORECASE)
    return clamp(float(match.group(1)), 0.1, 6.0) if match else None


def parse_rotation(text: str) -> float | None:
    match = re.search(r"rotate\D{0,20}(-?\d+(?:\.\d+)?)\s*(?:degrees?|°)", text, re.IGNORECASE)
    if match:
        return float(match.group(1))
    if "rotate" in text.lower():
        return 20.0
    return None


def generate_from_brief(current: DesignState, prompt: str) -> tuple[DesignState, list[str]]:
    dimensions = parse_site_dimensions(prompt) or (current.site_width, current.site_depth)
    floors = parse_floors(prompt) or current.floors
    style = parse_style(prompt) or (current.building_style, current.building_type)
    width, depth = dimensions
    if re.search(r"\bl[- ]?shaped\s+(?:site|plot)", prompt, re.I):
        site_shape = "L-shaped"
    elif re.search(r"courtyard\s+(?:site|plot)", prompt, re.I):
        site_shape = "Courtyard plot"
    elif re.search(r"narrow\s+(?:site|plot)", prompt, re.I):
        site_shape = "Narrow rectangle"
    else:
        site_shape = "Rectangle"
    site = (
        create_l_shaped_site(width, depth)
        if site_shape == "L-shaped"
        else create_rectangular_site(width, depth)
    )
    state = replace(
        current,
        site_width=width,
        site_depth=depth,
        site_shape=site_shape,
        site_polygon=site,
        building_style=style[0],
        building_type=style[1],
        floors=floors,
        courtyard_area=0.0,
        rotation=0.0,
        iteration_number=current.iteration_number,
    )
    if style[0] == "French":
        state = generate_french_house_on_site(state)
    else:
        state = generate_basic_house_footprint(state)
        if style[1] == "Tower":
            state = replace(
                state,
                floors=max(floors, 8),
                roof_type="Flat",
                roof_height=0.8,
                footprint_vertices=rectangle_polygon(
                    min(width * 0.42, 14.0), min(depth * 0.42, 14.0)
                ),
            )
        elif style[1] == "Bar building":
            state = replace(
                state,
                roof_type="Flat",
                roof_height=0.8,
                footprint_vertices=rectangle_polygon(
                    min(width * 0.72, 28.0), min(depth * 0.30, 9.0)
                ),
            )
        elif style[1] == "Courtyard house":
            state, _ = add_courtyard(state)
    if site_shape == "Courtyard plot" and state.courtyard_area <= 0:
        state, _ = add_courtyard(state)
    if site_shape == "Narrow rectangle":
        target_width = min(width * 0.72, 24.0)
        target_depth = min(depth * 0.32, 8.0)
        if depth > width:
            target_width, target_depth = target_depth, target_width
        state = replace(state, footprint_vertices=rectangle_polygon(target_width, target_depth))
    state = calculate_metrics(state)
    notes = [
        f"Parsed a {width:g} m × {depth:g} m {site_shape.lower()} site.",
        f"Generated a {floors}-floor {style[0].lower()} {style[1].lower()}.",
    ]
    return state, notes


def is_generation_prompt(text: str) -> bool:
    lower = text.lower()
    return (
        any(word in lower for word in ("build", "create", "generate", "design", "propose"))
        and (
            parse_site_dimensions(text) is not None
            or parse_style(text) is not None
            or "site" in lower
        )
    )


def interpret_prompt(
    prompt: str, state: DesignState
) -> tuple[str, list[Action], list[str], list[str]]:
    lower = prompt.lower().strip()

    if is_generation_prompt(prompt):
        return (
            "Generate a design from the brief",
            [
                (
                    "Parse brief and generate massing",
                    lambda s: (
                        generate_from_brief(s, prompt)[0],
                        "Parsed site, style, floors, and building type before generating the mass.",
                    ),
                )
            ],
            ["The brief establishes a new design; future instructions will edit this state."],
            ["Change the site shape", "Increase daylight", "Set a coverage limit"],
        )

    if "l-shaped" in lower and any(word in lower for word in ("site", "plot")):
        return (
            "Change the remembered site to an L-shaped plot",
            [("Reshape site and refit house", change_site_to_l_shape)],
            ["The existing architectural style and floor count are retained while the site and footprint adapt."],
            ["Add a side wing", "Increase daylight", "Use only 50% site coverage"],
        )

    target_floors = parse_floors(prompt)
    if target_floors is not None:
        return (
            f"Change the building to {target_floors} floors",
            [
                (
                    f"Set {target_floors} floors",
                    lambda s, value=target_floors: increase_floors(s, value),
                )
            ],
            ["The footprint remains fixed while vertical capacity and GFA change."],
            ["Reduce the footprint but keep the same GFA", "Make the roof taller"],
        )

    if "reduce the footprint" in lower and ("same gfa" in lower or "keep" in lower):
        return (
            "Reduce footprint while retaining floor area",
            [("Trade footprint for floors", reduce_footprint_keep_gfa)],
            ["A smaller ground occupation is offset by additional levels."],
            ["Increase daylight", "Use only 40% site coverage"],
        )

    coverage = parse_coverage_limit(prompt)
    if coverage is not None:
        return (
            f"Limit site coverage to {coverage:.0%}",
            [
                (
                    f"Scale footprint to {coverage:.0%}",
                    lambda s, value=coverage: adjust_to_coverage_limit(s, value),
                )
            ],
            ["The footprint is uniformly scaled around its centre to meet the requested planning ratio."],
            ["Keep the same GFA", "Add a courtyard"],
        )

    fsr_target = parse_fsr_target(prompt)
    if fsr_target is not None:
        return (
            f"Adjust the proposal to FSR {fsr_target:.2f}",
            [
                (
                    f"Target FSR {fsr_target:.2f}",
                    lambda s, value=fsr_target: adjust_to_fsr_target(s, value),
                )
            ],
            ["The target GFA is converted into a footprint requirement using the current floor count."],
            ["Set a site coverage limit", "Reduce the footprint but keep the same GFA"],
        )

    if "courtyard" in lower and any(word in lower for word in ("add", "create", "introduce")):
        return (
            "Introduce a courtyard",
            [("Add courtyard", add_courtyard)],
            ["The courtyard creates protected open space and additional internal facade."],
            ["Make it less compact", "Increase daylight"],
        )

    if "side wing" in lower:
        return (
            "Add or extend a side wing",
            [("Stretch side wing", stretch_side_wing)],
            ["The plan gains a secondary wing without discarding the current design language."],
            ["Make the plan more L-shaped", "Add a courtyard"],
        )

    if "more l-shaped" in lower or "plan" in lower and "l-shaped" in lower:
        return (
            "Reshape the house into an L plan",
            [("Create L-shaped plan", make_plan_l_shaped)],
            ["Two connected wings create a sheltered external corner and a less compact plan."],
            ["Stretch the side wing", "Rotate toward the garden"],
        )

    if "daylight" in lower:
        return (
            "Increase daylight access",
            [("Reorient and shallow the plan", increase_daylight)],
            ["Orientation, floor-plate depth, and courtyard openness are adjusted together."],
            ["Add a courtyard", "Make the roof taller"],
        )

    if "less compact" in lower:
        return (
            "Reduce plan compactness",
            [
                ("Create L-shaped plan", make_plan_l_shaped),
                ("Stretch side wing", stretch_side_wing),
            ],
            ["A winged plan increases perimeter and facade exposure."],
            ["Increase daylight", "Add a courtyard"],
        )

    if "roof" in lower and "taller" in lower:
        return (
            "Increase the roof profile",
            [("Raise roof", increase_roof_height)],
            ["The building style remains unchanged while the roof becomes more prominent."],
            ["Make it 3 floors", "Reduce the footprint"],
        )

    rotation = parse_rotation(prompt)
    if rotation is not None or ("garden" in lower and "rotate" in lower):
        angle = rotation if rotation is not None else 20.0
        return (
            "Rotate the house toward the desired orientation",
            [(f"Rotate {angle:g}°", lambda s, value=angle: rotate_house(s, value))],
            ["The footprint geometry is preserved and its orientation changes relative to the site."],
            ["Increase daylight", "Add a side wing"],
        )

    move_match = re.search(
        r"(?:move|shift)(?:\s+the\s+house)?\s*(\d+(?:\.\d+)?)?\s*m?\s*"
        r"(left|right|north|south|east|west|up|down)",
        lower,
    )
    if move_match:
        distance = float(move_match.group(1) or 2.0)
        direction = move_match.group(2)
        return (
            f"Move the house {distance:g} m {direction}",
            [
                (
                    f"Translate {direction}",
                    lambda s, d=distance, way=direction: move_house(s, d, way),
                )
            ],
            ["The building footprint translates within the site without changing its area or form."],
            ["Rotate the house", "Increase daylight"],
        )

    if "increase gfa" in lower or "more floor area" in lower:
        return (
            "Increase gross floor area",
            [("Add one floor", increase_floors)],
            ["Adding a level increases GFA without consuming more open space."],
            ["Reduce the footprint but keep the same GFA", "Set a coverage limit"],
        )

    return (
        "Refine the current massing",
        [("Improve daylight", increase_daylight)],
        ["No exact rule matched, so the agent applies a conservative daylight-oriented refinement."],
        ["Make it 3 floors", "Add a courtyard", "Use only 50% site coverage"],
    )


def compose_response(result: AgentResult) -> str:
    state = result.after
    average_floor = state.gfa / max(state.floors, 1)
    return (
        f"Understood. {result.reasoning[-1]} The current proposal is a "
        f"{state.floors}-floor {state.building_style.lower()} {state.building_type.lower()} "
        f"on a {state.site_width:g} m × {state.site_depth:g} m {state.site_shape.lower()} site. "
        f"The site area is {state.site_area:.1f} sqm. The footprint is "
        f"{state.footprint_area:.1f} sqm, producing {state.gfa:.1f} sqm GFA "
        f"({average_floor:.1f} sqm per level) and an FSR of {state.fsr:.2f}. "
        f"Site coverage is {state.site_coverage:.0%}, leaving {state.open_space:.1f} sqm "
        f"of open space. Approximate total height is {state.height:.1f} m."
    )


def run_agent(current: DesignState, prompt: str) -> AgentResult:
    before = calculate_metrics(copy.deepcopy(current))
    intent, actions, reasoning, suggestions = interpret_prompt(prompt, before)
    working = copy.deepcopy(before)
    action_names: list[str] = []
    explanations = list(reasoning)
    for action_name, action in actions:
        working, explanation = action(working)
        action_names.append(action_name)
        explanations.append(explanation)
    working = fit_footprint_inside_site(working)
    after = calculate_metrics(
        replace(working, iteration_number=before.iteration_number + 1),
        previous=before,
        intent=intent,
    )
    draft = AgentResult(
        prompt=prompt,
        intent=intent,
        actions=action_names,
        reasoning=explanations,
        suggestions=suggestions,
        before=before,
        after=after,
        response="",
    )
    return replace(draft, response=compose_response(draft))


# =============================================================================
# Plotly geometry
# =============================================================================


def point_in_triangle(point: np.ndarray, a: np.ndarray, b: np.ndarray, c: np.ndarray) -> bool:
    def sign(p1: np.ndarray, p2: np.ndarray, p3: np.ndarray) -> float:
        return float((p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1]))

    d1, d2, d3 = sign(point, a, b), sign(point, b, c), sign(point, c, a)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


def triangulate_polygon(vertices: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    points = np.asarray(vertices, dtype=float)
    remaining = list(range(len(vertices)))
    if signed_polygon_area(vertices) < 0:
        remaining.reverse()
    triangles: list[tuple[int, int, int]] = []
    guard = 0
    while len(remaining) > 3 and guard < len(vertices) ** 2:
        found = False
        for position, current in enumerate(remaining):
            previous = remaining[position - 1]
            following = remaining[(position + 1) % len(remaining)]
            a, b, c = points[previous], points[current], points[following]
            if np.cross(b - a, c - b) <= 1e-8:
                continue
            if any(
                point_in_triangle(points[index], a, b, c)
                for index in remaining
                if index not in (previous, current, following)
            ):
                continue
            triangles.append((previous, current, following))
            remaining.pop(position)
            found = True
            break
        if not found:
            break
        guard += 1
    if len(remaining) == 3:
        triangles.append(tuple(remaining))
    return triangles


def transformed_footprint(state: DesignState) -> np.ndarray:
    points = np.asarray(state.footprint_vertices, dtype=float)
    centre = points.mean(axis=0)
    radians = math.radians(state.rotation)
    matrix = np.array(
        [[math.cos(radians), -math.sin(radians)], [math.sin(radians), math.cos(radians)]]
    )
    return (points - centre) @ matrix.T + centre


def prism_mesh(
    vertices: list[tuple[float, float]] | np.ndarray,
    height: float,
    base_z: float = 0.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[int], list[int], list[int]]:
    plan = np.asarray(vertices, dtype=float)
    count = len(plan)
    x = np.concatenate([plan[:, 0], plan[:, 0]])
    y = np.concatenate([plan[:, 1], plan[:, 1]])
    z = np.concatenate([np.full(count, base_z), np.full(count, base_z + height)])
    triangles = triangulate_polygon([tuple(point) for point in plan])
    faces: list[tuple[int, int, int]] = []
    for a, b, c in triangles:
        faces.extend([(a, c, b), (a + count, b + count, c + count)])
    for index in range(count):
        following = (index + 1) % count
        faces.extend(
            [
                (index, following, following + count),
                (index, following + count, index + count),
            ]
        )
    i, j, k = zip(*faces)
    return x, y, z, list(i), list(j), list(k)


def add_design_3d(fig: go.Figure, state: DesignState, row: int = 1, col: int = 1) -> None:
    site = np.asarray(state.site_polygon, dtype=float)
    closed_site = np.vstack([site, site[0]])
    fig.add_trace(
        go.Scatter3d(
            x=closed_site[:, 0],
            y=closed_site[:, 1],
            z=np.zeros(len(closed_site)),
            mode="lines",
            line=dict(color="#596579", width=7),
            surfaceaxis=2,
            surfacecolor="#DDE7D7",
            name="Site",
            hoverinfo="skip",
            showlegend=False,
        ),
        row=row,
        col=col,
    )
    footprint = transformed_footprint(state)
    wall_height = state.floors * state.floor_height
    x, y, z, i, j, k = prism_mesh(footprint, wall_height)
    fig.add_trace(
        go.Mesh3d(
            x=x,
            y=y,
            z=z,
            i=i,
            j=j,
            k=k,
            color="#E9D8C4" if state.building_style == "French" else "#E2E6EA",
            flatshading=True,
            opacity=0.96,
            lighting=dict(ambient=0.55, diffuse=0.7, specular=0.2, roughness=0.8),
            name="Building",
            hovertemplate=f"{state.building_style} {state.building_type}<br>GFA: {state.gfa:.1f} sqm<extra></extra>",
            showlegend=False,
        ),
        row=row,
        col=col,
    )

    roof = create_roof_geometry(state)
    min_x, max_x = float(footprint[:, 0].min()), float(footprint[:, 0].max())
    min_y, max_y = float(footprint[:, 1].min()), float(footprint[:, 1].max())
    roof_color = "#5E6B78" if state.building_style == "French" else "#778391"
    if roof["kind"] == "ridge":
        base_z, top_z = float(roof["base_z"]), float(roof["top_z"])
        if bool(roof["ridge_along_x"]):
            vertices = np.array(
                [
                    [min_x, min_y, base_z],
                    [max_x, min_y, base_z],
                    [max_x, max_y, base_z],
                    [min_x, max_y, base_z],
                    [min_x, (min_y + max_y) / 2, top_z],
                    [max_x, (min_y + max_y) / 2, top_z],
                ]
            )
            faces = [(0, 1, 5), (0, 5, 4), (3, 4, 5), (3, 5, 2), (0, 4, 3), (1, 2, 5)]
        else:
            vertices = np.array(
                [
                    [min_x, min_y, base_z],
                    [max_x, min_y, base_z],
                    [max_x, max_y, base_z],
                    [min_x, max_y, base_z],
                    [(min_x + max_x) / 2, min_y, top_z],
                    [(min_x + max_x) / 2, max_y, top_z],
                ]
            )
            faces = [(0, 4, 5), (0, 5, 3), (1, 2, 5), (1, 5, 4), (0, 1, 4), (3, 5, 2)]
        fi, fj, fk = zip(*faces)
        fig.add_trace(
            go.Mesh3d(
                x=vertices[:, 0],
                y=vertices[:, 1],
                z=vertices[:, 2],
                i=fi,
                j=fj,
                k=fk,
                color=roof_color,
                flatshading=True,
                opacity=0.98,
                hoverinfo="skip",
                showlegend=False,
            ),
            row=row,
            col=col,
        )
    else:
        x, y, z, i, j, k = prism_mesh(footprint, state.roof_height, wall_height)
        fig.add_trace(
            go.Mesh3d(
                x=x, y=y, z=z, i=i, j=j, k=k, color=roof_color, opacity=0.98,
                hoverinfo="skip", showlegend=False
            ),
            row=row,
            col=col,
        )


def plan_figure(state: DesignState) -> go.Figure:
    site = np.asarray(state.site_polygon, dtype=float)
    site_closed = np.vstack([site, site[0]])
    building = transformed_footprint(state)
    building_closed = np.vstack([building, building[0]])
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=site_closed[:, 0],
            y=site_closed[:, 1],
            fill="toself",
            fillcolor="rgba(139,166,126,0.24)",
            line=dict(color="#536572", width=3),
            name=f"Site · {state.site_area:.1f} sqm",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=building_closed[:, 0],
            y=building_closed[:, 1],
            fill="toself",
            fillcolor="rgba(235,121,76,0.54)",
            line=dict(color="#D95F32", width=3),
            name=f"Footprint · {state.footprint_area:.1f} sqm",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=building[:, 0],
            y=building[:, 1],
            mode="markers+text",
            marker=dict(size=7, color="#17202A"),
            text=[f"V{i + 1}" for i in range(len(building))],
            textposition="top center",
            showlegend=False,
        )
    )
    fig.update_layout(
        height=490,
        margin=dict(l=15, r=15, t=20, b=15),
        xaxis=dict(scaleanchor="y", scaleratio=1, title="metres", gridcolor="#E0E2E4"),
        yaxis=dict(title="metres", gridcolor="#E0E2E4"),
        legend=dict(orientation="h", y=1.03),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#F8F8F5",
    )
    return fig


def massing_figure(state: DesignState) -> go.Figure:
    fig = make_subplots(specs=[[{"type": "scene"}]])
    add_design_3d(fig, state)
    extent = max(state.site_width, state.site_depth) * 0.66
    fig.update_layout(
        height=490,
        margin=dict(l=0, r=0, t=15, b=0),
        scene=dict(
            xaxis=dict(range=[-extent, extent], title="X", backgroundcolor="#F8F8F5"),
            yaxis=dict(range=[-extent, extent], title="Y", backgroundcolor="#F8F8F5"),
            zaxis=dict(range=[0, max(state.height * 1.35, 8)], title="Height", backgroundcolor="#F8F8F5"),
            aspectmode="manual",
            aspectratio=dict(x=1, y=1, z=0.72),
            camera=dict(eye=dict(x=1.45, y=1.5, z=1.2)),
        ),
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def comparison_figure(before: DesignState, after: DesignState) -> go.Figure:
    fig = make_subplots(
        rows=1,
        cols=2,
        specs=[[{"type": "scene"}, {"type": "scene"}]],
        subplot_titles=("<b>BEFORE</b>", "<b>AFTER</b>"),
        horizontal_spacing=0.025,
    )
    add_design_3d(fig, before, 1, 1)
    add_design_3d(fig, after, 1, 2)
    extent = max(
        before.site_width, before.site_depth, after.site_width, after.site_depth
    ) * 0.68
    max_height = max(before.height, after.height, 8) * 1.35
    scene = dict(
        xaxis=dict(range=[-extent, extent], title="", backgroundcolor="#F8F8F5"),
        yaxis=dict(range=[-extent, extent], title="", backgroundcolor="#F8F8F5"),
        zaxis=dict(range=[0, max_height], title="Height", backgroundcolor="#F8F8F5"),
        aspectmode="manual",
        aspectratio=dict(x=1, y=1, z=0.72),
        camera=dict(eye=dict(x=1.45, y=1.5, z=1.2)),
    )
    fig.update_layout(
        scene=scene,
        scene2=scene,
        height=520,
        margin=dict(l=0, r=0, t=45, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


# =============================================================================
# Streamlit UI
# =============================================================================


st.set_page_config(
    page_title="TerraPilot Shape Agent MVP 2",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stApp { background:#F2F1ED; color:#16202A; }
    .block-container { max-width:1520px; padding-top:1.7rem; }
    h1 { letter-spacing:-.048em; margin-bottom:0; }
    h2, h3 { letter-spacing:-.025em; }
    .eyebrow { color:#D95F32; font-size:.72rem; font-weight:800;
        letter-spacing:.16em; text-transform:uppercase; }
    .subtitle { color:#68717D; font-size:1.05rem; margin-top:-.25rem; }
    .flow { color:#727985; font-size:.78rem; letter-spacing:.055em; margin-top:.5rem; }
    .agent-card { background:white; border:1px solid #E1DFD8; border-radius:14px;
        padding:1rem 1.1rem; min-height:118px; box-shadow:0 8px 28px rgba(20,30,40,.04); }
    .card-label { color:#737B85; font-size:.67rem; font-weight:800;
        letter-spacing:.13em; text-transform:uppercase; margin-bottom:.35rem; }
    .card-title { font-size:1.05rem; font-weight:750; line-height:1.35; }
    div[data-testid="stMetric"] { background:white; border:1px solid #E1DFD8;
        border-radius:12px; padding:.72rem .82rem; }
    div[data-testid="stButton"] button { border-radius:999px; }
    div[data-testid="stChatMessage"] { background:white; border:1px solid #E4E1DA;
        border-radius:14px; padding:.3rem .65rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def default_state() -> DesignState:
    state = DesignState()
    state = replace(state, site_polygon=create_rectangular_site(20, 24))
    state = generate_basic_house_footprint(state)
    return calculate_metrics(state)


def empty_result(state: DesignState) -> AgentResult:
    return AgentResult(
        prompt="",
        intent="Ready for a design brief",
        actions=[],
        reasoning=["Describe a site and building, then continue refining it through conversation."],
        suggestions=[
            "Build a 2-storey French house on a 10m by 10m site",
            "Create a modern house on a 12 x 20 site",
        ],
        before=state,
        after=state,
        response="I’m ready to generate a site-aware architectural massing proposal.",
    )


if "design_state_v2" not in st.session_state:
    st.session_state.design_state_v2 = default_state()
if "agent_result_v2" not in st.session_state:
    st.session_state.agent_result_v2 = empty_result(st.session_state.design_state_v2)
if "chat_history_v2" not in st.session_state:
    st.session_state.chat_history_v2 = []
if "prompt_v2" not in st.session_state:
    st.session_state.prompt_v2 = "Build a 2-storey French house on a 10m by 10m site."


def reset_design() -> None:
    state = default_state()
    st.session_state.design_state_v2 = state
    st.session_state.agent_result_v2 = empty_result(state)
    st.session_state.chat_history_v2 = []
    st.session_state.prompt_v2 = "Build a 2-storey French house on a 10m by 10m site."


def commit_result(result: AgentResult) -> None:
    st.session_state.design_state_v2 = result.after
    st.session_state.agent_result_v2 = result
    st.session_state.chat_history_v2.append(
        {
            "prompt": result.prompt,
            "response": result.response,
            "intent": result.intent,
            "actions": result.actions,
            "reasoning": result.reasoning,
            "suggestions": result.suggestions,
        }
    )


with st.sidebar:
    st.markdown('<div class="eyebrow">Design memory</div>', unsafe_allow_html=True)
    st.markdown("## Current proposal")
    state = st.session_state.design_state_v2
    st.caption(f"Iteration {state.iteration_number}")
    st.markdown(
        f"""
        **{state.building_style} {state.building_type}**

        - Site: {state.site_width:g} × {state.site_depth:g} m
        - Site form: {state.site_shape}
        - Floors: {state.floors}
        - Roof: {state.roof_type}
        - Rotation: {state.rotation:.1f}°
        """
    )
    st.metric("Feasibility score", f"{state.feasibility_score:.1f} / 100")
    st.progress(state.feasibility_score / 100)
    st.metric("Daylight score", f"{state.daylight_score:.1f} / 100")
    st.progress(state.daylight_score / 100)
    st.divider()
    export_data = json.dumps(asdict(state), indent=2)
    st.download_button(
        "Export current design JSON",
        data=export_data,
        file_name=f"terrapilot_design_iteration_{state.iteration_number}.json",
        mime="application/json",
        use_container_width=True,
    )
    st.button("↺ Reset design", on_click=reset_design, use_container_width=True)


header, iteration = st.columns([5, 1])
with header:
    st.markdown('<div class="eyebrow">Site-aware conversational massing</div>', unsafe_allow_html=True)
    st.title("TerraPilot Shape Agent MVP 2")
    st.markdown('<div class="subtitle">Chat-first architectural massing agent</div>', unsafe_allow_html=True)
with iteration:
    st.write("")
    st.metric("Iteration", st.session_state.design_state_v2.iteration_number)

st.markdown(
    '<div class="flow">DESIGN BRIEF → PARSE SITE + STYLE + CONSTRAINTS → GENERATE MASSING '
    '→ CALCULATE METRICS → CONTINUE REFINING</div>',
    unsafe_allow_html=True,
)

st.markdown("#### Prompt the architectural agent")
samples = [
    "Build a 2-storey French house on a 10m by 10m site.",
    "Change the 10x10 site into an L-shaped plot and see how we can build the French house.",
    "Make it 3 floors",
    "Reduce the footprint but keep the same GFA",
    "Add a courtyard",
    "Make it less compact",
    "Rotate the house toward the garden",
    "Increase daylight",
    "Keep the French style but make the roof taller",
    "Add a side wing",
    "Make the plan more L-shaped",
    "Use only 50% site coverage",
]
sample_rows = [st.columns(4), st.columns(4), st.columns(4)]
for index, sample in enumerate(samples):
    if sample_rows[index // 4][index % 4].button(
        sample, key=f"v2_sample_{index}", use_container_width=True
    ):
        st.session_state.prompt_v2 = sample

prompt_col, run_col = st.columns([6, 1])
with prompt_col:
    prompt = st.text_input(
        "Design prompt",
        key="prompt_v2",
        label_visibility="collapsed",
        placeholder="Describe a site and building, or refine the current proposal…",
    )
with run_col:
    run_clicked = st.button("Run Agent →", type="primary", use_container_width=True)

if run_clicked:
    if prompt.strip():
        commit_result(run_agent(st.session_state.design_state_v2, prompt))
    else:
        st.warning("Enter a design brief or follow-up instruction.")

result: AgentResult = st.session_state.agent_result_v2
state = st.session_state.design_state_v2

st.divider()
intent_col, action_col, reason_col = st.columns([1.2, 1.45, 2.35])
with intent_col:
    st.markdown(
        f'<div class="agent-card"><div class="card-label">Understood intent</div>'
        f'<div class="card-title">{result.intent}</div></div>',
        unsafe_allow_html=True,
    )
with action_col:
    actions_html = "<br>".join(f"→ {action}" for action in result.actions) or "Awaiting brief"
    st.markdown(
        f'<div class="agent-card"><div class="card-label">Design action</div>'
        f'<div class="card-title">{actions_html}</div></div>',
        unsafe_allow_html=True,
    )
with reason_col:
    st.markdown(
        f'<div class="agent-card"><div class="card-label">Architectural reasoning</div>'
        f'<div>{" ".join(result.reasoning)}</div></div>',
        unsafe_allow_html=True,
    )

st.markdown("### Design metrics")
metric_specs = [
    ("Site area", "site_area", " sqm"),
    ("Footprint", "footprint_area", " sqm"),
    ("GFA", "gfa", " sqm"),
    ("FSR", "fsr", ""),
    ("Site coverage", "site_coverage", ""),
    ("Open space", "open_space", " sqm"),
    ("Avg. floor area", None, " sqm"),
    ("Height", "height", " m"),
]
metric_cols = st.columns(8)
for column, (label, attribute, suffix) in zip(metric_cols, metric_specs):
    if attribute is None:
        before_value = result.before.gfa / max(result.before.floors, 1)
        after_value = result.after.gfa / max(result.after.floors, 1)
    else:
        before_value = getattr(result.before, attribute)
        after_value = getattr(result.after, attribute)
    if attribute == "site_coverage":
        display = f"{after_value:.0%}"
        delta = f"{after_value - before_value:+.0%}"
    elif attribute == "fsr":
        display = f"{after_value:.2f}"
        delta = f"{after_value - before_value:+.2f}"
    else:
        display = f"{after_value:.1f}{suffix}"
        delta = f"{after_value - before_value:+.1f}"
    column.metric(label, display, delta=delta)

plan_tab, massing_tab, compare_tab = st.tabs(
    ["2D site plan", "3D massing", "Before / after"]
)
with plan_tab:
    st.plotly_chart(
        plan_figure(state),
        use_container_width=True,
        config={"displaylogo": False, "scrollZoom": True},
    )
with massing_tab:
    st.plotly_chart(
        massing_figure(state),
        use_container_width=True,
        config={"displaylogo": False, "scrollZoom": True},
    )
with compare_tab:
    st.plotly_chart(
        comparison_figure(result.before, result.after),
        use_container_width=True,
        config={"displaylogo": False, "scrollZoom": True},
    )

response_col, score_col = st.columns([2.2, 1])
with response_col:
    st.markdown("### Agent response")
    st.success(result.response, icon="✅")
    st.markdown("**Next suggested options**")
    st.write(" · ".join(result.suggestions))
with score_col:
    st.markdown("### Design evaluation")
    score_a, score_b, score_c = st.columns(3)
    score_a.metric("Daylight", f"{state.daylight_score:.1f}")
    score_b.metric("Compactness", f"{state.compactness_score:.1f}")
    score_c.metric("Feasibility", f"{state.feasibility_score:.1f}")
    if state.design_notes:
        with st.expander("Design notes", expanded=True):
            for note in state.design_notes:
                st.markdown(f"- {note}")

st.markdown("### Conversation history")
if not st.session_state.chat_history_v2:
    st.caption("The agent’s design memory will appear here after the first prompt.")
for step, message in reversed(
    list(enumerate(st.session_state.chat_history_v2, start=1))
):
    with st.chat_message("user"):
        st.markdown(message["prompt"])
    with st.chat_message("assistant"):
        st.markdown(f"**Iteration {step} · {message['intent']}**")
        st.write(message["response"])
        st.caption("Strategy: " + " → ".join(message["actions"]))

st.info(
    "The prototype treats the conversation as a continuous design process. A brief "
    "creates the site and building; every later instruction edits that remembered "
    "state, refits the massing, and recalculates planning and architectural metrics.",
    icon="💡",
)
