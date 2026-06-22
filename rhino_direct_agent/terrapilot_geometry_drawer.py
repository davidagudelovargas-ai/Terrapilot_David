"""RhinoCommon drawing and editable-handle utilities."""

from __future__ import annotations

import json
import math

try:
    import Rhino
    import scriptcontext as sc
    from System.Drawing import Color
except ImportError:  # Allows ordinary Python syntax checks outside Rhino.
    Rhino = None
    sc = None
    Color = None

import terrapilot_state_manager as state_manager


LAYER_SPECS = {
    "Site": (116, 145, 109),
    "Building_Footprint": (211, 91, 48),
    "Building_Massing": (224, 191, 169),
    "Courtyard_Voids": (92, 117, 130),
    "Control_Points": (220, 76, 43),
    "Metrics": (47, 58, 67),
    "Debug": (151, 94, 165),
}
STRAIGHT_MIN = 170.0
STRAIGHT_MAX = 190.0
MATCH_TOLERANCE = 1e-4


def _require_rhino():
    if Rhino is None or sc is None:
        raise RuntimeError("This module must run inside Rhino 8.")


def ensure_layers():
    _require_rhino()
    doc = sc.doc
    try:
        root_index = doc.Layers.FindByFullPath("TerraPilot", -1)
    except TypeError:
        root_index = doc.Layers.FindByFullPath("TerraPilot")
    if root_index < 0:
        root = Rhino.DocObjects.Layer()
        root.Name = "TerraPilot"
        root.Color = Color.FromArgb(80, 80, 80)
        root_index = doc.Layers.Add(root)
    result = {}
    for name, rgb in LAYER_SPECS.items():
        full_path = "TerraPilot::{0}".format(name)
        try:
            index = doc.Layers.FindByFullPath(full_path, -1)
        except TypeError:
            index = doc.Layers.FindByFullPath(full_path)
        if index < 0:
            layer = Rhino.DocObjects.Layer()
            layer.Name = name
            layer.ParentLayerId = doc.Layers[root_index].Id
            layer.Color = Color.FromArgb(*rgb)
            index = doc.Layers.Add(layer)
        result[name] = index
    return result


def _attributes(layer_index, name=None):
    attributes = Rhino.DocObjects.ObjectAttributes()
    attributes.LayerIndex = layer_index
    if name:
        attributes.Name = name
    attributes.SetUserString("terrapilot_managed", "true")
    return attributes


def delete_generated_geometry():
    _require_rhino()
    for object_id in state_manager.get_all_object_ids():
        try:
            sc.doc.Objects.Delete(object_id, True)
        except Exception:
            pass
    state_manager.clear_object_ids()
    sc.doc.Views.Redraw()


def _xy(point):
    if isinstance(point, dict):
        return float(point["x"]), float(point["y"])
    return float(point[0]), float(point[1])


def _open_ring(raw_points):
    points = [_xy(point) for point in raw_points]
    if len(points) > 1 and _distance(points[0], points[-1]) <= 1e-8:
        points.pop()
    return points


def _closed_polyline(raw_points):
    points = [
        Rhino.Geometry.Point3d(x, y, 0.0)
        for x, y in _open_ring(raw_points)
    ]
    if len(points) < 3:
        return None
    points.append(points[0])
    return Rhino.Geometry.PolylineCurve(points)


def _distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _angle(previous, current, following):
    ax, ay = previous[0] - current[0], previous[1] - current[1]
    bx, by = following[0] - current[0], following[1] - current[1]
    length_a = math.hypot(ax, ay)
    length_b = math.hypot(bx, by)
    if length_a < 1e-9 or length_b < 1e-9:
        return 180.0
    cosine = max(
        -1.0,
        min(1.0, (ax * bx + ay * by) / (length_a * length_b)),
    )
    return math.degrees(math.acos(cosine))


def _corner_indexes(points):
    return [
        index
        for index in range(len(points))
        if not STRAIGHT_MIN
        <= _angle(
            points[index - 1],
            points[index],
            points[(index + 1) % len(points)],
        )
        <= STRAIGHT_MAX
    ]


def _cyclic_indexes(start, end, length):
    indexes = []
    current = start
    while True:
        current = (current + 1) % length
        if current == end:
            return indexes
        indexes.append(current)
        if len(indexes) > length:
            return []


def _edge_parameter(point, start, end):
    dx, dy = end[0] - start[0], end[1] - start[1]
    denominator = dx * dx + dy * dy
    if denominator < 1e-10:
        return 0.0
    return (
        (point[0] - start[0]) * dx + (point[1] - start[1]) * dy
    ) / denominator


def _control_points(state):
    building = state.get("building") or {}
    backend = state.get("backend") or {}
    return building.get("controlPoints") or backend.get("control_points") or []


def _ring_controls(control_points, ring_kind, ring_index=0):
    controls = [
        point for point in control_points
        if point.get("ring_kind") == ring_kind
    ]
    if ring_kind == "outer":
        return controls
    token = "void{0:02d}".format(ring_index + 1)
    exact = [
        point for point in controls
        if token in str(point.get("id", "")).lower()
    ]
    return exact or controls


def _nearest_control(point, controls):
    if not controls:
        return None
    return min(
        controls,
        key=lambda control: _distance(
            point,
            _xy(control.get("coordinate", [0, 0])),
        ),
    )


def _ring_handles(raw_ring, controls, ring_kind):
    ring = _open_ring(raw_ring)
    matched = [_nearest_control(point, controls) for point in ring]
    safe = (
        len(ring) == len(controls)
        and all(matched)
        and len({point["id"] for point in matched}) == len(ring)
        and all(
            _distance(ring[index], _xy(matched[index]["coordinate"]))
            <= MATCH_TOLERANCE
            for index in range(len(ring))
        )
    )
    corners = _corner_indexes(ring)
    if not safe or len(corners) < 3:
        return [
            {
                "id": (matched[index] or {}).get(
                    "id", "local_{0}_{1}".format(ring_kind, index + 1)
                ),
                "label": "V{0}".format(index + 1),
                "position": ring[index],
                "dependents": [],
            }
            for index in range(len(ring))
        ]
    dependencies = {index: [] for index in corners}
    for position, start_index in enumerate(corners):
        end_index = corners[(position + 1) % len(corners)]
        start = ring[start_index]
        end = ring[end_index]
        for hidden_index in _cyclic_indexes(
            start_index, end_index, len(ring)
        ):
            hidden = ring[hidden_index]
            t = _edge_parameter(hidden, start, end)
            projected = (
                start[0] + t * (end[0] - start[0]),
                start[1] + t * (end[1] - start[1]),
            )
            if not (-1e-6 <= t <= 1.0 + 1e-6) or (
                _distance(hidden, projected) > MATCH_TOLERANCE
            ):
                return [
                    {
                        "id": matched[index]["id"],
                        "label": "V{0}".format(index + 1),
                        "position": ring[index],
                        "dependents": [],
                    }
                    for index in range(len(ring))
                ]
            dependent = {
                "id": matched[hidden_index]["id"],
                "edge_start_id": matched[start_index]["id"],
                "edge_end_id": matched[end_index]["id"],
                "t": t,
            }
            dependencies[start_index].append(dependent)
            dependencies[end_index].append(dependent)
    return [
        {
            "id": matched[index]["id"],
            "label": "V{0}".format(label_index + 1),
            "position": ring[index],
            "dependents": dependencies[index],
        }
        for label_index, index in enumerate(corners)
    ]


def build_edit_handles(state):
    controls = _control_points(state)
    building = state.get("building") or {}
    mode = (state.get("ui") or {}).get("control_handle_mode", "corner")
    if mode == "full":
        return [
            {
                "id": point["id"],
                "label": "V{0}".format(index + 1),
                "position": _xy(point["coordinate"]),
                "dependents": [],
            }
            for index, point in enumerate(controls)
        ]
    outer = _ring_handles(
        building.get("boundary") or building.get("footprint") or [],
        _ring_controls(controls, "outer"),
        "outer",
    )
    void_handles = []
    for ring_index, void in enumerate(building.get("voids") or []):
        void_handles.extend(
            _ring_handles(
                void,
                _ring_controls(controls, "void", ring_index),
                "void",
            )
        )
    return outer + void_handles


def _add_curve(curve, layer_index, name):
    if curve is None:
        return None
    return sc.doc.Objects.AddCurve(curve, _attributes(layer_index, name))


def _draw_site(state, layers):
    site = state.get("site") or {}
    curve = _closed_polyline(site.get("polygon") or site.get("boundary") or [])
    object_id = _add_curve(curve, layers["Site"], "TerraPilot Site")
    return [object_id] if object_id else []


def _draw_building(state, layers):
    building = state.get("building") or {}
    boundary = building.get("boundary") or building.get("footprint") or []
    curve = _closed_polyline(boundary)
    footprint_ids = []
    massing_ids = []
    object_id = _add_curve(
        curve, layers["Building_Footprint"], "TerraPilot Footprint"
    )
    if object_id:
        footprint_ids.append(object_id)
    height = float(building.get("height_m") or 0)
    if height <= 0:
        height = (
            float(building.get("floors", 1))
            * float(building.get("floorHeight", 3.3))
            + float(building.get("roofHeight", 0))
        )
    if curve and height > 0:
        extrusion = Rhino.Geometry.Extrusion.Create(curve, height, True)
        if extrusion:
            attributes = _attributes(
                layers["Building_Massing"], "TerraPilot Massing"
            )
            massing_id = sc.doc.Objects.AddExtrusion(extrusion, attributes)
            if massing_id:
                massing_ids.append(massing_id)
    return footprint_ids, massing_ids


def _draw_voids(state, layers):
    ids = []
    for index, void in enumerate((state.get("building") or {}).get("voids") or []):
        object_id = _add_curve(
            _closed_polyline(void),
            layers["Courtyard_Voids"],
            "TerraPilot Void {0}".format(index + 1),
        )
        if object_id:
            ids.append(object_id)
    return ids


def _draw_control_points(state, layers):
    object_ids = []
    records = {}
    for handle in build_edit_handles(state):
        x, y = handle["position"]
        attributes = _attributes(
            layers["Control_Points"], handle["label"]
        )
        attributes.SetUserString("terrapilot_type", "control_point")
        attributes.SetUserString("backend_control_point_id", handle["id"])
        attributes.SetUserString("label", handle["label"])
        attributes.SetUserString("original_x", repr(x))
        attributes.SetUserString("original_y", repr(y))
        attributes.SetUserString("original_z", "0.0")
        attributes.SetUserString(
            "hidden_dependents", json.dumps(handle.get("dependents", []))
        )
        object_id = sc.doc.Objects.AddPoint(
            Rhino.Geometry.Point3d(x, y, 0.0), attributes
        )
        if object_id:
            object_ids.append(object_id)
            records[str(object_id)] = handle
    state_manager.set_control_point_records(records)
    return object_ids


def _metrics_text(state, connected):
    metrics = state.get("metrics") or {}
    building = state.get("building") or {}
    ui = state.get("ui") or {}
    return "\n".join([
        "TerraPilot",
        "Site area: {0:.1f} sqm".format(metrics.get("siteArea", 0)),
        "Footprint: {0:.1f} sqm".format(metrics.get("footprintArea", 0)),
        "GFA: {0:.1f} sqm".format(metrics.get("gfa", 0)),
        "FSR: {0:.2f}".format(metrics.get("fsr", 0)),
        "Coverage: {0:.1%}".format(metrics.get("siteCoverage", 0)),
        "Open space: {0:.1f} sqm".format(metrics.get("openSpace", 0)),
        "Floors: {0}".format(building.get("floors", 0)),
        "Height: {0:.1f} m".format(metrics.get("height", 0)),
        "Handles: {0}".format(ui.get("control_handle_mode", "corner")),
        "Backend: {0}".format("CONNECTED" if connected else "OFFLINE"),
    ])


def _draw_metrics(state, layers, connected):
    site = state.get("site") or {}
    width = float(site.get("width", 20))
    depth = float(site.get("depth", 20))
    plane = Rhino.Geometry.Plane.WorldXY
    plane.Origin = Rhino.Geometry.Point3d(
        -width / 2, depth / 2 + max(2.0, depth * 0.08), 0.0
    )
    text = Rhino.Geometry.TextEntity()
    text.Plane = plane
    try:
        text.PlainText = _metrics_text(state, connected)
    except AttributeError:
        text.Text = _metrics_text(state, connected)
    text.TextHeight = max(0.35, min(width, depth) * 0.025)
    object_id = sc.doc.Objects.AddText(
        text, _attributes(layers["Metrics"], "TerraPilot Metrics")
    )
    return [object_id] if object_id else []


def draw_design(state, backend_connected=False):
    _require_rhino()
    delete_generated_geometry()
    layers = ensure_layers()
    state_manager.set_object_ids("site", _draw_site(state, layers))
    footprint_ids, massing_ids = _draw_building(state, layers)
    state_manager.set_object_ids("footprint", footprint_ids)
    state_manager.set_object_ids("massing", massing_ids)
    state_manager.set_object_ids("voids", _draw_voids(state, layers))
    state_manager.set_object_ids(
        "control_points", _draw_control_points(state, layers)
    )
    state_manager.set_object_ids(
        "metrics", _draw_metrics(state, layers, backend_connected)
    )
    sc.doc.Views.Redraw()
