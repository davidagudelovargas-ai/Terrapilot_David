"""Persistent Rhino-session state for the TerraPilot direct agent."""

from __future__ import annotations

import copy

try:
    import scriptcontext as sc
except ImportError:  # Allows ordinary Python syntax checks outside Rhino.
    sc = None


STICKY_KEY = "TerraPilot.DirectAgent"
DEFAULT_BACKEND_URL = "http://127.0.0.1:8000"


def _default_session():
    return {
        "backend_url": DEFAULT_BACKEND_URL,
        "backend_connected": False,
        "design_state": None,
        "object_ids": {
            "site": [],
            "footprint": [],
            "massing": [],
            "voids": [],
            "control_points": [],
            "metrics": [],
            "debug": [],
        },
        "control_point_records": {},
        "command_history": [],
    }


def get_session():
    if sc is None:
        raise RuntimeError("TerraPilot state requires Rhino scriptcontext.")
    if STICKY_KEY not in sc.sticky:
        sc.sticky[STICKY_KEY] = _default_session()
    return sc.sticky[STICKY_KEY]


def initialize_session(backend_url=None):
    session = get_session()
    if backend_url:
        session["backend_url"] = backend_url.rstrip("/")
    return session


def get_design_state():
    return get_session().get("design_state")


def set_design_state(state):
    get_session()["design_state"] = copy.deepcopy(state)


def get_backend_url():
    return get_session().get("backend_url", DEFAULT_BACKEND_URL)


def set_backend_status(connected):
    get_session()["backend_connected"] = bool(connected)


def add_history(command, action="", message=""):
    get_session()["command_history"].append({
        "command": command,
        "action": action,
        "message": message,
    })


def set_object_ids(category, object_ids):
    get_session()["object_ids"][category] = list(object_ids)


def get_all_object_ids():
    object_ids = []
    for ids in get_session()["object_ids"].values():
        object_ids.extend(ids)
    return object_ids


def clear_object_ids():
    session = get_session()
    for category in session["object_ids"]:
        session["object_ids"][category] = []
    session["control_point_records"] = {}


def set_control_point_records(records):
    get_session()["control_point_records"] = records


def get_control_point_records():
    return get_session().get("control_point_records", {})


def clear_design(keep_connection=True):
    session = get_session()
    backend_url = session.get("backend_url", DEFAULT_BACKEND_URL)
    backend_connected = session.get("backend_connected", False)
    replacement = _default_session()
    if keep_connection:
        replacement["backend_url"] = backend_url
        replacement["backend_connected"] = backend_connected
    sc.sticky[STICKY_KEY] = replacement
    return replacement
