from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

Point = tuple[float, float]


def check_site_fit(
    footprint: Sequence[Any],
    site_boundary: Sequence[Any],
    *,
    tolerance_m: float = 0.01,
) -> dict[str, Any]:
    """Check whether a 2D footprint stays inside a 2D site polygon."""
    footprint_points = _open_ring(_points(footprint))
    site_points = _open_ring(_points(site_boundary))
    if len(footprint_points) < 3 or len(site_points) < 3:
        return {
            "fits_inside_site": False,
            "outside_vertex_count": len(footprint_points),
            "outside_vertices": list(range(len(footprint_points))),
            "edge_crossing_count": 0,
            "edge_crossings": [],
            "tolerance_m": tolerance_m,
            "message": "Footprint and site boundary must both contain at least three points.",
        }

    outside_vertices = [
        index
        for index, point in enumerate(footprint_points)
        if not _point_in_polygon_or_on_boundary(point, site_points, tolerance_m)
    ]
    edge_crossings = _site_edge_crossings(footprint_points, site_points, tolerance_m)
    edge_crossings.extend(_self_crossings(footprint_points, tolerance_m))
    fits = not outside_vertices and not edge_crossings
    if fits:
        message = "Footprint fits inside the site boundary."
    else:
        parts = []
        if outside_vertices:
            parts.append(f"{len(outside_vertices)} footprint vertices leave the site boundary")
        if edge_crossings:
            parts.append(f"{len(edge_crossings)} footprint edges cross a boundary or another footprint edge")
        message = "; ".join(parts) + "."

    return {
        "fits_inside_site": fits,
        "outside_vertex_count": len(outside_vertices),
        "outside_vertices": outside_vertices,
        "edge_crossing_count": len(edge_crossings),
        "edge_crossings": edge_crossings,
        "tolerance_m": tolerance_m,
        "message": message,
    }


def _points(raw_points: Sequence[Any]) -> list[Point]:
    return [_point(point) for point in raw_points]


def _point(raw: Any) -> Point:
    if isinstance(raw, dict):
        return float(raw["x"]), float(raw["y"])
    if hasattr(raw, "x") and hasattr(raw, "y"):
        return float(raw.x), float(raw.y)
    return float(raw[0]), float(raw[1])


def _open_ring(points: list[Point]) -> list[Point]:
    if len(points) > 1 and _points_close(points[0], points[-1], 1e-9):
        return points[:-1]
    return points


def _point_in_polygon_or_on_boundary(point: Point, polygon: list[Point], tolerance: float) -> bool:
    if any(_point_segment_distance(point, start, end) <= tolerance for start, end in _edges(polygon)):
        return True

    x, y = point
    inside = False
    for start, end in _edges(polygon):
        x1, y1 = start
        x2, y2 = end
        if (y1 > y) == (y2 > y):
            continue
        intersection_x = (x2 - x1) * (y - y1) / (y2 - y1) + x1
        if x < intersection_x:
            inside = not inside
    return inside


def _site_edge_crossings(
    footprint: list[Point],
    site: list[Point],
    tolerance: float,
) -> list[dict[str, int | str]]:
    crossings: list[dict[str, int | str]] = []
    for footprint_index, footprint_edge in enumerate(_edges(footprint)):
        for site_index, site_edge in enumerate(_edges(site)):
            if (
                _point_segment_distance(footprint_edge[0], site_edge[0], site_edge[1]) <= tolerance
                or _point_segment_distance(footprint_edge[1], site_edge[0], site_edge[1]) <= tolerance
            ):
                continue
            if _segments_properly_intersect(
                footprint_edge[0],
                footprint_edge[1],
                site_edge[0],
                site_edge[1],
                tolerance,
            ):
                crossings.append({
                    "type": "site_boundary_crossing",
                    "footprint_edge": footprint_index,
                    "site_edge": site_index,
                })
    return crossings


def _self_crossings(polygon: list[Point], tolerance: float) -> list[dict[str, int | str]]:
    crossings: list[dict[str, int | str]] = []
    edges = _edges(polygon)
    for first_index, first_edge in enumerate(edges):
        for second_index, second_edge in enumerate(edges):
            if second_index <= first_index:
                continue
            if abs(first_index - second_index) <= 1:
                continue
            if first_index == 0 and second_index == len(edges) - 1:
                continue
            if _segments_properly_intersect(
                first_edge[0],
                first_edge[1],
                second_edge[0],
                second_edge[1],
                tolerance,
            ):
                crossings.append({
                    "type": "footprint_self_crossing",
                    "footprint_edge": first_index,
                    "other_footprint_edge": second_index,
                })
    return crossings


def _edges(points: list[Point]) -> list[tuple[Point, Point]]:
    return [
        (point, points[(index + 1) % len(points)])
        for index, point in enumerate(points)
    ]


def _segments_properly_intersect(
    a: Point,
    b: Point,
    c: Point,
    d: Point,
    tolerance: float,
) -> bool:
    if (
        _points_close(a, c, tolerance)
        or _points_close(a, d, tolerance)
        or _points_close(b, c, tolerance)
        or _points_close(b, d, tolerance)
    ):
        return False

    o1 = _orientation(a, b, c)
    o2 = _orientation(a, b, d)
    o3 = _orientation(c, d, a)
    o4 = _orientation(c, d, b)
    return (o1 * o2 < -(tolerance ** 2)) and (o3 * o4 < -(tolerance ** 2))


def _orientation(a: Point, b: Point, c: Point) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _point_segment_distance(point: Point, start: Point, end: Point) -> float:
    px, py = point
    x1, y1 = start
    x2, y2 = end
    dx = x2 - x1
    dy = y2 - y1
    length_sq = dx * dx + dy * dy
    if length_sq <= 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length_sq))
    projection = (x1 + t * dx, y1 + t * dy)
    return math.hypot(px - projection[0], py - projection[1])


def _points_close(first: Point, second: Point, tolerance: float) -> bool:
    return math.hypot(first[0] - second[0], first[1] - second[1]) <= tolerance
