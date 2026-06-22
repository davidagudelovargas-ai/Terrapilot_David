from __future__ import annotations

import json
import os
from typing import Any, Callable, Mapping
from urllib import request as urllib_request

try:
    from .env_config import load_project_env
except ImportError:
    from env_config import load_project_env


UrlOpen = Callable[..., Any]

ALLOWED_OPERATIONS = {
    "adjust_footprint_preserve_gfa",
    "shape_selection",
    "shape_reselection",
    "resize_wing",
    "area_adjustment",
    "orientation_alignment",
    "courtyard_creation",
    "courtyard_orientation",
    "extend_facade",
    "evaluate_candidate_shapes",
    "evaluate_site_fit_before_commit",
    "assign_program_to_wing",
    "place_access_point",
    "prioritize_directional_views",
    "reselect_shape_with_constraints",
    "set_building_program",
    "set_height_category",
}

ALLOWED_MODES = {"generate", "modify", "follow_up", "evaluate"}


class LlmConfigError(RuntimeError):
    pass


class LlmSemanticError(RuntimeError):
    pass


def llm_provider_enabled(env: Mapping[str, str] | None = None) -> bool:
    source = env or os.environ
    provider = _clean(source.get("LLM_PROVIDER", "")).lower()
    return bool(provider and provider not in {"none", "false", "off", "0"})


def request_semantic_frame(
    prompt: str,
    current: dict[str, Any] | None,
    *,
    env: Mapping[str, str] | None = None,
    urlopen: UrlOpen = urllib_request.urlopen,
    timeout: int = 20,
) -> dict[str, Any]:
    source = _resolve_env(env)
    provider = _clean(source.get("LLM_PROVIDER", "")).lower()
    if provider != "cloudflare":
        raise LlmConfigError(f"Unsupported LLM_PROVIDER '{provider or '<missing>'}'. Expected 'cloudflare'.")

    account_id = _clean(source.get("CF_ACCOUNT_ID", ""))
    api_token = _clean(source.get("CF_API_TOKEN", ""))
    model = _clean(source.get("CF_MODEL", ""))
    missing = [
        name
        for name, value in (
            ("CF_ACCOUNT_ID", account_id),
            ("CF_API_TOKEN", api_token),
            ("CF_MODEL", model),
        )
        if not value
    ]
    if missing:
        raise LlmConfigError("Missing Cloudflare LLM configuration: " + ", ".join(missing))

    last_error = ""
    for attempt in range(2):
        raw_text = _call_cloudflare(
            prompt=prompt,
            current=current,
            account_id=account_id,
            api_token=api_token,
            model=model,
            urlopen=urlopen,
            timeout=timeout,
            validation_error=last_error,
        )
        try:
            parsed = _extract_json_object(raw_text)
            return _normalize_frame(parsed, provider=provider, model=model, retry_count=attempt)
        except (json.JSONDecodeError, LlmSemanticError, TypeError, ValueError) as error:
            last_error = str(error)
            if attempt == 1:
                raise LlmSemanticError(f"Cloudflare LLM did not return a valid semantic frame: {last_error}") from error

    raise LlmSemanticError("Cloudflare LLM did not return a valid semantic frame.")


def _resolve_env(env: Mapping[str, str] | None) -> Mapping[str, str]:
    if env is not None:
        return env
    load_project_env()
    return os.environ


def _clean(value: str | None) -> str:
    return (value or "").strip().strip('"').strip("'")


def _call_cloudflare(
    *,
    prompt: str,
    current: dict[str, Any] | None,
    account_id: str,
    api_token: str,
    model: str,
    urlopen: UrlOpen,
    timeout: int,
    validation_error: str = "",
) -> str:
    model_path = model.lstrip("/")
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model_path}"
    payload = {
        "messages": [
            {"role": "system", "content": _system_prompt(validation_error)},
            {"role": "user", "content": json.dumps({
                "prompt": prompt,
                "current_state": _state_summary(current),
            })},
        ],
        "temperature": 0.1,
        "max_tokens": 1400,
    }
    request = urllib_request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except Exception as error:
        raise LlmSemanticError(f"Cloudflare LLM request failed: {error}") from error

    data = json.loads(body)
    if data.get("success") is False:
        errors = data.get("errors") or data.get("messages") or data
        raise LlmSemanticError(f"Cloudflare LLM returned an error: {errors}")
    return _extract_response_text(data)


def _system_prompt(validation_error: str = "") -> str:
    retry_note = f"\nPrevious output was invalid: {validation_error}\nReturn corrected JSON only." if validation_error else ""
    return (
        "You are TerraPilot's semantic design planner. Convert architectural instructions into JSON only. "
        "Do not invent coordinates or raw polygons. Choose safe operations from this whitelist: "
        + ", ".join(sorted(ALLOWED_OPERATIONS))
        + ". Required JSON keys: mode, design_goals, references, constraints, avoid, candidate_shapes, "
        "selected_operations, evaluation_criteria. "
        "Use north=positive Y and east=positive X. Preserve site, floors, style, and height unless the user asks otherwise. "
        "For open design goals like daylight/access/flexibility, rank candidate_shapes and choose selected_operations. "
        "Every selected operation must include a type field. Return one JSON object only."
        + retry_note
    )


def _state_summary(current: dict[str, Any] | None) -> dict[str, Any]:
    current = current or {}
    site = current.get("site", {}) if isinstance(current.get("site", {}), dict) else {}
    building = current.get("building", {}) if isinstance(current.get("building", {}), dict) else {}
    backend = current.get("backend", {}) if isinstance(current.get("backend", {}), dict) else {}
    metrics = current.get("metrics", {}) if isinstance(current.get("metrics", {}), dict) else {}
    return {
        "site": {
            "width": site.get("width") or current.get("siteWidth"),
            "depth": site.get("depth") or current.get("siteDepth"),
            "area": site.get("area") or metrics.get("siteArea"),
            "shape": site.get("shape") or current.get("siteShape"),
        },
        "building": {
            "shape": building.get("buildingType") or current.get("buildingType") or backend.get("building_type"),
            "floors": building.get("floors") or current.get("floors") or backend.get("floors"),
            "style": building.get("style") or current.get("buildingStyle"),
            "height_m": building.get("height_m") or metrics.get("height") or backend.get("height_m"),
        },
        "metrics": {
            "footprint_area": metrics.get("footprintArea"),
            "gfa": metrics.get("gfa"),
            "site_coverage": metrics.get("siteCoverage"),
            "open_space": metrics.get("openSpace"),
        },
        "semantic_memory": backend.get("semantic_memory", {}),
    }


def _extract_response_text(data: dict[str, Any]) -> str:
    result = data.get("result")
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        for key in ("response", "text", "output"):
            value = result.get(key)
            if isinstance(value, str):
                return value
        choices = result.get("choices")
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                message = first.get("message")
                if isinstance(message, dict) and isinstance(message.get("content"), str):
                    return message["content"]
                if isinstance(first.get("text"), str):
                    return first["text"]
    raise LlmSemanticError("Cloudflare response did not include text output.")


def _extract_json_object(text: str) -> dict[str, Any]:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        if stripped.lower().startswith("json"):
            stripped = stripped[4:].strip()
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise
        parsed = json.loads(stripped[start: end + 1])
    if not isinstance(parsed, dict):
        raise LlmSemanticError("Semantic frame must be a JSON object.")
    return parsed


def _normalize_frame(frame: dict[str, Any], *, provider: str, model: str, retry_count: int) -> dict[str, Any]:
    mode = str(frame.get("mode") or "modify")
    if mode not in ALLOWED_MODES:
        mode = "modify"

    operations = _list_of_dicts(frame.get("selected_operations"))
    operations = [operation for operation in operations if operation.get("type") in ALLOWED_OPERATIONS]
    if not operations:
        raise LlmSemanticError("Semantic frame must include at least one allowed selected operation.")

    normalized = {
        "mode": mode,
        "design_goals": _list_of_strings(frame.get("design_goals")),
        "references": frame.get("references") if isinstance(frame.get("references"), dict) else {},
        "constraints": _constraints(frame.get("constraints")),
        "avoid": _list_of_strings(frame.get("avoid")),
        "candidate_shapes": _list_of_dicts(frame.get("candidate_shapes")),
        "selected_operations": operations,
        "operations": operations,
        "evaluation_criteria": _list_of_strings(frame.get("evaluation_criteria")),
        "llm_trace": {
            "provider": provider,
            "model": model,
            "called": True,
            "valid_json": True,
            "retry_count": retry_count,
        },
    }
    return normalized


def _constraints(value: Any) -> dict[str, Any]:
    constraints = value if isinstance(value, dict) else {}
    return {
        "preserve_site": constraints.get("preserve_site", True),
        "preserve_floors": constraints.get("preserve_floors", True),
        "preserve_style": constraints.get("preserve_style", True),
        "preserve_height_metadata": constraints.get("preserve_height_metadata", True),
        "preserve_placement": constraints.get("preserve_placement", False),
        "preserve_shape_logic": constraints.get("preserve_shape_logic", False),
    }


def _list_of_strings(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if isinstance(item, (str, int, float))]


def _list_of_dicts(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]
