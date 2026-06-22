from __future__ import annotations

import math

import numpy as np

from .state import Point


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def polygon_area(vertices: list[Point]) -> float:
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


def signed_polygon_area(vertices: list[Point]) -> float:
    if len(vertices) < 3:
        return 0.0
    points = np.asarray(vertices, dtype=float)
    return float(
        np.dot(points[:, 0], np.roll(points[:, 1], -1))
        - np.dot(points[:, 1], np.roll(points[:, 0], -1))
    ) / 2.0


def polygon_perimeter(vertices: list[Point]) -> float:
    if len(vertices) < 2:
        return 0.0
    points = np.asarray(vertices, dtype=float)
    return float(np.linalg.norm(points - np.roll(points, 1, axis=0), axis=1).sum())


def polygon_centroid(vertices: list[Point]) -> Point:
    if not vertices:
        return 0.0, 0.0
    points = np.asarray(vertices, dtype=float)
    return float(points[:, 0].mean()), float(points[:, 1].mean())


def bounds(vertices: list[Point]) -> tuple[float, float, float, float]:
    if not vertices:
        return 0.0, 0.0, 0.0, 0.0
    xs, ys = zip(*vertices)
    return min(xs), max(xs), min(ys), max(ys)


def scale_polygon(vertices: list[Point], factor_x: float, factor_y: float | None = None) -> list[Point]:
    if not vertices:
        return []
    factor_y = factor_x if factor_y is None else factor_y
    cx, cy = polygon_centroid(vertices)
    return [((x - cx) * factor_x + cx, (y - cy) * factor_y + cy) for x, y in vertices]


def rotate_polygon(vertices: list[Point], angle_degrees: float) -> list[Point]:
    if not vertices:
        return []
    cx, cy = polygon_centroid(vertices)
    angle = math.radians(angle_degrees)
    cosine, sine = math.cos(angle), math.sin(angle)
    return [
        (
            (x - cx) * cosine - (y - cy) * sine + cx,
            (x - cx) * sine + (y - cy) * cosine + cy,
        )
        for x, y in vertices
    ]
