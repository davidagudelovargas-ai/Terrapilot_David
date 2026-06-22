"""Standalone parametric library for architectural letter-shaped footprints.

The library intentionally returns 2D geometry only.  Each ``wing_zone`` carries
an architectural height in metres so Rhino/Grasshopper can extrude the zones in
a later step without coupling this module to RhinoCommon or Shapely.

Quick example::

    result = generate_architectural_shape(
        area=1800.0,
        building_type="H",
        height_m=18.0,
        wing_parameters={
            "west": {"height_m": 24.0},
            "east": {"height_m": 12.0, "width_factor": 1.2},
        },
    )

The returned dictionary contains ``boundary``, ``voids``, ``wing_zones``,
``control_points``, ``editable_edges`` and ``height_summary``. Main geometry
coordinates are local XY tuples and all polygons are closed.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from typing import Any


DEFAULT_HEIGHT_M = 18.0
SUPPORTED_BUILDING_TYPES = ("I", "L", "T", "U", "H", "X", "Y", "Z", "O", "C", "E", "F", "V", "K", "S")


# Rows are written from north to south. Dots are voids; labels identify wings.
# Repeated labels are aggregated into one wing_zone containing one or more cells.
_SHAPE_GRIDS: dict[str, tuple[str, ...]] = {
    "I": ("WWCEE",),
    "L": ("WWCEE", "WWCEE", "WW...", "WW...", "WW..."),
    "T": ("WWCEE", "WWCEE", "..C..", "..C..", "..C.."),
    "U": ("WW.EE", "WW.EE", "WW.EE", "WWCEE", "WWCEE"),
    "H": ("WW.EE", "WW.EE", "WWCEE", "WWCEE", "WW.EE", "WW.EE"),
    "X": ("WW.EE", "WWCEE", ".WCE.", "WWCEE", "WW.EE"),
    "Y": ("WW.EE", "WWCEE", ".WCE.", "..C..", "..C.."),
    "Z": ("NNNNN", "...NE", "..CNE", ".SWC.", "SW...", "SSSSS"),
    "O": ("NNNNN", "WW.EE", "WW.EE", "WW.EE", "SSSSS"),
    "C": ("NNNNN", "WW...", "WW...", "WW...", "SSSSS"),
    "E": ("NNNNN", "WW...", "WWCCC", "WW...", "SSSSS"),
    "F": ("NNNNN", "WW...", "WWCCC", "WW...", "WW..."),
    "V": ("WW.EE", "WW.EE", ".W.E.", ".WCE.", "..C.."),
    "K": ("WW.NE", "WWNE.", "WWC..", "WWSE.", "WW.SE"),
    "S": ("NNNNN", "WW...", "WWCCC", "...EE", "SSSSS"),
}

_WING_NAMES = {
    "W": "west",
    "E": "east",
    "C": "core",
    "N": "north",
    "S": "south",
}

WING_ALIASES = {
    "w": "west",
    "west": "west",
    "left": "west",
    "izquierda": "west",
    "ala_izquierda": "west",
    "e": "east",
    "east": "east",
    "right": "east",
    "derecha": "east",
    "ala_derecha": "east",
    "c": "core",
    "core": "core",
    "center": "core",
    "centre": "core",
    "central": "core",
    "centro": "core",
    "n": "north",
    "north": "north",
    "top": "north",
    "upper": "north",
    "norte": "north",
    "superior": "north",
    "s": "south",
    "south": "south",
    "bottom": "south",
    "lower": "south",
    "sur": "south",
    "inferior": "south",
}

NON_WING_SPATIAL_ALIASES = {
    "atrium",
    "central_court",
    "central_void",
    "court",
    "courtyard",
    "garden",
    "jardin",
    "jardín",
    "patio",
    "patio_central",
    "plaza",
    "vacio",
    "vacío",
    "void",
    "void_central",
}

_SEMANTIC_PROFILES: dict[str, dict[str, Any]] = {
    "I": {
        "spatial_tags": ["linear_bar", "corridor", "urban_edge", "long_facade", "park_edge", "simple_circulation"],
        "recommended_intents": [
            "clear corridor",
            "long facade facing a street or park",
            "linear public frontage",
            "simple single-wing program",
        ],
        "circulation_pattern": "linear corridor",
        "public_space_potential": "works well as an active edge along a street, park, or public path",
        "privacy_potential": "low; add landscape buffers or orient the long facade carefully",
        "daylight_potential": "high along both long facades if depth remains controlled",
        "urban_edge_potential": "high for frontage, park edge, or street wall conditions",
    },
    "L": {
        "spatial_tags": ["corner", "urban_edge", "protected_garden", "plaza_edge", "public_private_transition"],
        "recommended_intents": [
            "hold a corner",
            "frame a side garden",
            "create a protected outdoor room",
            "make two urban edges",
        ],
        "circulation_pattern": "bent corridor with one corner hinge",
        "public_space_potential": "good for framing an entry court, plaza corner, or garden edge",
        "privacy_potential": "medium-high; the inside corner can shield a garden or patio",
        "daylight_potential": "medium-high with two exposed wings and one sheltered corner",
        "urban_edge_potential": "high for corners, street-to-park transitions, and edge definition",
    },
    "T": {
        "spatial_tags": ["multi_wing", "central_node", "distributed_program", "cross_axis", "public_entry"],
        "recommended_intents": [
            "central lobby with one main spine",
            "public entry plus side wings",
            "separate front and back programs",
            "connect several directions from one node",
        ],
        "circulation_pattern": "central node with one spine and crossbar",
        "public_space_potential": "good for a strong entrance axis or public head condition",
        "privacy_potential": "medium; crossbar can buffer private wings from public approach",
        "daylight_potential": "medium-high because the wings expose multiple facades",
        "urban_edge_potential": "medium-high when the crossbar faces a street or access edge",
    },
    "U": {
        "spatial_tags": ["courtyard", "void", "protected_open_space", "garden", "plaza", "privacy", "daylight"],
        "recommended_intents": [
            "protected courtyard",
            "garden inside the mass",
            "public or semi-public court",
            "more daylight around a patio",
        ],
        "circulation_pattern": "perimeter wings around an open court",
        "public_space_potential": "high for a court, garden, atrium, or small plaza open to one side",
        "privacy_potential": "high; the court can be shielded from street or neighbors",
        "daylight_potential": "high because the inner court adds extra facade exposure",
        "urban_edge_potential": "medium-high; the closed side can define an edge while the open side addresses access",
    },
    "H": {
        "spatial_tags": ["multi_wing", "central_node", "distributed_program", "corridor", "cross_ventilation", "dual_edge"],
        "recommended_intents": [
            "separate two program bars",
            "connect wings with a central spine",
            "maximize facade exposure",
            "create two semi-open courts",
        ],
        "circulation_pattern": "two parallel wings joined by a central connector",
        "public_space_potential": "medium-high; spaces between wings can become entry courts or gardens",
        "privacy_potential": "medium; opposite wings can separate public and private uses",
        "daylight_potential": "high because both bars have strong facade exposure",
        "urban_edge_potential": "medium-high for double-frontage or campus-like layouts",
    },
    "X": {
        "spatial_tags": ["multi_wing", "central_node", "distributed_program", "radial_circulation", "views", "cross_ventilation"],
        "recommended_intents": [
            "radial distribution",
            "multiple views",
            "separate program wings",
            "central hub with four directions",
        ],
        "circulation_pattern": "radial from a central node",
        "public_space_potential": "medium; arms can frame small pockets of open space",
        "privacy_potential": "medium; program separation is strong but edges are exposed",
        "daylight_potential": "high because the arms maximize perimeter",
        "urban_edge_potential": "medium; best for open sites rather than strict street walls",
    },
    "Y": {
        "spatial_tags": ["multi_wing", "central_node", "distributed_program", "branching_paths", "views", "landscape_orientation"],
        "recommended_intents": [
            "branch toward three views",
            "connect landscape paths",
            "separate public and private wings",
            "make a central lobby with three arms",
        ],
        "circulation_pattern": "branching circulation from a central node",
        "public_space_potential": "medium; arms can define triangular gardens or approach spaces",
        "privacy_potential": "medium-high when wings are assigned different programs",
        "daylight_potential": "high due to multiple exposed arms",
        "urban_edge_potential": "medium; works best as a pavilion or campus form",
    },
    "Z": {
        "spatial_tags": ["dynamic_path", "corridor", "urban_edge", "stepped_edge", "processional_route", "pathway"],
        "recommended_intents": [
            "dynamic circulation route",
            "connect two offsets",
            "create a stepped urban edge",
            "make a less rigid mass",
        ],
        "circulation_pattern": "diagonal or stepped connector between opposite ends",
        "public_space_potential": "medium; stepped edges can form pockets or thresholds",
        "privacy_potential": "medium; offsets can screen parts of the building",
        "daylight_potential": "medium-high due to broken frontage and exposed corners",
        "urban_edge_potential": "medium-high for non-orthogonal edges, paths, and transitions",
    },
    "O": {
        "spatial_tags": ["courtyard", "void", "protected_open_space", "garden", "plaza", "privacy", "central_court"],
        "recommended_intents": [
            "central courtyard",
            "quiet interior garden",
            "protected plaza",
            "high privacy around an open core",
        ],
        "circulation_pattern": "loop or perimeter circulation around a central court",
        "public_space_potential": "high for an internal plaza, garden, or atrium-like court",
        "privacy_potential": "very high; the void is enclosed by building mass",
        "daylight_potential": "high for inward-facing rooms, but watch perimeter depth",
        "urban_edge_potential": "high as a strong perimeter block with internal open space",
    },
    "C": {
        "spatial_tags": ["courtyard", "void", "protected_open_space", "garden", "plaza", "public_opening", "privacy"],
        "recommended_intents": [
            "open courtyard facing access",
            "small public plaza",
            "protected garden open to one side",
            "more daylight through a carved mass",
        ],
        "circulation_pattern": "three-sided perimeter around an open court",
        "public_space_potential": "very high for a plaza, atrium edge, or open entry court",
        "privacy_potential": "high if the open side faces the right direction",
        "daylight_potential": "high because the open side and court increase facade exposure",
        "urban_edge_potential": "high for framing public space while keeping one side open",
    },
    "E": {
        "spatial_tags": ["courtyard", "void", "protected_open_space", "multi_court", "corridor", "distributed_program"],
        "recommended_intents": [
            "multiple small courts",
            "program wings off a main spine",
            "daylight between parallel bars",
            "semi-private gardens",
        ],
        "circulation_pattern": "main spine with repeated side wings",
        "public_space_potential": "medium-high; gaps between wings can become patios or pocket plazas",
        "privacy_potential": "medium-high because courts can be differentiated by program",
        "daylight_potential": "high; repeated gaps bring light deep into the mass",
        "urban_edge_potential": "medium-high when the spine forms an edge and wings open inward",
    },
    "F": {
        "spatial_tags": ["corridor", "multi_wing", "urban_edge", "program_spine", "asymmetric_mass"],
        "recommended_intents": [
            "program spine with two branches",
            "asymmetric public/private arrangement",
            "long edge plus secondary wings",
            "clear circulation with differentiated rooms",
        ],
        "circulation_pattern": "main spine with two side branches",
        "public_space_potential": "medium; side branches can frame smaller entry or garden pockets",
        "privacy_potential": "medium; asymmetry helps separate uses",
        "daylight_potential": "medium-high with exposed branch facades",
        "urban_edge_potential": "high when the spine is used as a street or park edge",
    },
    "V": {
        "spatial_tags": ["open_angle", "view_cone", "landscape_orientation", "public_opening", "courtyard_potential"],
        "recommended_intents": [
            "open toward a view",
            "frame a landscape or park",
            "create a directional entrance court",
            "orient two wings toward daylight",
        ],
        "circulation_pattern": "two wings converging toward a hinge or point",
        "public_space_potential": "medium-high; the open angle can frame a forecourt",
        "privacy_potential": "medium; the open side should be oriented carefully",
        "daylight_potential": "high when the V opens toward sun or view",
        "urban_edge_potential": "medium; stronger as a landscape or pavilion form than a street wall",
    },
    "K": {
        "spatial_tags": ["multi_wing", "central_node", "distributed_program", "branching_paths", "asymmetric_mass", "views"],
        "recommended_intents": [
            "asymmetric branching program",
            "separate wings by use",
            "create several view directions",
            "make one arm larger or more important",
        ],
        "circulation_pattern": "branching circulation from a main spine",
        "public_space_potential": "medium; branches can frame small landscape pockets",
        "privacy_potential": "medium-high because wings can be assigned distinct privacy levels",
        "daylight_potential": "high due to branch exposure and separated wings",
        "urban_edge_potential": "medium; best for sites needing varied orientation",
    },
    "S": {
        "spatial_tags": ["courtyard", "void", "protected_open_space", "dynamic_path", "multi_court", "stepped_edge"],
        "recommended_intents": [
            "sequence of courtyards",
            "dynamic path through the mass",
            "alternating public and private gardens",
            "less rigid building edge",
        ],
        "circulation_pattern": "stepped or serpentine route with alternating courts",
        "public_space_potential": "medium-high; alternating voids can become pocket plazas or gardens",
        "privacy_potential": "medium-high; courts can have different privacy levels",
        "daylight_potential": "high because the carved sequence increases exposed edges",
        "urban_edge_potential": "medium-high for stepped boundaries and park/path relationships",
    },
}


def generate_architectural_shape(
    area: float,
    building_type: str = "I",
    building_depth: float = 15.0,
    shape_ratio: float = 0.66,
    wing_parameters: dict[str, dict[str, float]] | None = None,
    height_m: float = DEFAULT_HEIGHT_M,
) -> dict[str, Any]:
    """Create a local 2D footprint and height metadata.

    ``width_factor`` expands grid columns occupied by a wing;
    ``length_factor`` expands its rows. Shared rows/columns use the largest
    requested factor, which preserves a connected, non-overlapping footprint.
    The whole layout is finally scaled to exactly ``area`` square metres.
    """
    building_type = str(building_type).strip().upper()
    if area <= 0:
        raise ValueError("area must be greater than 0")
    if building_depth <= 0:
        raise ValueError("building_depth must be greater than 0")
    if not math.isfinite(float(height_m)) or height_m <= 0:
        raise ValueError("height_m must be greater than 0")
    if building_type not in SUPPORTED_BUILDING_TYPES:
        raise ValueError(f"building_type must be one of: {', '.join(SUPPORTED_BUILDING_TYPES)}")
    if not 0 < shape_ratio < 1:
        raise ValueError("shape_ratio must be between 0 and 1")

    grid = _SHAPE_GRIDS[building_type]
    available_wings = sorted({_WING_NAMES[token] for row in grid for token in row if token != "."})
    parameters = _validate_wing_parameters(
        wing_parameters or {},
        available_wings,
        default_height_m=float(height_m),
    )

    aspect = math.sqrt(shape_ratio / (1.0 - shape_ratio))
    base_width = building_depth * aspect
    base_length = building_depth / aspect
    column_widths = []
    for column in range(len(grid[0])):
        factors = [parameters[_WING_NAMES[row[column]]]["width_factor"] for row in grid if row[column] != "."]
        column_widths.append(base_width * (max(factors) if factors else 1.0))
    row_heights = []
    for row in grid:
        factors = [parameters[_WING_NAMES[token]]["length_factor"] for token in row if token != "."]
        row_heights.append(base_length * (max(factors) if factors else 1.0))

    x_edges = _centred_edges(column_widths)
    y_edges_top_to_bottom = list(reversed(_centred_edges(list(reversed(row_heights)))))
    cells: list[dict[str, Any]] = []
    for row_index, row in enumerate(grid):
        y_top = y_edges_top_to_bottom[row_index]
        y_bottom = y_edges_top_to_bottom[row_index + 1]
        for column_index, token in enumerate(row):
            if token == ".":
                continue
            polygon = _close_polygon([
                (x_edges[column_index], y_bottom),
                (x_edges[column_index + 1], y_bottom),
                (x_edges[column_index + 1], y_top),
                (x_edges[column_index], y_top),
            ])
            cells.append({"wing_id": _WING_NAMES[token], "polygon": polygon})

    rings = _union_rings([cell["polygon"] for cell in cells])
    outer = max(rings, key=lambda ring: polygon_metrics(ring)["area"])
    voids = [ring for ring in rings if ring is not outer]
    gross_area = sum(polygon_metrics(cell["polygon"])["area"] for cell in cells)
    scale = math.sqrt(area / gross_area)

    outer = _normalize_ring_start(_scale_polygon(outer, scale))
    voids = [_normalize_ring_start(_scale_polygon(ring, scale)) for ring in voids]
    for cell in cells:
        cell["polygon"] = _normalize_ring_start(_scale_polygon(cell["polygon"], scale))

    grouped: dict[str, list[list[tuple[float, float]]]] = defaultdict(list)
    for cell in cells:
        grouped[cell["wing_id"]].append(cell["polygon"])

    wing_zones: list[dict[str, Any]] = []
    for wing_id in available_wings:
        polygons = grouped[wing_id]
        zone_area = sum(polygon_metrics(polygon)["area"] for polygon in polygons)
        centroid = _weighted_centroid(polygons)
        wing_zones.append({
            "wing_id": wing_id,
            "height_m": parameters[wing_id]["height_m"],
            "area_sqm": zone_area,
            "centroid": centroid,
            "polygons": polygons,
        })

    height_summary = _height_summary(wing_zones)
    control_points = _control_points_for_ring(
        building_type=building_type,
        ring=outer,
        ring_id="outer",
        ring_kind="outer",
        cells=cells,
        available_wings=available_wings,
    )
    editable_edges = _editable_edges_for_ring(
        building_type=building_type,
        ring_id="outer",
        control_points=control_points,
        ring_kind="outer",
    )
    for index, void in enumerate(voids):
        ring_id = "void01" if len(voids) == 1 else f"void{index + 1:02d}"
        void_points = _control_points_for_ring(
            building_type=building_type,
            ring=void,
            ring_id=ring_id,
            ring_kind="void",
            cells=cells,
            available_wings=available_wings,
        )
        control_points.extend(void_points)
        editable_edges.extend(_editable_edges_for_ring(
            building_type=building_type,
            ring_id=ring_id,
            control_points=void_points,
            ring_kind="void",
        ))
    semantic_profile = _semantic_profile(
        building_type,
        available_wings=available_wings,
        void_count=len(voids),
        control_points=control_points,
        editable_edges=editable_edges,
    )
    return {
        "shape_type": building_type,
        "boundary": outer,
        "voids": voids,
        "wing_zones": wing_zones,
        "height_summary": height_summary,
        "available_wings": available_wings,
        "wing_aliases": _available_wing_aliases(available_wings),
        "control_points": control_points,
        "editable_edges": editable_edges,
        "semantic_profile": semantic_profile,
        "parameters": {
            "area": float(area),
            "building_type": building_type,
            "building_depth": float(building_depth),
            "shape_ratio": float(shape_ratio),
            "height_m": float(height_m),
            "wing_parameters": parameters,
        },
    }


def _validate_wing_parameters(
    overrides: dict[str, dict[str, float]],
    available_wings: list[str],
    *,
    default_height_m: float = DEFAULT_HEIGHT_M,
) -> dict[str, dict[str, float]]:
    if not isinstance(overrides, dict):
        raise ValueError("wing_parameters must be an object keyed by wing_id")
    overrides = _normalize_wing_parameter_keys(overrides, available_wings)
    unknown = sorted(set(overrides) - set(available_wings))
    if unknown:
        raise ValueError(f"unknown wing_id(s): {', '.join(unknown)}; available: {', '.join(available_wings)}")

    resolved: dict[str, dict[str, float]] = {}
    for wing_id in available_wings:
        raw = overrides.get(wing_id, {})
        if not isinstance(raw, dict):
            raise ValueError(f"wing_parameters.{wing_id} must be an object")
        unsupported = sorted(set(raw) - {"height_m", "length_factor", "width_factor"})
        if unsupported:
            raise ValueError(f"unsupported parameter(s) for {wing_id}: {', '.join(unsupported)}")
        values = {
            "height_m": float(raw.get("height_m", default_height_m)),
            "length_factor": float(raw.get("length_factor", 1.0)),
            "width_factor": float(raw.get("width_factor", 1.0)),
        }
        for name, value in values.items():
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"wing_parameters.{wing_id}.{name} must be greater than 0")
        resolved[wing_id] = values
    return resolved


def _normalize_wing_parameter_keys(
    overrides: dict[str, dict[str, float]],
    available_wings: list[str],
) -> dict[str, Any]:
    available = set(available_wings)
    requested_keys = {_normalize_alias_key(key) for key in overrides}
    normalized: dict[str, Any] = {}

    for raw_key, raw_value in overrides.items():
        wing_id = _resolve_wing_id(str(raw_key), available, requested_keys)
        if wing_id is None:
            normalized_key = _normalize_alias_key(str(raw_key))
            if _is_non_wing_spatial_handle(normalized_key, available):
                continue
            wing_id = _normalize_alias_key(str(raw_key))
        if isinstance(raw_value, dict) and isinstance(normalized.get(wing_id), dict):
            normalized[wing_id].update(raw_value)
        else:
            normalized[wing_id] = raw_value

    return normalized


def _resolve_wing_id(
    raw_key: str,
    available_wings: set[str],
    requested_keys: set[str],
) -> str | None:
    key = _normalize_alias_key(raw_key)
    if key in available_wings:
        return key

    # For C/E-like footprints, users often say left/right when they mean the
    # two open arms. Those arms are represented as north/south in the library.
    lateral_pair_requested = bool({"left", "right", "izquierda", "derecha"} & requested_keys)
    if lateral_pair_requested and "east" not in available_wings and {"north", "south"}.issubset(available_wings):
        if key in {"left", "izquierda", "ala_izquierda"}:
            return "north"
        if key in {"right", "derecha", "ala_derecha"}:
            return "south"

    aliased = WING_ALIASES.get(key)
    if aliased in available_wings:
        return aliased

    return None


def _is_non_wing_spatial_handle(key: str, available_wings: set[str]) -> bool:
    if key in NON_WING_SPATIAL_ALIASES:
        return True
    # Natural prompts such as "patio central" often produce a "central"
    # parameter. If the footprint has no core wing, central means the void,
    # not a missing wing, so we ignore it rather than failing the generation.
    return WING_ALIASES.get(key) == "core" and "core" not in available_wings


def _normalize_alias_key(value: str) -> str:
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def _available_wing_aliases(available_wings: list[str]) -> dict[str, list[str]]:
    available = set(available_wings)
    aliases: dict[str, set[str]] = {wing_id: {wing_id} for wing_id in available_wings}
    for alias, wing_id in WING_ALIASES.items():
        if wing_id in available:
            aliases[wing_id].add(alias)

    if "east" not in available and {"north", "south"}.issubset(available):
        for wing_aliases in aliases.values():
            wing_aliases.difference_update({"left", "izquierda", "ala_izquierda", "right", "derecha", "ala_derecha"})
        aliases["north"].update({"left", "izquierda", "ala_izquierda"})
        aliases["south"].update({"right", "derecha", "ala_derecha"})

    return {wing_id: sorted(values) for wing_id, values in aliases.items()}


def _control_points_for_ring(
    *,
    building_type: str,
    ring: list[tuple[float, float]],
    ring_id: str,
    ring_kind: str,
    cells: list[dict[str, Any]],
    available_wings: list[str],
) -> list[dict[str, Any]]:
    metrics = polygon_metrics(ring)
    points = ring[:-1]
    control_points: list[dict[str, Any]] = []
    for index, point in enumerate(points, start=1):
        related_wings = _wings_touching_point(point, cells)
        if not related_wings:
            related_wings = _infer_related_wings_from_position(point, metrics, available_wings)
        classification = _classify_control_point(point, metrics, ring_kind)
        point_id = f"{building_type}_{ring_id}_v{index:02d}"
        label_en = f"{classification['label_en']} {classification['part_en']}"
        label_es = f"{classification['label_es']} {classification['part_es']}"
        aliases = _control_point_aliases(
            point_id=point_id,
            label_en=label_en,
            label_es=label_es,
            classification=classification,
            related_wings=related_wings,
            ring_kind=ring_kind,
        )
        control_points.append({
            "id": point_id,
            "point_type": "void_corner" if ring_kind == "void" else "outer_corner",
            "ring_id": ring_id,
            "ring_kind": ring_kind,
            "vertex_index": index - 1,
            "coordinate": _point3d_metadata(point),
            "label_en": label_en,
            "label_es": label_es,
            "aliases": aliases,
            "related_wings": related_wings,
            "allowed_operations": _allowed_point_operations(ring_kind),
        })
    return control_points


def _editable_edges_for_ring(
    *,
    building_type: str,
    ring_id: str,
    control_points: list[dict[str, Any]],
    ring_kind: str,
) -> list[dict[str, Any]]:
    edges: list[dict[str, Any]] = []
    if len(control_points) < 2:
        return edges
    for index, start in enumerate(control_points):
        end = control_points[(index + 1) % len(control_points)]
        start_xy = _point2d_from_metadata(start["coordinate"])
        end_xy = _point2d_from_metadata(end["coordinate"])
        edge_id = f"{building_type}_{ring_id}_e{index + 1:02d}"
        orientation = _edge_orientation(start_xy, end_xy)
        related_wings = _unique(start.get("related_wings", []) + end.get("related_wings", []))
        part_en = "void edge" if ring_kind == "void" else "outer edge"
        part_es = "borde del vacio" if ring_kind == "void" else "borde exterior"
        label_en = f"{orientation} {part_en}"
        label_es = f"{_edge_orientation_es(orientation)} {part_es}"
        aliases = _edge_aliases(edge_id, label_en, label_es, orientation, related_wings, ring_kind)
        edges.append({
            "id": edge_id,
            "edge_type": "void_edge" if ring_kind == "void" else "outer_edge",
            "ring_id": ring_id,
            "ring_kind": ring_kind,
            "start_control_point_id": start["id"],
            "end_control_point_id": end["id"],
            "start_coordinate": start["coordinate"],
            "end_coordinate": end["coordinate"],
            "orientation": orientation,
            "label_en": label_en,
            "label_es": label_es,
            "aliases": aliases,
            "related_wings": related_wings,
            "allowed_operations": ["move_edge", "make_diagonal", "break_symmetry"],
        })
    return edges


def _classify_control_point(
    point: tuple[float, float],
    metrics: dict[str, Any],
    ring_kind: str,
) -> dict[str, str]:
    min_x, min_y = metrics["bbox_min"]
    max_x, max_y = metrics["bbox_max"]
    center_x = (min_x + max_x) / 2.0
    center_y = (min_y + max_y) / 2.0
    span_x = max(max_x - min_x, 1e-9)
    span_y = max(max_y - min_y, 1e-9)
    tol_x = span_x * 0.08
    tol_y = span_y * 0.08
    x, y = point

    if x > center_x + tol_x:
        horizontal_en, horizontal_es = "right", "derecha"
    elif x < center_x - tol_x:
        horizontal_en, horizontal_es = "left", "izquierda"
    else:
        horizontal_en, horizontal_es = "central", "central"

    if y > center_y + tol_y:
        vertical_en, vertical_es = "upper", "superior"
    elif y < center_y - tol_y:
        vertical_en, vertical_es = "lower", "inferior"
    else:
        vertical_en, vertical_es = "middle", "media"

    part_en = "void corner" if ring_kind == "void" else "outer corner"
    part_es = "esquina del vacio" if ring_kind == "void" else "esquina exterior"
    return {
        "horizontal_en": horizontal_en,
        "horizontal_es": horizontal_es,
        "vertical_en": vertical_en,
        "vertical_es": vertical_es,
        "label_en": f"{vertical_en} {horizontal_en}",
        "label_es": f"{vertical_es} {horizontal_es}",
        "part_en": part_en,
        "part_es": part_es,
    }


def _control_point_aliases(
    *,
    point_id: str,
    label_en: str,
    label_es: str,
    classification: dict[str, str],
    related_wings: list[str],
    ring_kind: str,
) -> list[str]:
    aliases = [
        point_id,
        label_en,
        label_es,
        f"{classification['vertical_en']} {classification['horizontal_en']} corner",
        f"{classification['vertical_es']} {classification['horizontal_es']} esquina",
        f"corner {classification['horizontal_en']}",
        f"esquina {classification['horizontal_es']}",
        f"punto {classification['horizontal_es']}",
    ]
    for wing_id in related_wings:
        aliases.extend([
            f"{wing_id} wing corner",
            f"{wing_id} wing point",
            f"{wing_id} arm corner",
            f"esquina ala {wing_id}",
            f"punto ala {wing_id}",
        ])
        if wing_id == "east":
            aliases.extend(["right arm corner", "right wing corner", "esquina derecha", "brazo derecho", "ala derecha"])
        elif wing_id == "west":
            aliases.extend(["left arm corner", "left wing corner", "esquina izquierda", "brazo izquierdo", "ala izquierda"])
        elif wing_id == "north":
            aliases.extend(["upper arm corner", "north wing corner", "esquina superior", "ala norte"])
        elif wing_id == "south":
            aliases.extend(["lower arm corner", "south wing corner", "esquina inferior", "ala sur"])
        elif wing_id == "core":
            aliases.extend(["central corner", "core corner", "esquina central", "nodo central"])
    if ring_kind == "void":
        aliases.extend(["patio corner", "courtyard corner", "void corner", "esquina patio", "esquina del patio", "esquina vacio"])
    return _unique([alias for alias in aliases if alias])


def _edge_aliases(
    edge_id: str,
    label_en: str,
    label_es: str,
    orientation: str,
    related_wings: list[str],
    ring_kind: str,
) -> list[str]:
    aliases = [edge_id, label_en, label_es, f"{orientation} edge", f"borde {orientation}"]
    for wing_id in related_wings:
        aliases.extend([f"{wing_id} edge", f"{wing_id} facade", f"borde {wing_id}", f"fachada {wing_id}"])
    if ring_kind == "void":
        aliases.extend(["patio edge", "courtyard edge", "void edge", "borde patio", "borde del vacio"])
    return _unique([alias for alias in aliases if alias])


def _allowed_point_operations(ring_kind: str) -> list[str]:
    if ring_kind == "void":
        return ["move_point", "resize_void", "open_courtyard", "make_diagonal"]
    return ["move_point", "make_diagonal", "break_symmetry"]


def _wings_touching_point(point: tuple[float, float], cells: list[dict[str, Any]]) -> list[str]:
    wings: list[str] = []
    for cell in cells:
        polygon = cell["polygon"]
        if any(_points_close(point, vertex) for vertex in polygon[:-1]):
            wings.append(cell["wing_id"])
    return sorted(set(wings))


def _infer_related_wings_from_position(
    point: tuple[float, float],
    metrics: dict[str, Any],
    available_wings: list[str],
) -> list[str]:
    available = set(available_wings)
    min_x, min_y = metrics["bbox_min"]
    max_x, max_y = metrics["bbox_max"]
    center_x = (min_x + max_x) / 2.0
    center_y = (min_y + max_y) / 2.0
    x, y = point
    inferred: list[str] = []
    if x >= center_x and "east" in available:
        inferred.append("east")
    if x <= center_x and "west" in available:
        inferred.append("west")
    if y >= center_y and "north" in available:
        inferred.append("north")
    if y <= center_y and "south" in available:
        inferred.append("south")
    if not inferred and "core" in available:
        inferred.append("core")
    return inferred


def _edge_orientation(start: tuple[float, float], end: tuple[float, float]) -> str:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    if abs(dx) > abs(dy) * 3:
        return "horizontal"
    if abs(dy) > abs(dx) * 3:
        return "vertical"
    return "diagonal"


def _edge_orientation_es(orientation: str) -> str:
    return {"horizontal": "horizontal", "vertical": "vertical", "diagonal": "diagonal"}.get(orientation, orientation)


def _point3d_metadata(point: tuple[float, float]) -> list[float]:
    return [round(point[0], 6), round(point[1], 6), 0.0]


def _point2d_from_metadata(point: list[float] | tuple[float, ...]) -> tuple[float, float]:
    return (float(point[0]), float(point[1]))


def _points_close(
    first: tuple[float, float] | list[float],
    second: tuple[float, float] | list[float],
    *,
    tolerance: float = 1e-6,
) -> bool:
    return abs(float(first[0]) - float(second[0])) <= tolerance and abs(float(first[1]) - float(second[1])) <= tolerance


def _semantic_profile(
    building_type: str,
    *,
    available_wings: list[str] | None = None,
    void_count: int = 0,
    control_points: list[dict[str, Any]] | None = None,
    editable_edges: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    profile = dict(_SEMANTIC_PROFILES.get(building_type) or {
        "spatial_tags": ["architectural_footprint"],
        "recommended_intents": ["generic building footprint"],
        "circulation_pattern": "undefined",
        "public_space_potential": "unknown",
        "privacy_potential": "unknown",
        "daylight_potential": "unknown",
        "urban_edge_potential": "unknown",
    })
    profile.setdefault("spatial_tags", ["architectural_footprint"])
    profile.setdefault("recommended_intents", ["generic building footprint"])
    profile.setdefault("circulation_pattern", "undefined")
    profile.setdefault("public_space_potential", "unknown")
    profile.setdefault("privacy_potential", "unknown")
    profile.setdefault("daylight_potential", "unknown")
    profile.setdefault("urban_edge_potential", "unknown")

    tags = set(profile["spatial_tags"])
    available_wings = available_wings or []
    profile.update({
        "program_affinities": _program_affinities(building_type, tags),
        "performance_priorities": _performance_priorities(tags),
        "manipulation_affordances": _manipulation_affordances(building_type, tags),
        "site_context_affordances": _site_context_affordances(tags),
        "natural_language_triggers": _natural_language_triggers(building_type, tags),
        "semantic_handles": _semantic_handles(available_wings, void_count, control_points, editable_edges),
        "state_memory_contract": _state_memory_contract(),
        "suggested_objective_weights": _suggested_objective_weights(tags),
        "recommended_next_tools": _recommended_next_tools(tags),
        "benchmark_fields": _benchmark_fields(),
    })
    return _json_ready(profile)


def _program_affinities(building_type: str, tags: set[str]) -> list[str]:
    affinities = ["residential", "mixed_use"]
    if tags & {"urban_edge", "long_facade", "public_entry", "public_opening", "plaza_edge"}:
        affinities.extend(["commercial", "public_access", "visitor_heavy"])
    if tags & {"multi_wing", "distributed_program", "central_node"}:
        affinities.extend(["office", "education", "campus", "mixed_use"])
    if tags & {"courtyard", "void", "garden", "protected_open_space"}:
        affinities.extend(["housing", "hospitality", "community", "quiet_program"])
    if building_type in {"I", "L", "C", "T", "H"}:
        affinities.extend(["commercial", "mixed_use"])
    return _unique(affinities)


def _performance_priorities(tags: set[str]) -> list[str]:
    priorities = ["fit_inside_site", "usable_area", "clear_circulation"]
    if tags & {"courtyard", "void", "daylight", "central_court", "multi_court"}:
        priorities.extend(["sunlight", "daylight", "privacy"])
    if tags & {"urban_edge", "public_entry", "public_opening", "plaza", "plaza_edge"}:
        priorities.extend(["accessibility", "public_space", "street_presence"])
    if tags & {"views", "view_cone", "landscape_orientation", "park_edge"}:
        priorities.extend(["views", "landscape_connection"])
    if tags & {"garden", "protected_garden", "park_edge", "protected_open_space"}:
        priorities.extend(["green_area", "vegetation_preservation"])
    if tags & {"multi_wing", "distributed_program", "central_node"}:
        priorities.extend(["program_separation", "wayfinding"])
    return _unique(priorities)


def _manipulation_affordances(building_type: str, tags: set[str]) -> list[str]:
    affordances = ["move_building", "rotate_building", "mirror_building", "scale_footprint"]
    if tags & {"multi_wing", "distributed_program", "branching_paths"}:
        affordances.extend(["resize_wing", "stretch_arm", "make_one_wing_bigger", "assign_program_to_wing"])
    if tags & {"courtyard", "void", "central_court", "multi_court"}:
        affordances.extend(["carve_courtyard", "resize_courtyard", "orient_patio", "differentiate_patios"])
    if tags & {"urban_edge", "long_facade", "stepped_edge", "plaza_edge"}:
        affordances.extend(["extend_facade", "align_long_facade_to_street", "edit_named_edge"])
    if tags & {"asymmetric_mass", "dynamic_path", "open_angle"}:
        affordances.extend(["adjust_asymmetry", "change_wing_angle"])
    if building_type in {"U", "O", "C", "E", "S"}:
        affordances.extend(["protect_open_space", "open_more_public_space"])
    return _unique(affordances)


def _site_context_affordances(tags: set[str]) -> list[str]:
    context = ["site_boundary", "setback", "neighboring_buildings"]
    if tags & {"urban_edge", "long_facade", "public_entry", "plaza_edge"}:
        context.extend(["road", "street", "entrance", "bus_stop", "train_station"])
    if tags & {"garden", "park_edge", "protected_open_space", "courtyard"}:
        context.extend(["trees", "park", "green_area", "quiet_zone"])
    if tags & {"daylight", "void", "view_cone", "landscape_orientation"}:
        context.extend(["sunlight", "views", "orientation"])
    return _unique(context)


def _natural_language_triggers(building_type: str, tags: set[str]) -> list[str]:
    triggers = [
        f"generate a {building_type} shape",
        f"genera una variante {building_type}",
        "commercial / residential / mixed-use building",
        "show input parameters",
    ]
    if tags & {"courtyard", "void", "central_court", "multi_court"}:
        triggers.extend([
            "I want a patio",
            "quiero una casa con dos patios",
            "I want one BBQ patio and one calm patio",
            "I want an east-facing patio",
            "open more public space",
        ])
    if tags & {"multi_wing", "distributed_program", "branching_paths"}:
        triggers.extend([
            "make one wing bigger",
            "haz un brazo mas grande",
            "the living room should be on the right wing",
            "separate programs by wing",
        ])
    if tags & {"urban_edge", "long_facade", "plaza_edge"}:
        triggers.extend([
            "make the long facade face the north street",
            "this facade is too narrow",
            "place it close to the road",
        ])
    if tags & {"daylight", "views", "landscape_orientation"}:
        triggers.extend(["improve daylight", "where there is more sunlight", "protect views"])
    if tags & {"public_entry", "public_opening", "plaza"}:
        triggers.extend(["my building will have a lot of visitors every day", "clear entrance"])
    return _unique(triggers)


def _semantic_handles(
    available_wings: list[str],
    void_count: int,
    control_points: list[dict[str, Any]] | None = None,
    editable_edges: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    facades = [f"{wing_id}_facade" for wing_id in available_wings if wing_id != "core"]
    control_points = control_points or []
    editable_edges = editable_edges or []
    return {
        "wings": available_wings,
        "wing_aliases": _available_wing_aliases(available_wings),
        "facades": facades,
        "edges": [f"{wing_id}_edge" for wing_id in available_wings if wing_id != "core"],
        "voids": [
            "central_void" if void_count == 1 else f"void_{index + 1:02d}"
            for index in range(void_count)
        ],
        "control_points": [point["id"] for point in control_points],
        "editable_edges": [edge["id"] for edge in editable_edges],
        "control_point_aliases": {
            point["id"]: point.get("aliases", [])[:12]
            for point in control_points
        },
        "editable_edge_aliases": {
            edge["id"]: edge.get("aliases", [])[:10]
            for edge in editable_edges
        },
    }


def _state_memory_contract() -> dict[str, list[str]]:
    return {
        "preserve_between_steps": [
            "geometry_id",
            "boundary",
            "voids",
            "wing_zones",
            "available_wings",
            "control_points",
            "editable_edges",
            "semantic_profile",
            "parameters",
            "constraint_results",
            "placement_fit_summary",
        ],
        "update_when_modified": [
            "boundary",
            "voids",
            "wing_zones",
            "control_points",
            "editable_edges",
            "height_summary",
            "parameters",
            "semantic_profile",
        ],
        "do_not_regenerate_when_user_says": [
            "keep this option",
            "keep the previous placement",
            "mantener esta opcion",
            "no cambies la forma completa",
        ],
    }


def _suggested_objective_weights(tags: set[str]) -> dict[str, float]:
    weights = {
        "fit_inside_site": 0.24,
        "usable_area": 0.18,
        "circulation": 0.14,
        "accessibility": 0.12,
        "sunlight": 0.10,
        "privacy": 0.08,
        "views": 0.08,
        "vegetation_preservation": 0.06,
    }
    if tags & {"courtyard", "void", "daylight", "central_court"}:
        weights["sunlight"] += 0.05
        weights["privacy"] += 0.04
    if tags & {"public_entry", "public_opening", "urban_edge", "plaza"}:
        weights["accessibility"] += 0.06
    if tags & {"views", "view_cone", "landscape_orientation"}:
        weights["views"] += 0.05
    if tags & {"garden", "park_edge", "protected_open_space"}:
        weights["vegetation_preservation"] += 0.04
    total = sum(weights.values())
    return {key: round(value / total, 3) for key, value in weights.items()}


def _recommended_next_tools(tags: set[str]) -> list[str]:
    tools = ["shape_library_loader", "constraint_checker", "placement_optimizer"]
    if tags & {"courtyard", "void", "central_court", "multi_court"}:
        tools.append("courtyard_or_carve_tool")
    if tags & {"multi_wing", "distributed_program", "long_facade", "stepped_edge"}:
        tools.append("edge_or_wing_editor")
    if tags & {"urban_edge", "public_entry", "views", "daylight", "landscape_orientation"}:
        tools.append("orientation_or_placement_tool")
    return _unique(tools)


def _benchmark_fields() -> list[str]:
    return [
        "prompt",
        "tool_used",
        "success",
        "runtime_seconds",
        "failure_reason",
        "iteration_count",
        "fits_inside_site",
        "outside_area_sqm",
        "setback_violations",
        "tree_conflicts",
    ]


def _unique(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def _centred_edges(widths: list[float]) -> list[float]:
    total = sum(widths)
    edges = [-total / 2.0]
    for width in widths:
        edges.append(edges[-1] + width)
    return edges


def _union_rings(polygons: list[list[tuple[float, float]]]) -> list[list[tuple[float, float]]]:
    edges: set[tuple[tuple[float, float], tuple[float, float]]] = set()
    for polygon in polygons:
        for start, end in zip(polygon, polygon[1:]):
            reverse = (end, start)
            if reverse in edges:
                edges.remove(reverse)
            else:
                edges.add((start, end))

    outgoing: dict[tuple[float, float], list[tuple[float, float]]] = defaultdict(list)
    for start, end in edges:
        outgoing[start].append(end)

    rings: list[list[tuple[float, float]]] = []
    unused = set(edges)
    while unused:
        first = next(iter(unused))
        start, current = first
        ring = [start, current]
        unused.remove(first)
        while current != start:
            candidates = [end for end in outgoing[current] if (current, end) in unused]
            if not candidates:
                raise ValueError("shape grid produced an open boundary")
            next_point = candidates[0]
            unused.remove((current, next_point))
            ring.append(next_point)
            current = next_point
        rings.append(ring)
    return rings


def _close_polygon(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    return points if points and points[0] == points[-1] else points + [points[0]]


def _normalize_ring_start(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Keep vertex IDs stable by using a consistent orientation and start point."""
    closed = _close_polygon(points)
    vertices = closed[:-1]
    if len(vertices) < 3:
        return closed
    if _signed_polygon_area(closed) < 0:
        vertices = list(reversed(vertices))
    start_index = min(
        range(len(vertices)),
        key=lambda index: (round(vertices[index][1], 6), round(vertices[index][0], 6)),
    )
    ordered = vertices[start_index:] + vertices[:start_index]
    return _close_polygon(ordered)


def _signed_polygon_area(points: list[tuple[float, float]]) -> float:
    closed = _close_polygon(points)
    return 0.5 * sum(
        x1 * y2 - x2 * y1
        for (x1, y1), (x2, y2) in zip(closed, closed[1:])
    )


def _scale_polygon(points: list[tuple[float, float]], scale: float) -> list[tuple[float, float]]:
    return [(x * scale, y * scale) for x, y in points]


def polygon_metrics(points: list[tuple[float, float]]) -> dict[str, Any]:
    if len(points) < 4 or points[0] != points[-1]:
        raise ValueError("polygon must be closed and contain at least three vertices")
    signed_area = centroid_x = centroid_y = perimeter = 0.0
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        cross = x1 * y2 - x2 * y1
        signed_area += cross
        centroid_x += (x1 + x2) * cross
        centroid_y += (y1 + y2) * cross
        perimeter += math.dist((x1, y1), (x2, y2))
    signed_area *= 0.5
    area = abs(signed_area)
    if area <= 1e-12:
        raise ValueError("polygon area cannot be zero")
    factor = 1.0 / (6.0 * signed_area)
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return {
        "area": area,
        "perimeter": perimeter,
        "centroid": (centroid_x * factor, centroid_y * factor),
        "bbox_min": (min(xs), min(ys)),
        "bbox_max": (max(xs), max(ys)),
    }


def _weighted_centroid(polygons: list[list[tuple[float, float]]]) -> tuple[float, float]:
    metrics = [polygon_metrics(polygon) for polygon in polygons]
    total = sum(item["area"] for item in metrics)
    return (
        sum(item["centroid"][0] * item["area"] for item in metrics) / total,
        sum(item["centroid"][1] * item["area"] for item in metrics) / total,
    )


def _height_summary(wing_zones: list[dict[str, Any]]) -> dict[str, float]:
    total_area = sum(zone["area_sqm"] for zone in wing_zones)
    heights = [zone["height_m"] for zone in wing_zones]
    return {
        "min_height_m": min(heights),
        "max_height_m": max(heights),
        "area_weighted_average_height_m": sum(
            zone["height_m"] * zone["area_sqm"] for zone in wing_zones
        ) / total_area,
    }


def _json_ready(value: Any) -> Any:
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, list):
        return [_json_ready(item) for item in value]
    if isinstance(value, dict):
        return {key: _json_ready(item) for key, item in value.items()}
    return value


if __name__ == "__main__":
    example = generate_architectural_shape(
        area=1800.0,
        building_type="H",
        wing_parameters={"west": {"height_m": 24.0}, "east": {"height_m": 12.0}},
    )
    print(json.dumps(_json_ready(example), indent=2))
