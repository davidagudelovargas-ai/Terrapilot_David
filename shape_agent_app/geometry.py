from __future__ import annotations

import math
from dataclasses import replace

from .state import DesignState, Point
from .utils import bounds, polygon_area, scale_polygon


def create_rectangular_site(width: float, depth: float) -> list[Point]:
    return [
        (-width / 2, -depth / 2),
        (width / 2, -depth / 2),
        (width / 2, depth / 2),
        (-width / 2, depth / 2),
    ]


def create_l_shaped_site(width: float, depth: float, notch_ratio: float = 0.42) -> list[Point]:
    x0, x1 = -width / 2, width / 2
    y0, y1 = -depth / 2, depth / 2
    notch_x = x0 + width * (1.0 - notch_ratio)
    notch_y = y0 + depth * (1.0 - notch_ratio)
    return [(x0, y0), (x1, y0), (x1, notch_y), (notch_x, notch_y), (notch_x, y1), (x0, y1)]


def _fit_footprint(state: DesignState) -> DesignState:
    if not state.site_polygon or not state.footprint_vertices:
        return state
    sx0, sx1, sy0, sy1 = bounds(state.site_polygon)
    fx0, fx1, fy0, fy1 = bounds(state.footprint_vertices)
    available_width = max(1.0, sx1 - sx0 - min(2.4, state.site_width * 0.2))
    available_depth = max(1.0, sy1 - sy0 - min(2.4, state.site_depth * 0.2))
    factor = min(
        1.0,
        available_width / max(fx1 - fx0, 0.01),
        available_depth / max(fy1 - fy0, 0.01),
    )
    return replace(state, footprint_vertices=scale_polygon(state.footprint_vertices, factor))


def _rectangular_footprint(area: float, aspect: float = 1.35) -> list[Point]:
    depth = math.sqrt(max(area, 1.0) / aspect)
    width = area / depth
    return create_rectangular_site(width, depth)


def generate_french_house(
    state: DesignState,
    width: float,
    depth: float,
    floors: int = 2,
    style: str = "French house",
    site_shape: str = "Rectangle",
) -> DesignState:
    site = (
        create_l_shaped_site(width, depth)
        if site_shape.lower().startswith("l")
        else create_rectangular_site(width, depth)
    )
    site_area = polygon_area(site)
    footprint = _rectangular_footprint(site_area * (0.34 if len(site) == 6 else 0.42))
    updated = replace(
        state,
        site_width=width,
        site_depth=depth,
        site_shape="L-shaped" if len(site) == 6 else "Rectangle",
        site_polygon=site,
        building_style=style.removesuffix(" house").title(),
        building_type="House",
        floors=max(1, floors),
        floor_height=3.3,
        roof_height=2.6,
        roof_type="Mansard-inspired",
        footprint_vertices=footprint,
        courtyard_area=0.0,
        rotation=0.0,
        design_notes=["Symmetrical house massing", "Mansard-inspired roof profile"],
    )
    return _fit_footprint(updated)


def generate_basic_house(
    state: DesignState,
    width: float,
    depth: float,
    floors: int = 2,
    style: str = "Modern house",
    site_shape: str = "Rectangle",
) -> DesignState:
    site = (
        create_l_shaped_site(width, depth)
        if site_shape.lower().startswith("l")
        else create_rectangular_site(width, depth)
    )
    footprint = _rectangular_footprint(polygon_area(site) * (0.34 if len(site) == 6 else 0.40), 1.28)
    return _fit_footprint(
        replace(
            state,
            site_width=width,
            site_depth=depth,
            site_shape="L-shaped" if len(site) == 6 else "Rectangle",
            site_polygon=site,
            building_style=style.removesuffix(" house").title(),
            building_type="House",
            floors=max(1, floors),
            floor_height=3.2,
            roof_height=1.2,
            roof_type="Low pitch",
            footprint_vertices=footprint,
            courtyard_area=0.0,
            rotation=0.0,
            design_notes=["Site-aware house massing generated"],
        )
    )


def move_vertex(state: DesignState, vertex_index: int, dx: float, dy: float) -> DesignState:
    if not 0 <= vertex_index < len(state.footprint_vertices):
        raise ValueError(f"Vertex {vertex_index + 1} does not exist.")
    vertices = list(state.footprint_vertices)
    x, y = vertices[vertex_index]
    vertices[vertex_index] = (x + dx, y + dy)
    return _fit_footprint(replace(state, footprint_vertices=vertices))


def rotate_house(state: DesignState, angle: float = 20.0) -> DesignState:
    return replace(state, rotation=(state.rotation + angle) % 360)


def stretch_wing(state: DesignState, amount: float = 2.0) -> DesignState:
    if len(state.footprint_vertices) != 6:
        x0, x1, y0, y1 = bounds(state.footprint_vertices)
        footprint = create_l_shaped_site(x1 - x0, y1 - y0, 0.38)
    else:
        x0, x1, _, _ = bounds(state.footprint_vertices)
        threshold = x0 + (x1 - x0) * 0.35
        footprint = [(x - amount if x <= threshold else x, y) for x, y in state.footprint_vertices]
    return _fit_footprint(replace(state, footprint_vertices=footprint))


def add_courtyard(state: DesignState) -> DesignState:
    courtyard = max(4.0, polygon_area(state.footprint_vertices) * 0.16)
    return replace(
        state,
        courtyard_area=courtyard,
        building_type="Courtyard house",
        design_notes=state.design_notes + ["Central courtyard introduced"],
    )


def change_site_to_l_shape(state: DesignState) -> DesignState:
    site = create_l_shaped_site(state.site_width, state.site_depth)
    updated = replace(
        state,
        site_shape="L-shaped",
        site_polygon=site,
        design_notes=state.design_notes + ["Site changed to an L-shaped plot"],
    )
    if len(updated.footprint_vertices) != 6:
        area = polygon_area(site) * 0.34
        depth = math.sqrt(area / 1.25)
        updated = replace(updated, footprint_vertices=create_l_shaped_site(area / depth, depth, 0.38))
    return _fit_footprint(updated)
