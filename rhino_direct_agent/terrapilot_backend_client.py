"""HTTP client for the TerraPilot FastAPI backend."""

from __future__ import annotations

import json
import urllib.error
import urllib.request


class BackendError(RuntimeError):
    pass


class TerraPilotBackendClient:
    def __init__(self, base_url="http://127.0.0.1:8000", timeout=12):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(self, method, path, payload=None):
        data = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
                return json.loads(body) if body else {}
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            raise BackendError(
                "Backend returned HTTP {0}: {1}".format(error.code, detail)
            )
        except urllib.error.URLError as error:
            raise BackendError("Cannot reach TerraPilot backend: {0}".format(error))
        except (ValueError, json.JSONDecodeError) as error:
            raise BackendError("Backend returned invalid JSON: {0}".format(error))

    def health(self):
        return self._request("GET", "/api/health")

    def agent_chat(self, prompt, state):
        return self._request(
            "POST",
            "/api/agent/chat",
            {"prompt": prompt, "state": state},
        )

    def edit_control_points(self, design_state, edits):
        backend = design_state.get("backend") or {}
        building = design_state.get("building") or {}
        site = design_state.get("site") or {}
        payload = {
            "area": backend.get("area"),
            "building_type": backend.get(
                "building_type", building.get("buildingType", "I")
            ),
            "building_depth": backend.get("building_depth", 15),
            "shape_ratio": backend.get("shape_ratio", 0.66),
            "height_m": backend.get(
                "height_m", building.get("height_m", 9)
            ),
            "floors": backend.get("floors", building.get("floors", 2)),
            "location_xy": backend.get(
                "location_xy", building.get("location_xy", [0, 0])
            ),
            "rotation_degrees": backend.get(
                "rotation_degrees",
                building.get("rotation_degrees", 0),
            ),
            "wing_parameters": backend.get("wing_parameters", {}),
            "site_area": site.get("area"),
            "style": building.get("style", "Contemporary"),
            "roof_type": building.get("roofType", "flat"),
            "control_point_edits": list(
                backend.get("control_point_edits", [])
            ) + list(edits),
        }
        if not payload["area"]:
            raise BackendError("Current DesignState has no backend area parameter.")
        return self._request(
            "POST", "/api/shape/edit-control-point", payload
        )
