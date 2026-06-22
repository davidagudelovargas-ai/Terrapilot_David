"""Interface adapter for the standalone architectural shape library.

Keep this file next to ``architectural_shape_library.py``. The library owns
the geometric rules; this adapter owns the Team 04 tool and JSON contract.
"""

from __future__ import annotations

import math
import uuid
from typing import Any

from .architectural_shape_library import (
    DEFAULT_HEIGHT_M,
    SUPPORTED_BUILDING_TYPES,
    WING_ALIASES,
    generate_architectural_shape,
    polygon_metrics,
)


TOOL_DEFINITION: dict[str, Any] = {
    "name": "shape_library_loader",
    "description": "Generate a letter-shaped architectural footprint with independent wing dimensions and heights.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "area": {"type": "number", "exclusiveMinimum": 0, "description": "Footprint area in square metres."},
            "building_type": {
                "type": "string",
                "enum": list(SUPPORTED_BUILDING_TYPES),
                "default": "I",
            },
            "building_depth": {"type": "number", "exclusiveMinimum": 0, "default": 15.0},
            "shape_ratio": {"type": "number", "exclusiveMinimum": 0, "exclusiveMaximum": 1, "default": 0.66},
            "height_m": {
                "type": "number",
                "exclusiveMinimum": 0,
                "default": DEFAULT_HEIGHT_M,
                "description": "Default height in metres for all wing zones unless a wing overrides height_m.",
            },
            "wing_parameters": {
                "type": "object",
                "description": (
                    "Overrides keyed by wing_id or common aliases such as left/right, "
                    "izquierda/derecha, north/south, or norte/sur. Supported values: "
                    "height_m, length_factor, and width_factor."
                ),
                "additionalProperties": {
                    "type": "object",
                    "properties": {
                        "height_m": {"type": "number", "exclusiveMinimum": 0},
                        "length_factor": {"type": "number", "exclusiveMinimum": 0},
                        "width_factor": {"type": "number", "exclusiveMinimum": 0},
                    },
                    "additionalProperties": False,
                },
                "default": {},
            },
            "location_xy": {
                "type": "array",
                "items": {"type": "number"},
                "minItems": 2,
                "maxItems": 2,
                "default": [0.0, 0.0],
            },
            "rotation_degrees": {"type": "number", "default": 0.0},
            "is_mirrored": {"type": "boolean", "default": False},
            "mirror_axis": {"type": "string", "enum": ["x", "y"], "default": "y"},
            "control_point_edits": {
                "type": "array",
                "description": (
                    "Optional point-level edits applied after location, rotation, and mirror. "
                    "Each edit targets a control point id or alias and uses move_by_xy or move_to_xy in site metres."
                ),
                "items": {
                    "type": "object",
                    "properties": {
                        "target": {"type": "string"},
                        "id": {"type": "string"},
                        "handle_id": {"type": "string"},
                        "control_point_id": {"type": "string"},
                        "point_id": {"type": "string"},
                        "selector": {"type": "string"},
                        "direction": {"type": "string"},
                        "corner": {"type": "string"},
                        "label": {"type": "string"},
                        "description": {"type": "string"},
                        "related_wing": {"type": "string"},
                        "ring_kind": {"type": "string", "enum": ["outer", "void"]},
                        "move_by_xy": {
                            "type": "array",
                            "items": {"type": "number"},
                            "minItems": 2,
                            "maxItems": 2,
                        },
                        "move_to_xy": {
                            "type": "array",
                            "items": {"type": "number"},
                            "minItems": 2,
                            "maxItems": 2,
                        },
                    },
                    "additionalProperties": False,
                },
                "default": [],
            },
        },
        "required": ["area"],
    },
}


def shape_library_loader(
    area: float,
    building_type: str = "I",
    building_depth: float = 15.0,
    shape_ratio: float = 0.66,
    wing_parameters: dict[str, dict[str, float]] | None = None,
    location_xy: tuple[float, float] | list[float] = (0.0, 0.0),
    rotation_degrees: float = 0.0,
    is_mirrored: bool = False,
    mirror_axis: str = "y",
    height_m: float = DEFAULT_HEIGHT_M,
    control_point_edits: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Convert library geometry into the Team 04 interface response contract."""
    if len(location_xy) != 2:
        raise ValueError("location_xy must contain exactly two numbers")
    if mirror_axis not in {"x", "y"}:
        raise ValueError("mirror_axis must be either 'x' or 'y'")

    layout = generate_architectural_shape(
        area=area,
        building_type=building_type,
        building_depth=building_depth,
        shape_ratio=shape_ratio,
        wing_parameters=wing_parameters,
        height_m=height_m,
    )
    transform = lambda polygon: _transform_polygon(
        polygon,
        location_xy=location_xy,
        rotation_degrees=rotation_degrees,
        is_mirrored=is_mirrored,
        mirror_axis=mirror_axis,
    )
    boundary_xy = transform(layout["boundary"])
    voids_xy = [transform(polygon) for polygon in layout["voids"]]
    geometry_id = f"shape_library_loader_{uuid.uuid4().hex[:12]}"

    wing_zone_polygons = []
    for zone in layout["wing_zones"]:
        wing_zone_polygons.append({
            "wing_id": zone["wing_id"],
            "height_m": zone["height_m"],
            "polygons_xy": [transform(polygon) for polygon in zone["polygons"]],
        })

    control_points = _transform_control_points(layout.get("control_points", []), transform)
    editable_edges = _transform_editable_edges(layout.get("editable_edges", []), control_points)
    edit_summary = None
    if control_point_edits:
        edit_summary = _apply_control_point_edits(
            boundary_xy=boundary_xy,
            voids_xy=voids_xy,
            wing_zone_polygons=wing_zone_polygons,
            control_points=control_points,
            edits=control_point_edits,
        )
        editable_edges = _transform_editable_edges(editable_edges, control_points)

    boundary_metrics = polygon_metrics(boundary_xy)
    wing_zones = _build_wing_zones(wing_zone_polygons)
    net_area = sum(zone["area_sqm"] for zone in wing_zones)
    centroid = (
        sum(zone["centroid"][0] * zone["area_sqm"] for zone in wing_zones) / net_area,
        sum(zone["centroid"][1] * zone["area_sqm"] for zone in wing_zones) / net_area,
    )
    boundary = _polygon3d(boundary_xy)
    semantic_profile = layout["semantic_profile"]
    shape_graph = _shape_graph(
        geometry_id=geometry_id,
        shape_type=layout["shape_type"],
        wing_zones=wing_zones,
        voids=voids_xy,
        semantic_profile=semantic_profile,
        control_points=control_points,
        editable_edges=editable_edges,
    )
    catalog_semantic_profile = _semantic_summary(semantic_profile)
    catalog_shape_graph = _shape_graph_summary(shape_graph)
    option_catalog = {
        "geometry_id": geometry_id,
        "shape_type": layout["shape_type"],
            "semantic_profile": catalog_semantic_profile,
            "shape_graph": catalog_shape_graph,
            "control_points": _control_point_summary(control_points),
            "editable_edges": _editable_edge_summary(editable_edges),
            "selected_option_id": "library_option_01",
            "options": [{
                "option_id": "library_option_01",
                "label": f"{layout['shape_type']} shape",
                "status": "selected",
                "boundary_ref": "data.boundary",
                "semantic_profile": catalog_semantic_profile,
                "shape_graph_ref": "data.shape_graph",
                "control_points_ref": "data.control_points",
                "editable_edges_ref": "data.editable_edges",
                "is_selected": True,
            }],
        }
    object_hierarchy = {
        "node_id": geometry_id,
        "node_type": "building",
        "label": f"{layout['shape_type']} building",
        "children": [{
            "node_id": f"{geometry_id}:wings",
            "node_type": "wing_collection",
            "label": "Wings",
            "children": [{
                "node_id": f"{geometry_id}:wing:{zone['wing_id']}",
                "node_type": "wing",
                "label": zone["wing_id"],
                "height_m": zone["height_m"],
                "ref": {"kind": "wing_zone", "wing_id": zone["wing_id"]},
            } for zone in wing_zones],
        }],
    }

    data = {
        "geometry_id": geometry_id,
        "shape_type": layout["shape_type"],
        "boundary": boundary,
        "boundary_area_sqm": round(net_area, 6),
        "perimeter_m": round(boundary_metrics["perimeter"], 6),
        "centroid": _point3d(centroid),
        "bounding_box": {
            "min": _point3d(boundary_metrics["bbox_min"]),
            "max": _point3d(boundary_metrics["bbox_max"]),
        },
        "voids": [_polygon3d(polygon) for polygon in voids_xy],
        "wing_zones": wing_zones,
        "height_summary": {key: round(value, 6) for key, value in layout["height_summary"].items()},
        "available_wings": layout["available_wings"],
        "wing_aliases": layout["wing_aliases"],
        "control_points": control_points,
        "editable_edges": editable_edges,
        "semantic_profile": semantic_profile,
        "shape_graph": shape_graph,
        "option_catalog": option_catalog,
        "object_hierarchy": object_hierarchy,
        "parameters": {
            "area": area,
            "building_type": layout["shape_type"],
            "building_depth": building_depth,
            "shape_ratio": shape_ratio,
            "height_m": height_m,
            "wing_parameters": layout["parameters"]["wing_parameters"],
            "location_xy": [float(location_xy[0]), float(location_xy[1])],
            "rotation_degrees": rotation_degrees,
            "is_mirrored": is_mirrored,
            "mirror_axis": mirror_axis,
            "control_point_edits": control_point_edits or [],
        },
    }
    if edit_summary is not None:
        data["edit_summary"] = edit_summary

    return {
        "success": True,
        "data": data,
        "metadata": {
            "tool_name": TOOL_DEFINITION["name"],
            "source": "python",
            "supported_building_types": list(SUPPORTED_BUILDING_TYPES),
            "supported_wing_aliases": WING_ALIASES,
        },
    }


def _build_wing_zones(wing_zone_polygons: list[dict[str, Any]]) -> list[dict[str, Any]]:
    wing_zones = []
    for zone in wing_zone_polygons:
        polygons_xy = zone["polygons_xy"]
        metrics = [polygon_metrics(polygon) for polygon in polygons_xy]
        zone_area = sum(item["area"] for item in metrics)
        centroid = (
            sum(item["centroid"][0] * item["area"] for item in metrics) / zone_area,
            sum(item["centroid"][1] * item["area"] for item in metrics) / zone_area,
        )
        wing_zones.append({
            "wing_id": zone["wing_id"],
            "height_m": zone["height_m"],
            "area_sqm": round(zone_area, 6),
            "centroid": _point3d(centroid),
            "polygons": [_polygon3d(polygon) for polygon in polygons_xy],
        })
    return wing_zones


def _transform_control_points(
    control_points: list[dict[str, Any]],
    transform,
) -> list[dict[str, Any]]:
    transformed = []
    for point in control_points:
        copy = dict(point)
        x, y = point["coordinate"][0], point["coordinate"][1]
        copy["coordinate"] = _point3d(transform([(float(x), float(y))])[0])
        transformed.append(copy)
    return transformed


def _transform_editable_edges(
    editable_edges: list[dict[str, Any]],
    control_points: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    control_lookup = {point["id"]: point["coordinate"] for point in control_points}
    transformed = []
    for edge in editable_edges:
        copy = dict(edge)
        start_id = copy.get("start_control_point_id")
        end_id = copy.get("end_control_point_id")
        if start_id in control_lookup:
            copy["start_coordinate"] = control_lookup[start_id]
        if end_id in control_lookup:
            copy["end_coordinate"] = control_lookup[end_id]
        transformed.append(copy)
    return transformed


def _apply_control_point_edits(
    *,
    boundary_xy: list[tuple[float, float]],
    voids_xy: list[list[tuple[float, float]]],
    wing_zone_polygons: list[dict[str, Any]],
    control_points: list[dict[str, Any]],
    edits: list[dict[str, Any]],
) -> dict[str, Any]:
    if not isinstance(edits, list):
        raise ValueError("control_point_edits must be a list")

    original_area = _net_area_from_zone_polygons(wing_zone_polygons)
    original_boundary_metrics = polygon_metrics(boundary_xy)
    bbox_min = original_boundary_metrics["bbox_min"]
    bbox_max = original_boundary_metrics["bbox_max"]
    large_move_threshold = max(math.dist(bbox_min, bbox_max) * 0.25, 1.0)
    applied = []
    warnings = []

    for raw_edit in edits:
        if not isinstance(raw_edit, dict):
            raise ValueError("each control point edit must be an object")
        target, inferred_warning = _target_from_edit(raw_edit)
        if inferred_warning:
            warnings.append(inferred_warning)
        point = _resolve_control_point(target, control_points)
        old_xy = _control_point_xy(point)
        new_xy = _edited_point_xy(raw_edit, old_xy)
        move_distance = math.dist(old_xy, new_xy)

        replacements = _replace_matching_point(boundary_xy, old_xy, new_xy)
        for void in voids_xy:
            replacements += _replace_matching_point(void, old_xy, new_xy)
        for zone in wing_zone_polygons:
            for polygon in zone["polygons_xy"]:
                replacements += _replace_matching_point(polygon, old_xy, new_xy)

        if replacements == 0:
            raise ValueError(f"control point '{target}' was resolved but did not match any geometry vertex")

        point["coordinate"] = _point3d(new_xy)
        applied.append({
            "target": target,
            "resolved_control_point_id": point["id"],
            "from_xy": [round(old_xy[0], 6), round(old_xy[1], 6)],
            "to_xy": [round(new_xy[0], 6), round(new_xy[1], 6)],
            "move_distance_m": round(move_distance, 6),
            "replaced_vertices": replacements,
        })
        if move_distance > large_move_threshold:
            warnings.append(
                f"Large move on {point['id']}: {round(move_distance, 3)} m may distort the footprint."
            )

    _validate_polygon(boundary_xy, "boundary")
    for index, void in enumerate(voids_xy, start=1):
        _validate_polygon(void, f"void_{index:02d}")
    for zone in wing_zone_polygons:
        for index, polygon in enumerate(zone["polygons_xy"], start=1):
            _validate_polygon(polygon, f"wing_zone.{zone['wing_id']}.{index:02d}")

    final_area = _net_area_from_zone_polygons(wing_zone_polygons)
    return {
        "applied": applied,
        "original_area_sqm": round(original_area, 6),
        "final_area_sqm": round(final_area, 6),
        "area_delta_sqm": round(final_area - original_area, 6),
        "warnings": warnings,
    }


def _target_from_edit(edit: dict[str, Any]) -> tuple[str, str | None]:
    target_fields = (
        "target",
        "control_point_id",
        "point_id",
        "handle_id",
        "selector",
        "corner",
        "direction",
        "label",
        "description",
    )
    parts = [
        str(edit[field]).strip()
        for field in target_fields
        if edit.get(field) not in (None, "")
    ]
    if edit.get("related_wing"):
        parts.append(str(edit["related_wing"]).strip())
    if edit.get("ring_kind"):
        parts.append(str(edit["ring_kind"]).strip())
    if parts:
        return " ".join(parts), None

    fallback = _fallback_target_from_move(edit)
    return (
        fallback,
        f"No control point target supplied; inferred '{fallback}' from the edit direction.",
    )


def _fallback_target_from_move(edit: dict[str, Any]) -> str:
    vector = edit.get("move_by_xy") or edit.get("move_to_xy")
    if isinstance(vector, (list, tuple)) and len(vector) >= 2:
        dx = float(vector[0])
        dy = float(vector[1])
        if dy >= 0 and dx >= 0:
            return "north_east"
        if dy >= 0 and dx < 0:
            return "north_west"
        if dy < 0 and dx >= 0:
            return "south_east"
        return "south_west"
    return "north_east"


def _resolve_control_point(target: str, control_points: list[dict[str, Any]]) -> dict[str, Any]:
    target_key = _lookup_key(target)
    matches = []
    for point in control_points:
        candidates = [point.get("id", ""), point.get("label_en", ""), point.get("label_es", "")]
        candidates.extend(point.get("aliases", []))
        if any(_lookup_key(candidate) == target_key for candidate in candidates):
            matches.append(point)
    if matches:
        return matches[0]

    directional_match = _resolve_directional_control_point(target_key, control_points)
    if directional_match is not None:
        return directional_match

    available = ", ".join(point["id"] for point in control_points[:12])
    raise ValueError(f"unknown control_point target '{target}'. Available examples: {available}")


def _resolve_directional_control_point(target_key: str, control_points: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not control_points:
        return None
    wants_east = _contains_any(target_key, {"east", "right", "derecha", "este", "e", "north_east", "south_east", "northeast", "southeast", "noreste", "sureste"})
    wants_west = _contains_any(target_key, {"west", "left", "izquierda", "oeste", "w", "north_west", "south_west", "northwest", "southwest", "noroeste", "suroeste"})
    wants_north = _contains_any(target_key, {"north", "upper", "top", "norte", "superior", "n", "north_east", "north_west", "northeast", "northwest", "noreste", "noroeste"})
    wants_south = _contains_any(target_key, {"south", "lower", "bottom", "sur", "inferior", "s", "south_east", "south_west", "southeast", "southwest", "sureste", "suroeste"})
    wants_outer = _contains_any(target_key, {"outer", "exterior", "outside"})
    wants_void = _contains_any(target_key, {"void", "patio", "courtyard", "vacio", "jardin", "garden"})
    wanted_wings = {
        wing_id
        for wing_id, aliases in {
            "east": {"east", "right", "derecha", "este"},
            "west": {"west", "left", "izquierda", "oeste"},
            "north": {"north", "upper", "top", "norte", "superior"},
            "south": {"south", "lower", "bottom", "sur", "inferior"},
            "core": {"core", "center", "central", "centro"},
        }.items()
        if _contains_any(target_key, aliases)
    }
    if not any((wants_east, wants_west, wants_north, wants_south, wants_outer, wants_void, wanted_wings)):
        return None

    candidates = [
        point
        for point in control_points
        if not wants_outer or point.get("ring_kind") == "outer"
    ]
    if wants_void:
        candidates = [point for point in candidates if point.get("ring_kind") == "void"]
    if not candidates:
        candidates = control_points

    xs = [float(point["coordinate"][0]) for point in candidates]
    ys = [float(point["coordinate"][1]) for point in candidates]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_x = max(max_x - min_x, 1e-9)
    span_y = max(max_y - min_y, 1e-9)

    def score(point: dict[str, Any]) -> float:
        x = float(point["coordinate"][0])
        y = float(point["coordinate"][1])
        value = 0.0
        if wants_east:
            value += (x - min_x) / span_x
        if wants_west:
            value += (max_x - x) / span_x
        if wants_north:
            value += (y - min_y) / span_y
        if wants_south:
            value += (max_y - y) / span_y
        if wanted_wings:
            related = set(point.get("related_wings", []))
            value += 0.4 * len(related & wanted_wings)
        if wants_outer and point.get("ring_kind") == "outer":
            value += 0.25
        if wants_void and point.get("ring_kind") == "void":
            value += 0.25
        return value

    return max(candidates, key=score)


def _contains_any(target_key: str, tokens: set[str]) -> bool:
    parts = set(target_key.split("_"))
    return any(token == target_key or token in parts for token in tokens)


def _edited_point_xy(edit: dict[str, Any], old_xy: tuple[float, float]) -> tuple[float, float]:
    has_move_by = "move_by_xy" in edit and edit["move_by_xy"] is not None
    has_move_to = "move_to_xy" in edit and edit["move_to_xy"] is not None
    if has_move_by == has_move_to:
        raise ValueError("each control point edit must provide exactly one of move_by_xy or move_to_xy")
    if has_move_to:
        move_to = edit["move_to_xy"]
        if not isinstance(move_to, (list, tuple)) or len(move_to) != 2:
            raise ValueError("move_to_xy must contain exactly two numbers")
        return (float(move_to[0]), float(move_to[1]))
    move_by = edit["move_by_xy"]
    if not isinstance(move_by, (list, tuple)) or len(move_by) != 2:
        raise ValueError("move_by_xy must contain exactly two numbers")
    return (old_xy[0] + float(move_by[0]), old_xy[1] + float(move_by[1]))


def _replace_matching_point(
    polygon: list[tuple[float, float]],
    old_xy: tuple[float, float],
    new_xy: tuple[float, float],
    *,
    tolerance: float = 1e-6,
) -> int:
    count = 0
    for index, point in enumerate(polygon):
        if _points_close(point, old_xy, tolerance=tolerance):
            polygon[index] = new_xy
            count += 1
    if polygon and polygon[0] != polygon[-1] and _points_close(polygon[0], polygon[-1], tolerance=tolerance):
        polygon[-1] = polygon[0]
    return count


def _validate_polygon(polygon: list[tuple[float, float]], label: str) -> None:
    if len(polygon) < 4 or not _points_close(polygon[0], polygon[-1]):
        raise ValueError(f"control point edit produced an open polygon: {label}")
    metrics = polygon_metrics(polygon)
    if metrics["area"] <= 1e-6:
        raise ValueError(f"control point edit collapsed polygon area: {label}")
    if _has_self_intersection(polygon):
        raise ValueError(f"control point edit produced a self-intersecting polygon: {label}")


def _has_self_intersection(polygon: list[tuple[float, float]]) -> bool:
    segments = list(zip(polygon, polygon[1:]))
    for i, first in enumerate(segments):
        for j, second in enumerate(segments):
            if j <= i:
                continue
            if abs(i - j) <= 1:
                continue
            if i == 0 and j == len(segments) - 1:
                continue
            if _segments_intersect(first[0], first[1], second[0], second[1]):
                return True
    return False


def _segments_intersect(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
) -> bool:
    def orientation(p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    o1 = orientation(a, b, c)
    o2 = orientation(a, b, d)
    o3 = orientation(c, d, a)
    o4 = orientation(c, d, b)
    return (o1 * o2 < -1e-9) and (o3 * o4 < -1e-9)


def _net_area_from_zone_polygons(wing_zone_polygons: list[dict[str, Any]]) -> float:
    return sum(
        polygon_metrics(polygon)["area"]
        for zone in wing_zone_polygons
        for polygon in zone["polygons_xy"]
    )


def _control_point_xy(point: dict[str, Any]) -> tuple[float, float]:
    coordinate = point["coordinate"]
    return (float(coordinate[0]), float(coordinate[1]))


def _lookup_key(value: Any) -> str:
    return str(value).strip().lower().replace("-", "_").replace(" ", "_")


def _points_close(
    first: tuple[float, float] | list[float],
    second: tuple[float, float] | list[float],
    *,
    tolerance: float = 1e-6,
) -> bool:
    return abs(float(first[0]) - float(second[0])) <= tolerance and abs(float(first[1]) - float(second[1])) <= tolerance


def _transform_polygon(
    polygon: list[tuple[float, float]],
    *,
    location_xy: tuple[float, float] | list[float],
    rotation_degrees: float,
    is_mirrored: bool,
    mirror_axis: str,
) -> list[tuple[float, float]]:
    angle = math.radians(float(rotation_degrees))
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    tx, ty = float(location_xy[0]), float(location_xy[1])
    transformed = []
    for x, y in polygon:
        if is_mirrored:
            x, y = ((x, -y) if mirror_axis == "x" else (-x, y))
        transformed.append((x * cos_a - y * sin_a + tx, x * sin_a + y * cos_a + ty))
    return transformed


def _point3d(point: tuple[float, float]) -> list[float]:
    return [round(point[0], 6), round(point[1], 6), 0.0]


def _polygon3d(polygon: list[tuple[float, float]]) -> list[list[float]]:
    return [_point3d(point) for point in polygon]


def _shape_graph(
    *,
    geometry_id: str,
    shape_type: str,
    wing_zones: list[dict[str, Any]],
    voids: list[list[tuple[float, float]]],
    semantic_profile: dict[str, Any],
    control_points: list[dict[str, Any]],
    editable_edges: list[dict[str, Any]],
) -> dict[str, Any]:
    """Lightweight named graph so the LLM can edit parts without guessing vertices."""
    nodes = [{
        "node_id": geometry_id,
        "node_type": "building",
        "label": f"{shape_type} building",
        "shape_type": shape_type,
    }]
    edges = []

    for zone in wing_zones:
        wing_node_id = f"{geometry_id}:wing:{zone['wing_id']}"
        nodes.append({
            "node_id": wing_node_id,
            "node_type": "wing",
            "label": zone["wing_id"],
            "area_sqm": zone["area_sqm"],
            "height_m": zone["height_m"],
            "centroid": zone["centroid"],
        })
        edges.append({
            "from": geometry_id,
            "to": wing_node_id,
            "relationship": "has_wing",
        })

    for index, void in enumerate(voids):
        void_label = "central_void" if len(voids) == 1 else f"void_{index + 1:02d}"
        void_node_id = f"{geometry_id}:void:{index + 1:02d}"
        nodes.append({
            "node_id": void_node_id,
            "node_type": "void",
            "label": void_label,
            "boundary": _polygon3d(void),
        })
        edges.append({
            "from": geometry_id,
            "to": void_node_id,
            "relationship": "contains_void",
        })

    return {
        "nodes": nodes,
        "edges": edges,
        "control_points": control_points,
        "editable_edges": editable_edges,
        "editable_handles": semantic_profile.get("semantic_handles", {}),
        "manipulation_affordances": semantic_profile.get("manipulation_affordances", []),
        "performance_priorities": semantic_profile.get("performance_priorities", []),
        "state_memory_contract": semantic_profile.get("state_memory_contract", {}),
    }


def _semantic_summary(profile: dict[str, Any]) -> dict[str, Any]:
    """Small catalog version; the full semantic profile stays in data.semantic_profile."""
    return {
        "spatial_tags": profile.get("spatial_tags", [])[:10],
        "recommended_intents": profile.get("recommended_intents", [])[:6],
        "performance_priorities": profile.get("performance_priorities", [])[:8],
        "manipulation_affordances": profile.get("manipulation_affordances", [])[:8],
        "semantic_handles": profile.get("semantic_handles", {}),
        "suggested_objective_weights": profile.get("suggested_objective_weights", {}),
        "recommended_next_tools": profile.get("recommended_next_tools", [])[:6],
    }


def _shape_graph_summary(shape_graph: dict[str, Any]) -> dict[str, Any]:
    """Small catalog version; detailed graph stays in data.shape_graph."""
    nodes = shape_graph.get("nodes", [])
    edges = shape_graph.get("edges", [])
    return {
        "node_count": len(nodes) if isinstance(nodes, list) else 0,
        "edge_count": len(edges) if isinstance(edges, list) else 0,
        "editable_handles": shape_graph.get("editable_handles", {}),
        "control_points": _control_point_summary(shape_graph.get("control_points", [])),
        "editable_edges": _editable_edge_summary(shape_graph.get("editable_edges", [])),
        "manipulation_affordances": shape_graph.get("manipulation_affordances", [])[:8],
        "performance_priorities": shape_graph.get("performance_priorities", [])[:8],
    }


def _control_point_summary(control_points: Any) -> list[dict[str, Any]]:
    if not isinstance(control_points, list):
        return []
    return [
        {
            "id": point.get("id"),
            "point_type": point.get("point_type"),
            "label_en": point.get("label_en"),
            "label_es": point.get("label_es"),
            "related_wings": point.get("related_wings", []),
        }
        for point in control_points
        if isinstance(point, dict)
    ]


def _editable_edge_summary(editable_edges: Any) -> list[dict[str, Any]]:
    if not isinstance(editable_edges, list):
        return []
    return [
        {
            "id": edge.get("id"),
            "edge_type": edge.get("edge_type"),
            "label_en": edge.get("label_en"),
            "label_es": edge.get("label_es"),
            "start_control_point_id": edge.get("start_control_point_id"),
            "end_control_point_id": edge.get("end_control_point_id"),
        }
        for edge in editable_edges
        if isinstance(edge, dict)
    ]


__all__ = [
    "DEFAULT_HEIGHT_M",
    "SUPPORTED_BUILDING_TYPES",
    "WING_ALIASES",
    "TOOL_DEFINITION",
    "shape_library_loader",
]
