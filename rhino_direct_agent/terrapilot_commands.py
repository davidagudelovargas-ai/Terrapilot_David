"""Command workflows used by the TerraPilot Rhino command classes."""

from __future__ import annotations

import json

try:
    import Rhino
    import scriptcontext as sc
    import System
except ImportError:
    Rhino = None
    sc = None
    System = None

import terrapilot_backend_client as backend_client
import terrapilot_geometry_drawer as geometry_drawer
import terrapilot_state_manager as state_manager


MOVE_TOLERANCE = 1e-5


def _write(message):
    if Rhino is not None:
        Rhino.RhinoApp.WriteLine(str(message))
    else:
        print(message)


def _client():
    return backend_client.TerraPilotBackendClient(
        state_manager.get_backend_url()
    )


def start():
    try:
        session = state_manager.initialize_session()
        geometry_drawer.ensure_layers()
        health = _client().health()
        connected = bool(health.get("ok"))
        state_manager.set_backend_status(connected)
        _write(
            "TerraPilot started. Backend: {0}".format(
                "CONNECTED" if connected else "OFFLINE"
            )
        )
        return True
    except Exception as error:
        state_manager.set_backend_status(False)
        _write("TerraPilotStart failed: {0}".format(error))
        return False


def prompt(prompt_text=None):
    if Rhino is None:
        raise RuntimeError("TerraPilotPrompt must run inside Rhino.")
    if prompt_text is None:
        prompt_result = Rhino.UI.Dialogs.ShowEditBox(
            "TerraPilot Prompt",
            "Describe a site, building, or follow-up edit:",
            "",
            True,
        )
        if isinstance(prompt_result, tuple):
            accepted, prompt_text = prompt_result
            if not accepted:
                prompt_text = None
        else:
            prompt_text = prompt_result
    if not prompt_text:
        _write("TerraPilotPrompt cancelled.")
        return False
    try:
        state = state_manager.get_design_state()
        response = _client().agent_chat(prompt_text, state)
        updated_state = response.get("state")
        if updated_state is None:
            _write(response.get("message", "Backend returned no design state."))
            return False
        state_manager.set_backend_status(True)
        state_manager.set_design_state(updated_state)
        state_manager.add_history(
            prompt_text,
            response.get("action", ""),
            response.get("message", ""),
        )
        geometry_drawer.draw_design(updated_state, True)
        _write(response.get("message", "TerraPilot design updated."))
        return True
    except Exception as error:
        state_manager.set_backend_status(False)
        _write("TerraPilotPrompt failed: {0}".format(error))
        return False


def _build_grouped_edits(original_positions, moved_positions, moved_records):
    """Return delta edits for moved handles and their edge dependants."""
    updated_positions = dict(original_positions)
    updated_positions.update(moved_positions)
    dependents = {}
    for record in moved_records:
        for dependent in record.get("dependents", []):
            dependents[dependent["id"]] = dependent
    for dependent in dependents.values():
        start = updated_positions.get(dependent["edge_start_id"])
        end = updated_positions.get(dependent["edge_end_id"])
        if start is None or end is None:
            continue
        t = float(dependent["t"])
        updated_positions[dependent["id"]] = (
            start[0] + t * (end[0] - start[0]),
            start[1] + t * (end[1] - start[1]),
        )
    affected = set(moved_positions)
    affected.update(dependents)
    edits = []
    for point_id in sorted(affected):
        original = original_positions.get(point_id)
        updated = updated_positions.get(point_id)
        if original is None or updated is None:
            continue
        dx = updated[0] - original[0]
        dy = updated[1] - original[1]
        if abs(dx) <= MOVE_TOLERANCE and abs(dy) <= MOVE_TOLERANCE:
            continue
        edits.append({
            "target": point_id,
            "move_by_xy": [dx, dy],
        })
    return edits


def sync_points():
    if Rhino is None or sc is None:
        raise RuntimeError("TerraPilotSyncPoints must run inside Rhino.")
    state = state_manager.get_design_state()
    if not state:
        _write("No TerraPilot design exists. Run TerraPilotPrompt first.")
        return False
    records = state_manager.get_control_point_records()
    if not records:
        _write("No TerraPilot control point objects were found.")
        return False
    control_points = (
        (state.get("building") or {}).get("controlPoints")
        or (state.get("backend") or {}).get("control_points")
        or []
    )
    all_positions = {
        point["id"]: (
            float(point["coordinate"][0]),
            float(point["coordinate"][1]),
        )
        for point in control_points
        if point.get("id") and point.get("coordinate")
    }
    moved_positions = {}
    moved_records = []
    moved_count = 0
    for object_id_text, record in records.items():
        try:
            object_id = System.Guid(object_id_text)
        except Exception:
            object_id = object_id_text
        rhino_object = sc.doc.Objects.FindId(object_id)
        if rhino_object is None:
            continue
        geometry = rhino_object.Geometry
        location = geometry.Location
        attributes = rhino_object.Attributes
        original_x = float(attributes.GetUserString("original_x"))
        original_y = float(attributes.GetUserString("original_y"))
        dx = location.X - original_x
        dy = location.Y - original_y
        if abs(dx) <= MOVE_TOLERANCE and abs(dy) <= MOVE_TOLERANCE:
            continue
        moved_count += 1
        target = attributes.GetUserString("backend_control_point_id")
        if not target:
            _write("Skipped a moved point with no backend control point id.")
            continue
        moved_positions[target] = (location.X, location.Y)
        moved_records.append(record)
    edits = _build_grouped_edits(
        all_positions, moved_positions, moved_records
    )
    if not edits:
        _write("No moved TerraPilot control points detected.")
        return False
    try:
        response = _client().edit_control_points(state, edits)
        updated_state = response.get("state")
        if not updated_state:
            raise backend_client.BackendError(
                "Backend edit response contained no DesignState."
            )
        state_manager.set_backend_status(True)
        state_manager.set_design_state(updated_state)
        state_manager.add_history(
            "Rhino direct point sync",
            "edit_control_point",
            "Synced {0} moved handles.".format(moved_count),
        )
        geometry_drawer.draw_design(updated_state, True)
        _write(
            "Synced {0} moved handle(s) and {1} backend control point edit(s).".format(
                moved_count, len(edits)
            )
        )
        return True
    except Exception as error:
        state_manager.set_backend_status(False)
        _write("TerraPilotSyncPoints failed: {0}".format(error))
        return False


def reset():
    try:
        geometry_drawer.delete_generated_geometry()
        state_manager.clear_design(keep_connection=True)
        _write("TerraPilot design and generated Rhino geometry cleared.")
        return True
    except Exception as error:
        _write("TerraPilotReset failed: {0}".format(error))
        return False


def show_state():
    state = state_manager.get_design_state()
    if state is None:
        _write("No TerraPilot DesignState is active.")
        return False
    _write(json.dumps(state, indent=2, sort_keys=True))
    return True
