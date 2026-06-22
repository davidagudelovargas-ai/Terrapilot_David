from __future__ import annotations

import copy
import math
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

try:
    from .metrics import calculate_metrics, metric_delta, polygon_area, polygon_perimeter
    from .parser import parse_prompt
    from .schema import (
        BackendState,
        BuildingState,
        ConstraintState,
        FrontendDesignState,
        HistoryEntry,
        Point2D,
        ReasoningState,
        ShapeGenerateRequest,
        SiteState,
        UiState,
    )
    from .site_checker import check_site_fit
    from .tools import shape_library_loader
except ImportError:
    from metrics import calculate_metrics, metric_delta, polygon_area, polygon_perimeter
    from parser import parse_prompt
    from schema import (
        BackendState,
        BuildingState,
        ConstraintState,
        FrontendDesignState,
        HistoryEntry,
        Point2D,
        ReasoningState,
        ShapeGenerateRequest,
        SiteState,
        UiState,
    )
    from site_checker import check_site_fit
    from tools import shape_library_loader


def run_shape_loader(
    request: ShapeGenerateRequest,
    control_point_edits: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return shape_library_loader(
        area=request.area,
        building_type=request.building_type,
        building_depth=request.building_depth,
        shape_ratio=request.shape_ratio,
        height_m=request.height_m,
        wing_parameters=request.wing_parameters,
        location_xy=request.location_xy,
        rotation_degrees=request.rotation_degrees,
        control_point_edits=control_point_edits or [],
    )


def _raw_boundary_bounds(result: dict[str, Any]) -> tuple[float, float, float, float]:
    points = result["data"]["boundary"]
    xs = [float(point[0]) for point in points]
    ys = [float(point[1]) for point in points]
    return min(xs), max(xs), min(ys), max(ys)


def _site_bounds(site: SiteState) -> tuple[float, float, float, float]:
    points = site.boundary or site.polygon
    xs = [point.x for point in points]
    ys = [point.y for point in points]
    return min(xs), max(xs), min(ys), max(ys)


def _run_shape_loader_fitted(
    request: ShapeGenerateRequest,
    site: SiteState | None,
    control_point_edits: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    result = run_shape_loader(request, control_point_edits)
    if site is None or not (site.boundary or site.polygon):
        return result

    site_min_x, site_max_x, site_min_y, site_max_y = _site_bounds(site)
    site_width = max(site_max_x - site_min_x, 0.001)
    site_depth = max(site_max_y - site_min_y, 0.001)
    for _ in range(5):
        min_x, max_x, min_y, max_y = _raw_boundary_bounds(result)
        width = max(max_x - min_x, 0.001)
        depth = max(max_y - min_y, 0.001)
        if width <= site_width and depth <= site_depth:
            return result
        fit_scale = min(site_width / width, site_depth / depth) * 0.96
        if fit_scale <= 0 or fit_scale >= 1:
            return result
        request.area *= fit_scale * fit_scale
        result = run_shape_loader(request, control_point_edits)
    return result


def _points(raw: list[list[float]]) -> list[Point2D]:
    points = [Point2D(x=float(point[0]), y=float(point[1])) for point in raw]
    if len(points) > 1 and points[0] == points[-1]:
        points.pop()
    return points


def _rectangle(width: float, depth: float) -> list[Point2D]:
    return [
        Point2D(x=-width / 2, y=-depth / 2),
        Point2D(x=width / 2, y=-depth / 2),
        Point2D(x=width / 2, y=depth / 2),
        Point2D(x=-width / 2, y=depth / 2),
    ]


def _l_site(width: float, depth: float) -> list[Point2D]:
    return [
        Point2D(x=-width / 2, y=-depth / 2),
        Point2D(x=width / 2, y=-depth / 2),
        Point2D(x=width / 2, y=0),
        Point2D(x=0, y=0),
        Point2D(x=0, y=depth / 2),
        Point2D(x=-width / 2, y=depth / 2),
    ]


def _site_from_dimensions(
    width: float,
    depth: float,
    shape_type: str = "rectangle",
) -> SiteState:
    polygon = _l_site(width, depth) if shape_type == "l-shape" else _rectangle(width, depth)
    raw = [[point.x, point.y] for point in polygon]
    return SiteState(
        area=polygon_area(raw),
        width=width,
        depth=depth,
        shape=shape_type,
        shape_type=shape_type,
        boundary=polygon,
        polygon=polygon,
    )


def _site_from_geojson(site_geojson: dict[str, Any] | None) -> SiteState:
    if not site_geojson:
        raise ValueError("Draw a site boundary first.")
    geometry = site_geojson.get("geometry", site_geojson)
    if geometry.get("type") != "Polygon":
        raise ValueError("Draw a site boundary first. The site must be a closed polygon.")
    rings = geometry.get("coordinates") or []
    if not rings or len(rings[0]) < 4:
        raise ValueError("Draw a site boundary first. The polygon needs at least three corners.")

    raw_points = [(float(point[0]), float(point[1])) for point in rings[0]]
    if raw_points[0] != raw_points[-1]:
        raw_points.append(raw_points[0])
    unique_points = raw_points[:-1]
    center_lng = sum(point[0] for point in unique_points) / len(unique_points)
    center_lat = sum(point[1] for point in unique_points) / len(unique_points)
    meters_per_degree_lat = 111_320.0
    meters_per_degree_lng = meters_per_degree_lat * math.cos(math.radians(center_lat))
    polygon = [
        Point2D(
            x=(lng - center_lng) * meters_per_degree_lng,
            y=(lat - center_lat) * meters_per_degree_lat,
        )
        for lng, lat in unique_points
    ]
    raw = [[point.x, point.y] for point in polygon]
    area = polygon_area(raw)
    if area <= 0:
        raise ValueError("Draw a site boundary first. The polygon area is too small.")
    xs = [point.x for point in polygon]
    ys = [point.y for point in polygon]
    return SiteState(
        area=area,
        width=max(xs) - min(xs),
        depth=max(ys) - min(ys),
        shape="drawn",
        shape_type="drawn",
        boundary=polygon,
        polygon=polygon,
    )


def _scenario_score(state: FrontendDesignState, strategy: str) -> float:
    coverage = state.metrics.siteCoverage
    open_space_ratio = state.metrics.openSpace / max(state.metrics.siteArea, 1.0)
    compactness = state.metrics.footprintArea / max(state.metrics.perimeter, 1.0)
    scores = {
        "balanced": 0.72 + (1 - abs(coverage - 0.34)) * 0.18,
        "open_space": 0.68 + min(open_space_ratio, 0.72) * 0.28,
        "compact": 0.70 + min(compactness / 9.0, 0.25),
    }
    return round(max(0.0, min(1.0, scores.get(strategy, 0.72))), 3)


def scenario_from_agent_result(
    result: dict[str, Any],
    *,
    scenario_id: str,
    name: str,
    strategy: str,
    status: str,
    parent_scenario_id: str | None = None,
) -> dict[str, Any]:
    state = result["state"]
    pending_autofit = (
        (state.get("backend") or {})
        .get("semantic_memory", {})
        .get("pending_autofit")
    )
    if parent_scenario_id and isinstance(pending_autofit, dict) and pending_autofit.get("candidate_state"):
        state = pending_autofit["candidate_state"]
    score = float(
        ((state.get("reasoning") or {}).get("evaluation") or {}).get("overall_score")
        or 0.72
    )
    scenario = {
        "scenario_id": scenario_id,
        "name": name,
        "strategy": strategy,
        "state": state,
        "metrics": state["metrics"],
        "score": round(max(0.0, min(1.0, score)), 3),
        "reasoning": result.get("reasoning") or result.get("message", ""),
        "status": status,
    }
    if parent_scenario_id:
        scenario["parent_scenario_id"] = parent_scenario_id
        scenario["iteration_index"] = state["iteration"]
        scenario["derived_state"] = state
    return scenario


class AgentGraphState(TypedDict, total=False):
    mode: Literal["scenarios", "semantic"]
    prompt: str
    current_state: dict[str, Any] | None
    site: SiteState | None
    site_geojson: dict[str, Any] | None
    geo_context: dict[str, Any]
    intent: dict[str, Any]
    reason_source: str
    command_type: str
    action: str
    before: dict[str, float]
    existing_state: FrontendDesignState | None
    plan: list[dict[str, Any]]
    candidates: list[dict[str, Any]]
    evaluations: list[dict[str, Any]]
    iteration: int
    max_iterations: int
    selected_candidate: dict[str, Any] | None
    final_route: str
    response: dict[str, Any]
    graph_trace: list[str]


def _with_graph_trace(state: AgentGraphState, node_name: str) -> list[str]:
    return [*state.get("graph_trace", []), node_name]


def _plain_prompt(prompt: str) -> str:
    return prompt.lower()


def _prompt_has_courtyard(prompt: str) -> bool:
    text = _plain_prompt(prompt)
    return any(term in text for term in ("courtyard", "patio", "void", "internal court", "protected open"))


def _prompt_avoids_courtyard(prompt: str) -> bool:
    text = _plain_prompt(prompt)
    return any(term in text for term in ("no courtyard", "sin patio", "without courtyard", "without patio"))


def _prompt_is_linear(prompt: str) -> bool:
    text = _plain_prompt(prompt)
    return any(term in text for term in ("linear", "bar", "barra"))


def _reason_source_from_intent(intent: dict[str, Any]) -> str:
    trace = ((intent.get("semantic_frame") or {}).get("llm_trace") or {})
    return "llm" if trace.get("called") else "fallback"


def _scenario_shapes_for_prompt(prompt: str, iteration: int) -> list[str]:
    if _prompt_is_linear(prompt) and _prompt_avoids_courtyard(prompt):
        return ["I", "T", "L"]
    if _prompt_has_courtyard(prompt):
        return ["O", "U", "S"] if iteration > 1 else ["H", "L", "T"]
    if any(term in _plain_prompt(prompt) for term in ("open space", "daylight", "patio", "luz")):
        return ["O", "U", "L"]
    if any(term in _plain_prompt(prompt) for term in ("compact", "compacto", "compacta")):
        return ["L", "T", "I"]
    return ["H", "O", "L"]


def _scenario_candidate_request(
    *,
    site: SiteState,
    prompt: str,
    shape: str,
    strategy: str,
) -> ShapeGenerateRequest:
    coverage_by_strategy = {
        "balanced": 0.34,
        "open_space": 0.30,
        "compact": 0.26,
    }
    if shape == "I":
        shape_ratio = 0.74
    elif shape in {"T", "L"}:
        shape_ratio = 0.58
    else:
        shape_ratio = 0.66
    floors = 3 if any(term in _plain_prompt(prompt) for term in ("3", "three", "tres")) else 2
    return ShapeGenerateRequest(
        area=max(site.area * coverage_by_strategy.get(strategy, 0.30), 1.0),
        building_type=shape,
        building_depth=max(min(site.width, site.depth) * 0.22, 4.5),
        shape_ratio=shape_ratio,
        height_m=floors * 3.3,
        floors=floors,
        site_area=site.area,
        style="Contemporary",
        roof_type="flat",
    )


def _candidate_score(
    *,
    state: FrontendDesignState,
    prompt: str,
    intent: dict[str, Any] | None,
    candidate_id: str,
    strategy: str,
) -> dict[str, Any]:
    site_check = _site_check_for_state(state)
    building_type = state.building.buildingType
    has_void = bool(state.building.voids)
    vertex_count = len(state.building.footprint)
    coverage = state.metrics.siteCoverage
    text = _plain_prompt(prompt)
    wants_courtyard = _prompt_has_courtyard(prompt) and not _prompt_avoids_courtyard(prompt)
    avoids_courtyard = _prompt_avoids_courtyard(prompt)
    wants_linear = _prompt_is_linear(prompt)
    wants_compact = "compact" in text or "compacto" in text or "compacta" in text
    wants_public_private = any(term in text for term in ("mixed-use", "mixed use", "public", "private", "residential"))

    scores: dict[str, float] = {
        "site_fit": 1.0 if site_check["fits_inside_site"] else 0.05,
        "coverage_fit": 1.0 if 0.18 <= coverage <= 0.45 else 0.65 if coverage <= 0.60 else 0.25,
        "constructibility": 1.0 if vertex_count <= 24 else 0.72 if vertex_count <= 34 else 0.45,
        "diversity": 1.0,
    }

    if wants_courtyard:
        scores["courtyard_response"] = 1.0 if has_void else 0.05
        scores["intent_match"] = 1.0 if has_void and building_type in {"O", "U", "S", "C"} else 0.42
    elif avoids_courtyard:
        scores["no_courtyard_respect"] = 1.0 if not has_void else 0.10
        scores["intent_match"] = 1.0 if wants_linear and building_type in {"I", "T"} else 0.72
    elif wants_linear:
        scores["linear_response"] = 1.0 if building_type in {"I", "T"} and not has_void else 0.35
        scores["intent_match"] = scores["linear_response"]
    elif wants_compact:
        scores["compact_response"] = 1.0 if building_type in {"L", "T", "I"} else 0.70
        scores["intent_match"] = scores["compact_response"]
    else:
        scores["intent_match"] = 0.82

    if wants_public_private:
        if wants_courtyard:
            scores["public_private_logic"] = 1.0 if has_void and building_type in {"O", "U", "S"} else 0.35
        else:
            scores["public_private_logic"] = 0.85 if building_type in {"H", "O", "U", "L", "T"} else 0.65

    if intent and intent.get("targets", {}).get("target_shape"):
        target_shape = str(intent["targets"]["target_shape"])
        scores["target_shape"] = 1.0 if building_type == target_shape else 0.35

    overall = round(sum(scores.values()) / max(len(scores), 1), 3)
    return {
        "candidate_id": candidate_id,
        "strategy": strategy,
        "building_type": building_type,
        "score": overall,
        "scores": scores,
        "site_check": site_check,
        "has_void": has_void,
    }


def _agent_loop_metadata(state: AgentGraphState) -> dict[str, Any]:
    evaluations = state.get("evaluations", [])
    selected = state.get("selected_candidate") or {}
    rejected = [
        {
            "candidate_id": item.get("candidate_id"),
            "building_type": item.get("building_type"),
            "score": item.get("score"),
        }
        for item in evaluations
        if item.get("candidate_id") != selected.get("candidate_id")
    ]
    return {
        "graph_trace": state.get("graph_trace", []),
        "reason_source": state.get("reason_source", "fallback"),
        "iterations": state.get("iteration", 1),
        "candidate_count": len(evaluations),
        "candidate_scores": [
            {
                "candidate_id": item.get("candidate_id"),
                "building_type": item.get("building_type"),
                "strategy": item.get("strategy"),
                "score": item.get("score"),
                "scores": item.get("scores", {}),
            }
            for item in evaluations
        ],
        "selected_candidate_id": selected.get("candidate_id"),
        "rejected_candidates": rejected,
        "final_route": state.get("final_route", "commit"),
        "final_decision": (
            f"Selected {selected.get('building_type')} from {len(evaluations)} evaluated candidates."
            if selected
            else "No candidate was selected."
        ),
    }


def _attach_agent_loop(state: FrontendDesignState, graph_state: AgentGraphState) -> FrontendDesignState:
    evaluation = copy.deepcopy(state.reasoning.evaluation or {})
    evaluation["agent_loop"] = _agent_loop_metadata(graph_state)
    state.reasoning = ReasoningState(
        message=state.reasoning.message,
        action=state.reasoning.action,
        source=state.reasoning.source,
        intent_family=state.reasoning.intent_family,
        target_elements=copy.deepcopy(state.reasoning.target_elements),
        evaluation=evaluation,
    )
    return state


def _reason_node(state: AgentGraphState) -> dict[str, Any]:
    intent = parse_prompt(state["prompt"], state.get("current_state"))
    return {
        "intent": intent,
        "command_type": intent["command_type"],
        "action": intent["action"],
        "reason_source": _reason_source_from_intent(intent),
        "graph_trace": _with_graph_trace(state, "reason_node"),
    }


def _plan_node(state: AgentGraphState) -> dict[str, Any]:
    prompt = state["prompt"]
    iteration = state.get("iteration", 1)
    plan: list[dict[str, Any]] = []
    if state["mode"] == "scenarios":
        site = state["site"]
        if site is None:
            raise ValueError("Draw a site boundary first.")
        strategies = ["balanced", "open_space", "compact"]
        for strategy, shape in zip(strategies, _scenario_shapes_for_prompt(prompt, iteration)):
            plan.append({
                "candidate_id": f"iter-{iteration}-{strategy}",
                "strategy": strategy,
                "building_type": shape,
                "request": _scenario_candidate_request(
                    site=site,
                    prompt=prompt,
                    shape=shape,
                    strategy=strategy,
                ),
            })
    else:
        existing = (
            FrontendDesignState.model_validate(state["current_state"]).model_copy(deep=True)
            if state.get("current_state")
            else None
        )
        intent = state["intent"]
        if existing:
            before = existing.metrics.model_dump()
            base_request = _request_from_state(existing)
            site = existing.site
            graph_iteration = existing.iteration + 1
        else:
            targets = intent.get("targets", {})
            site_width = targets.get("site_width")
            site_depth = targets.get("site_depth")
            site = (
                _site_from_dimensions(float(site_width), float(site_depth))
                if site_width and site_depth
                else _site_from_dimensions(math.sqrt(900 * 2.2), math.sqrt(900 * 2.2))
            )
            before = {}
            target_shape = str(targets.get("target_shape") or "")
            base_request = ShapeGenerateRequest(
                area=float(site.area * 0.45),
                building_type=target_shape or ("O" if intent["intent_family"] == "courtyard_facade_orientation" else "H"),
                height_m=9,
                floors=2,
                site_area=site.area,
                style="Contemporary",
                roof_type="flat",
            )
            graph_iteration = iteration

        target_shapes = []
        for operation in _semantic_operations(intent):
            target_shape = operation.get("target_shape") or intent.get("targets", {}).get("target_shape")
            if target_shape:
                target_shapes.append(str(target_shape))
        if not target_shapes:
            target_shapes = [base_request.building_type]
        for index, shape in enumerate(list(dict.fromkeys(target_shapes))[:3], start=1):
            request = copy.deepcopy(base_request)
            request.building_type = shape
            plan.append({
                "candidate_id": f"semantic-{iteration}-{index}",
                "strategy": "semantic",
                "building_type": shape,
                "request": request,
            })
        return {
            "existing_state": existing,
            "before": before,
            "site": site,
            "plan": plan,
            "iteration": graph_iteration,
            "max_iterations": 2,
            "graph_trace": _with_graph_trace(state, "plan_node"),
        }

    return {
        "plan": plan,
        "iteration": iteration,
        "max_iterations": state.get("max_iterations", 2),
        "graph_trace": _with_graph_trace(state, "plan_node"),
    }


def _tool_node(state: AgentGraphState) -> dict[str, Any]:
    candidates: list[dict[str, Any]] = []
    for spec in state.get("plan", []):
        request = copy.deepcopy(spec["request"])
        try:
            if state["mode"] == "scenarios":
                raw = _run_shape_loader_fitted(request, state["site"])
                message = f"{spec['strategy'].replace('_', ' ').title()}: generated through LangGraph candidate evaluation."
                design_state = result_to_frontend_state(
                    raw,
                    request,
                    message,
                    "generate_scenario",
                    iteration=1,
                    site=state["site"],
                )
            else:
                design_state, raw, message = _run_semantic_on_request(
                    request,
                    state["intent"],
                    existing=state.get("existing_state"),
                    site=state.get("site"),
                    before=state.get("before", {}),
                    iteration=state.get("iteration", 1),
                )
            candidates.append({
                **spec,
                "state": design_state,
                "raw": raw,
                "message": message,
            })
        except ValueError as error:
            candidates.append({
                **spec,
                "state": None,
                "raw": {},
                "message": str(error),
                "error": str(error),
            })
    return {
        "candidates": candidates,
        "graph_trace": _with_graph_trace(state, "tool_node"),
    }


def _evaluate_node(state: AgentGraphState) -> dict[str, Any]:
    evaluations = list(state.get("evaluations", []))
    selected_candidate: dict[str, Any] | None = None
    selected_score = -1.0
    for candidate in state.get("candidates", []):
        design_state = candidate.get("state")
        if not design_state:
            evaluation = {
                "candidate_id": candidate["candidate_id"],
                "strategy": candidate.get("strategy"),
                "building_type": candidate.get("building_type"),
                "score": 0.0,
                "scores": {"tool_error": 0.0},
                "site_check": {},
                "has_void": False,
            }
        else:
            evaluation = _candidate_score(
                state=design_state,
                prompt=state["prompt"],
                intent=state.get("intent"),
                candidate_id=candidate["candidate_id"],
                strategy=candidate.get("strategy", ""),
            )
        evaluations.append(evaluation)
        if evaluation["score"] > selected_score:
            selected_score = float(evaluation["score"])
            selected_candidate = {**candidate, "evaluation": evaluation}

    if not selected_candidate:
        final_route = "clarify"
    elif state["mode"] == "semantic":
        final_route = "commit"
    elif selected_score >= 0.78:
        final_route = "commit"
    elif selected_score >= 0.55 and state.get("iteration", 1) < state.get("max_iterations", 2):
        final_route = "replan"
    else:
        final_route = "clarify"

    return {
        "evaluations": evaluations,
        "selected_candidate": selected_candidate,
        "final_route": final_route,
        "graph_trace": _with_graph_trace(state, "evaluate_node"),
    }


def _replan_node(state: AgentGraphState) -> dict[str, Any]:
    next_state = copy.deepcopy(state)
    next_state["iteration"] = state.get("iteration", 1) + 1
    next_state["graph_trace"] = _with_graph_trace(state, "replan_node")
    return _plan_node(next_state)


def _commit_node(state: AgentGraphState) -> dict[str, Any]:
    selected = state.get("selected_candidate")
    if not selected or not selected.get("state"):
        return _clarify_node({**state, "graph_trace": _with_graph_trace(state, "commit_node")})

    graph_state = {**state, "final_route": "commit", "graph_trace": _with_graph_trace(state, "commit_node")}
    if state["mode"] == "scenarios":
        evaluation_by_candidate_id = {
            item.get("candidate_id"): item
            for item in state.get("evaluations", [])
            if item.get("candidate_id")
        }
        ranked_candidates = [
            {
                **candidate,
                "evaluation": evaluation_by_candidate_id.get(
                    candidate.get("candidate_id"),
                    {},
                ),
            }
            for candidate in state.get("candidates", [])
            if candidate.get("state") is not None
        ]
        ranked_candidates.sort(
            key=lambda candidate: float((candidate.get("evaluation") or {}).get("score", 0)),
            reverse=True,
        )
        scenarios: list[dict[str, Any]] = []
        active_scenario_id = ""
        for index, candidate in enumerate(ranked_candidates[:3], start=1):
            design_state = _attach_agent_loop(candidate["state"], {
                **graph_state,
                "selected_candidate": candidate,
            })
            evaluation = candidate.get("evaluation", {})
            design_state.reasoning = ReasoningState(
                message=candidate["message"],
                action="generate_scenario",
                source="backend",
                intent_family="scenario_generation",
                target_elements={"strategy": candidate["strategy"]},
                evaluation={
                    "intent_family": "scenario_generation",
                    "strategy": candidate["strategy"],
                    "site_check": evaluation.get("site_check", {}),
                    "overall_score": evaluation.get("score", 0),
                    "agent_loop": _agent_loop_metadata({**graph_state, "selected_candidate": candidate}),
                },
            )
            scenario_id = f"scenario-{index}"
            if candidate["candidate_id"] == selected["candidate_id"]:
                active_scenario_id = scenario_id
            scenarios.append({
                "scenario_id": scenario_id,
                "name": f"Scenario {index}",
                "strategy": candidate["strategy"],
                "state": design_state.model_dump(),
                "metrics": design_state.metrics.model_dump(),
                "score": evaluation.get("score", 0),
                "reasoning": candidate["message"],
                "status": "initial",
            })
        if not active_scenario_id and scenarios:
            active_scenario_id = scenarios[0]["scenario_id"]
        return {
            "response": {
                "source_prompt": state["prompt"],
                "site_geojson": state.get("site_geojson"),
                "geo_context": state.get("geo_context") or {},
                "active_scenario_id": active_scenario_id,
                "scenarios": scenarios,
            },
            "final_route": "commit",
            "graph_trace": graph_state["graph_trace"],
        }

    design_state = _attach_agent_loop(selected["state"], graph_state)
    before = state.get("before", {})
    existing = state.get("existing_state")
    if existing:
        response = _guarded_geometry_response(
            prompt=state["prompt"],
            command_type=state["command_type"],
            action=state["action"],
            before=before,
            existing=existing,
            requested_state=design_state,
            requested_raw=selected.get("raw", {}),
            message=selected.get("message", design_state.reasoning.message),
        )
    else:
        _history(design_state, state["prompt"], state["command_type"], state["action"], before, design_state.reasoning.message)
        response = _response(
            design_state,
            design_state.reasoning.message,
            state["action"],
            state["command_type"],
            before,
            design_state.reasoning.message,
            selected.get("raw", {}),
        )
    return {
        "response": response,
        "final_route": "commit",
        "graph_trace": graph_state["graph_trace"],
    }


def _clarify_node(state: AgentGraphState) -> dict[str, Any]:
    graph_state = {**state, "final_route": "clarify", "graph_trace": _with_graph_trace(state, "clarify_node")}
    message = (
        "I could not find a geometry candidate that satisfies the prompt and site constraints. "
        "Please clarify the priority: courtyard, compactness, linear frontage, or site coverage."
    )
    if state["mode"] == "scenarios":
        response = {
            "source_prompt": state["prompt"],
            "site_geojson": state.get("site_geojson"),
            "geo_context": state.get("geo_context") or {},
            "active_scenario_id": "",
            "scenarios": [],
            "reasoning": message,
            "agent_loop": _agent_loop_metadata(graph_state),
        }
    else:
        existing = state.get("existing_state")
        if existing:
            before = state.get("before", {})
            existing.reasoning = ReasoningState(
                message=message,
                action="clarify",
                evaluation={"agent_loop": _agent_loop_metadata(graph_state)},
            )
            _history(existing, state["prompt"], state.get("command_type", "semantic_manipulation"), "clarify", before, message)
            response = _response(existing, message, "clarify", state.get("command_type", "semantic_manipulation"), before, message)
        else:
            response = _response(None, message, "clarify", state.get("command_type", "semantic_manipulation"), {}, message)
    return {
        "response": response,
        "final_route": "clarify",
        "graph_trace": graph_state["graph_trace"],
    }


def _route_after_evaluate(state: AgentGraphState) -> str:
    return state.get("final_route", "clarify")


def build_agent_graph():
    graph = StateGraph(AgentGraphState)
    graph.add_node("reason_node", _reason_node)
    graph.add_node("plan_node", _plan_node)
    graph.add_node("tool_node", _tool_node)
    graph.add_node("evaluate_node", _evaluate_node)
    graph.add_node("replan_node", _replan_node)
    graph.add_node("commit_node", _commit_node)
    graph.add_node("clarify_node", _clarify_node)
    graph.add_edge(START, "reason_node")
    graph.add_edge("reason_node", "plan_node")
    graph.add_edge("plan_node", "tool_node")
    graph.add_edge("tool_node", "evaluate_node")
    graph.add_conditional_edges(
        "evaluate_node",
        _route_after_evaluate,
        {
            "commit": "commit_node",
            "replan": "replan_node",
            "clarify": "clarify_node",
        },
    )
    graph.add_edge("replan_node", "tool_node")
    graph.add_edge("commit_node", END)
    graph.add_edge("clarify_node", END)
    return graph.compile()


_AGENT_GRAPH = build_agent_graph()


def _initial_scenario_request(
    *,
    site: SiteState,
    prompt: str,
    strategy: str,
) -> ShapeGenerateRequest:
    prompt_lower = prompt.lower()
    if strategy == "open_space":
        building_type = "O" if any(term in prompt_lower for term in ("courtyard", "patio", "open")) else "U"
        coverage = 0.30
    elif strategy == "compact":
        building_type = "L" if "bar" not in prompt_lower else "T"
        coverage = 0.26
    else:
        building_type = "H"
        coverage = 0.34
    floors = 3 if any(term in prompt_lower for term in ("3", "three", "tres")) else 2
    return ShapeGenerateRequest(
        area=max(site.area * coverage, 1.0),
        building_type=building_type,
        building_depth=max(min(site.width, site.depth) * 0.22, 4.5),
        shape_ratio=0.58 if strategy == "compact" else 0.66,
        height_m=floors * 3.3,
        floors=floors,
        site_area=site.area,
        style="Contemporary",
        roof_type="flat",
    )


def run_scenarios(
    prompt: str,
    site_geojson: dict[str, Any] | None,
    geo_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    site = _site_from_geojson(site_geojson)
    graph_result = _AGENT_GRAPH.invoke({
        "mode": "scenarios",
        "prompt": prompt,
        "site": site,
        "site_geojson": site_geojson,
        "geo_context": geo_context or {},
        "iteration": 1,
        "max_iterations": 2,
        "graph_trace": [],
    })
    return graph_result["response"]


def _request_from_state(state: FrontendDesignState) -> ShapeGenerateRequest:
    return ShapeGenerateRequest(
        area=state.backend.area,
        building_type=state.building.buildingType,
        building_depth=state.backend.building_depth,
        shape_ratio=state.backend.shape_ratio,
        height_m=state.building.height_m or state.backend.height_m,
        floors=state.building.floors,
        location_xy=state.building.location_xy,
        rotation_degrees=state.building.rotation_degrees,
        wing_parameters=state.backend.wing_parameters,
        site_area=state.site.area,
        style=state.building.style,
        roof_type=state.building.roofType,
    )


def _sync_compatibility(state: FrontendDesignState) -> FrontendDesignState:
    state.siteWidth = state.site.width
    state.siteDepth = state.site.depth
    state.siteShape = state.site.shape_type
    state.sitePolygon = state.site.polygon
    state.footprint = state.building.footprint
    state.buildingStyle = state.building.style
    state.buildingType = state.building.buildingType
    state.floors = state.building.floors
    state.floorHeight = state.building.floorHeight
    state.roofHeight = state.building.roofHeight
    state.roofType = state.building.roofType
    state.rotation = state.building.rotation_degrees
    return state


def _recalculate(state: FrontendDesignState) -> FrontendDesignState:
    footprint_raw = [[point.x, point.y] for point in state.building.footprint]
    footprint_area = polygon_area(footprint_raw)
    perimeter = polygon_perimeter(footprint_raw)
    state.metrics = calculate_metrics(
        footprint_area=footprint_area,
        perimeter=perimeter,
        floors=state.building.floors,
        height_m=state.building.height_m,
        site_area=state.site.area,
    )
    return _sync_compatibility(state)


def result_to_frontend_state(
    result: dict[str, Any],
    request: ShapeGenerateRequest,
    message: str,
    action: str,
    iteration: int = 1,
    control_point_edits: list[dict[str, Any]] | None = None,
    existing: FrontendDesignState | None = None,
    site: SiteState | None = None,
) -> FrontendDesignState:
    data = result["data"]
    footprint = _points(data["boundary"])
    if site is None:
        if request.site_area:
            side = math.sqrt(request.site_area)
            site = _site_from_dimensions(side, side)
        else:
            side = math.sqrt(request.area * 2.2)
            site = _site_from_dimensions(side, side)
    floor_height = request.height_m / max(request.floors, 1)
    constraints = copy.deepcopy(existing.constraints) if existing else ConstraintState()
    ui = copy.deepcopy(existing.ui) if existing else UiState()
    history = copy.deepcopy(existing.history) if existing else []
    backend = BackendState(
        area=request.area,
        building_type=request.building_type,
        building_depth=request.building_depth,
        shape_ratio=request.shape_ratio,
        height_m=request.height_m,
        floors=request.floors,
        wing_parameters=request.wing_parameters,
        location_xy=request.location_xy,
        rotation_degrees=request.rotation_degrees,
        control_points=data.get("control_points", []),
        editable_edges=data.get("editable_edges", []),
        semantic_profile=data.get("semantic_profile", {}),
        shape_graph=data.get("shape_graph", {}),
        control_point_edits=control_point_edits or [],
        raw_backend_result=result,
        backend_parameters=data.get("parameters", {}),
        latest_shape_graph=data.get("shape_graph", {}),
        semantic_memory=copy.deepcopy(existing.backend.semantic_memory) if existing else {},
    )
    roof_height = (
        existing.building.roofHeight if existing
        else (0 if request.roof_type == "flat" else min(2.4, floor_height * 0.75))
    )
    building = BuildingState(
        footprint=footprint,
        boundary=footprint,
        controlPoints=data.get("control_points", []),
        editableEdges=data.get("editable_edges", []),
        style=request.style,
        buildingType=request.building_type,
        floors=request.floors,
        floorHeight=floor_height,
        roofHeight=roof_height,
        roofType=request.roof_type,
        rotation=request.rotation_degrees,
        rotation_degrees=request.rotation_degrees,
        location_xy=request.location_xy,
        height_m=request.height_m,
        area_target=request.area,
        semanticProfile=data.get("semantic_profile", {}),
        shapeGraph=data.get("shape_graph", {}),
        wingZones=data.get("wing_zones", []),
        voids=data.get("voids", []),
        heightSummary=data.get("height_summary", {}),
    )
    state = FrontendDesignState(
        site=site,
        building=building,
        metrics=calculate_metrics(
            float(data["boundary_area_sqm"]),
            float(data["perimeter_m"]),
            request.floors,
            request.height_m,
            site.area,
        ),
        backend=backend,
        reasoning=ReasoningState(message=message, action=action),
        constraints=constraints,
        ui=ui,
        history=history,
        iteration=iteration,
    )
    return _sync_compatibility(state)


def _rotation_for_direction(direction: str | None) -> float:
    return {
        "north": 0.0,
        "east": 90.0,
        "south": 180.0,
        "west": 270.0,
    }.get(str(direction or "").lower(), 0.0)


def _parameter_wing(target: str) -> str:
    return {
        "right": "east",
        "left": "west",
        "up": "north",
        "down": "south",
    }.get(target, target)


def _wing_factor_key(wing: str) -> str:
    return "length_factor" if wing in {"north", "south"} else "width_factor"


def _semantic_operations(intent: dict[str, Any]) -> list[dict[str, Any]]:
    frame = intent.get("semantic_frame") or {}
    operations = frame.get("operations") or []
    if operations:
        return [operation for operation in operations if isinstance(operation, dict)]

    family = intent.get("intent_family")
    targets = intent.get("targets", {})
    if family == "courtyard_facade_orientation":
        result = [
            {"type": "shape_selection", "target_shape": "O", "reason": "courtyard_affordance"},
            {"type": "courtyard_creation", "target": "primary_courtyard"},
        ]
        if targets.get("courtyard_orientation"):
            result.append({
                "type": "courtyard_orientation",
                "target": "primary_courtyard",
                "direction": targets["courtyard_orientation"],
            })
        if targets.get("facade_orientation"):
            result.append({
                "type": "orientation_alignment",
                "target": "long_facade",
                "direction": targets["facade_orientation"],
            })
        return result
    if family == "wing_manipulation":
        wing = _parameter_wing(str(targets.get("wing", "east")))
        return [{"type": "resize_wing", "target": wing, "factor": intent.get("factor", 1.15)}]
    if family in {"area_proportion", "follow_up"}:
        return [{"type": "area_adjustment", "target": "footprint", "factor": intent.get("factor", 1.15)}]
    return []


def _operation_names(operations: list[dict[str, Any]] | list[str]) -> list[str]:
    names: list[str] = []
    for operation in operations:
        if isinstance(operation, str):
            names.append(operation)
        elif isinstance(operation, dict) and operation.get("type"):
            names.append(str(operation["type"]))
    return names


def _primary_tool_name(operations: list[dict[str, Any]] | list[str]) -> str:
    for name in _operation_names(operations):
        if name != "evaluate_site_fit_before_commit":
            return name
    return "evaluate_site_fit_before_commit"


def _tool_parameters(
    operations: list[dict[str, Any]],
    targets: dict[str, Any],
) -> dict[str, Any]:
    primary = _primary_tool_name(operations)
    for operation in operations:
        if operation.get("type") == primary:
            return {
                key: copy.deepcopy(value)
                for key, value in operation.items()
                if key != "type"
            }
    return copy.deepcopy(targets)


def _state_fits_inside_site(state: FrontendDesignState) -> bool:
    if not state.building.footprint or not (state.site.boundary or state.site.polygon):
        return True
    footprint = state.building.footprint
    site = state.site.boundary or state.site.polygon
    min_x = min(point.x for point in footprint)
    max_x = max(point.x for point in footprint)
    min_y = min(point.y for point in footprint)
    max_y = max(point.y for point in footprint)
    site_min_x = min(point.x for point in site)
    site_max_x = max(point.x for point in site)
    site_min_y = min(point.y for point in site)
    site_max_y = max(point.y for point in site)
    tolerance = 1e-6
    return (
        min_x >= site_min_x - tolerance
        and max_x <= site_max_x + tolerance
        and min_y >= site_min_y - tolerance
        and max_y <= site_max_y + tolerance
    )


def _site_check_for_state(state: FrontendDesignState) -> dict[str, Any]:
    if not state.building.footprint or not (state.site.boundary or state.site.polygon):
        return {
            "fits_inside_site": True,
            "outside_vertex_count": 0,
            "outside_vertices": [],
            "edge_crossing_count": 0,
            "edge_crossings": [],
            "tolerance_m": 0.01,
            "message": "No footprint or site boundary was available to check.",
        }
    return check_site_fit(state.building.footprint, state.site.boundary or state.site.polygon)


def _with_site_check(
    state: FrontendDesignState,
    *,
    message: str,
    action: str,
    site_check: dict[str, Any],
) -> FrontendDesignState:
    evaluation = copy.deepcopy(state.reasoning.evaluation or {})
    evaluation["site_check"] = site_check
    tool_result = copy.deepcopy(evaluation.get("tool_result") or {})
    tool_result["site_fit"] = site_check
    tool_result.setdefault("final_result", "applied" if site_check["fits_inside_site"] else "blocked")
    tool_result["message"] = site_check.get("message", "")
    evaluation["tool_result"] = tool_result
    state.reasoning = ReasoningState(
        message=message,
        action=action,
        source=state.reasoning.source,
        intent_family=state.reasoning.intent_family,
        target_elements=copy.deepcopy(state.reasoning.target_elements),
        evaluation=evaluation,
    )
    return state


def _candidate_from_request(
    request: ShapeGenerateRequest,
    *,
    action: str,
    iteration: int,
    existing: FrontendDesignState,
    site: SiteState,
    control_point_edits: list[dict[str, Any]] | None = None,
) -> tuple[FrontendDesignState, dict[str, Any]]:
    raw = run_shape_loader(request, control_point_edits)
    state = result_to_frontend_state(
        raw,
        request,
        "",
        action,
        iteration,
        control_point_edits=control_point_edits,
        existing=existing,
        site=site,
    )
    return state, raw


def _rotation_delta(current_degrees: float, target_degrees: float) -> float:
    return (target_degrees - current_degrees + 180) % 360 - 180


def _candidate_if_fit(
    request: ShapeGenerateRequest,
    *,
    action: str,
    iteration: int,
    existing: FrontendDesignState,
    site: SiteState,
    control_point_edits: list[dict[str, Any]] | None = None,
) -> tuple[FrontendDesignState, dict[str, Any], dict[str, Any]] | None:
    candidate, raw = _candidate_from_request(
        request,
        action=action,
        iteration=iteration,
        existing=existing,
        site=site,
        control_point_edits=control_point_edits,
    )
    site_check = _site_check_for_state(candidate)
    if site_check["fits_inside_site"]:
        return candidate, raw, site_check
    return None


def _propose_rotation_autofit(
    existing: FrontendDesignState,
    requested_state: FrontendDesignState,
    action: str,
) -> tuple[FrontendDesignState, dict[str, Any], dict[str, Any], dict[str, Any]] | None:
    requested_request = _request_from_state(requested_state)
    base_rotation = float(existing.building.rotation_degrees)
    requested_rotation = float(requested_request.rotation_degrees)
    requested_delta = _rotation_delta(base_rotation, requested_rotation)
    for step in range(19, 0, -1):
        factor = step / 20
        candidate_request = copy.deepcopy(requested_request)
        fitted_delta = requested_delta * factor
        candidate_request.rotation_degrees = (base_rotation + fitted_delta) % 360
        fitted = _candidate_if_fit(
            candidate_request,
            action=action,
            iteration=existing.iteration,
            existing=existing,
            site=existing.site,
            control_point_edits=requested_state.backend.control_point_edits,
        )
        if fitted:
            candidate, raw, site_check = fitted
            return candidate, raw, site_check, {
                "type": "rotation",
                "requested_delta_degrees": round(requested_delta, 3),
                "fitted_delta_degrees": round(fitted_delta, 3),
                "fitted_rotation_degrees": round(candidate_request.rotation_degrees, 3),
            }
    return None


def _propose_area_autofit(
    existing: FrontendDesignState,
    requested_state: FrontendDesignState,
    action: str,
) -> tuple[FrontendDesignState, dict[str, Any], dict[str, Any], dict[str, Any]] | None:
    requested_request = _request_from_state(requested_state)
    base_area = max(float(existing.backend.area), 0.001)
    requested_area = max(float(requested_request.area), 0.001)
    low = min(base_area, requested_area)
    high = max(base_area, requested_area)
    best: tuple[FrontendDesignState, dict[str, Any], dict[str, Any], float] | None = None

    low_request = copy.deepcopy(requested_request)
    low_request.area = low
    low_candidate = _candidate_if_fit(
        low_request,
        action=action,
        iteration=existing.iteration,
        existing=existing,
        site=existing.site,
        control_point_edits=requested_state.backend.control_point_edits,
    )
    if low_candidate:
        best = (*low_candidate, low)

    for _ in range(24):
        mid = (low + high) / 2
        candidate_request = copy.deepcopy(requested_request)
        candidate_request.area = mid
        fitted = _candidate_if_fit(
            candidate_request,
            action=action,
            iteration=existing.iteration,
            existing=existing,
            site=existing.site,
            control_point_edits=requested_state.backend.control_point_edits,
        )
        if fitted:
            best = (*fitted, mid)
            if requested_area >= base_area:
                low = mid
            else:
                high = mid
        elif requested_area >= base_area:
            high = mid
        else:
            low = mid

    if not best:
        return None
    candidate, raw, site_check, fitted_area = best
    return candidate, raw, site_check, {
        "type": "area",
        "requested_area": round(requested_area, 3),
        "fitted_area": round(fitted_area, 3),
        "fitted_area_factor": round(fitted_area / base_area, 4),
    }


def _scaled_control_point_edits(
    edits: list[dict[str, Any]],
    factor: float,
) -> list[dict[str, Any]]:
    if not edits:
        return edits
    scaled = copy.deepcopy(edits)
    latest = scaled[-1]
    move_by = latest.get("move_by_xy")
    if isinstance(move_by, (list, tuple)) and len(move_by) >= 2:
        latest["move_by_xy"] = [float(move_by[0]) * factor, float(move_by[1]) * factor]
    return scaled


def _propose_edit_autofit(
    existing: FrontendDesignState,
    requested_state: FrontendDesignState,
    action: str,
) -> tuple[FrontendDesignState, dict[str, Any], dict[str, Any], dict[str, Any]] | None:
    requested_request = _request_from_state(requested_state)
    requested_edits = list(requested_state.backend.control_point_edits)
    best: tuple[FrontendDesignState, dict[str, Any], dict[str, Any], float] | None = None
    low = 0.0
    high = 1.0
    for _ in range(24):
        mid = (low + high) / 2
        fitted = _candidate_if_fit(
            requested_request,
            action=action,
            iteration=existing.iteration,
            existing=existing,
            site=existing.site,
            control_point_edits=_scaled_control_point_edits(requested_edits, mid),
        )
        if fitted:
            best = (*fitted, mid)
            low = mid
        else:
            high = mid
    if not best:
        return None
    candidate, raw, site_check, factor = best
    return candidate, raw, site_check, {
        "type": "control_point",
        "requested_move_factor": 1.0,
        "fitted_move_factor": round(factor, 4),
    }


def _propose_autofit(
    existing: FrontendDesignState,
    requested_state: FrontendDesignState,
    action: str,
) -> tuple[FrontendDesignState, dict[str, Any], dict[str, Any], dict[str, Any]] | None:
    if action == "rotate":
        return _propose_rotation_autofit(existing, requested_state, action)
    if action == "edit_control_point":
        return _propose_edit_autofit(existing, requested_state, action)
    return _propose_area_autofit(existing, requested_state, action)


def _autofit_warning(action: str, details: dict[str, Any]) -> str:
    if details.get("type") == "rotation":
        requested = details.get("requested_delta_degrees", 0)
        fitted = details.get("fitted_delta_degrees", 0)
        return (
            f"The requested {requested:g}° rotation leaves the site boundary. "
            f"I can apply a fitted {fitted:g}° rotation instead. Say 'apply it' to continue."
        )
    if details.get("type") == "control_point":
        fitted = float(details.get("fitted_move_factor", 0)) * 100
        return (
            "The requested control-point move leaves the site boundary. "
            f"I can apply a fitted {fitted:.0f}% move instead. Say 'apply it' to continue."
        )
    factor = details.get("fitted_area_factor", 1)
    return (
        "The requested footprint change leaves the site boundary. "
        f"I can apply a fitted area factor of {factor:g} instead. Say 'apply it' to continue."
    )


def _autofit_apply_message(details: dict[str, Any]) -> str:
    if details.get("type") == "rotation":
        return "Applied the fitted rotation. The footprint now fits inside the site boundary."
    if details.get("type") == "control_point":
        return "Applied the fitted control-point move. The footprint now fits inside the site boundary."
    return "Applied the fitted footprint size. The footprint now fits inside the site boundary."


def _propose_shape_alternative(
    existing: FrontendDesignState,
    requested_state: FrontendDesignState,
    action: str,
) -> tuple[FrontendDesignState, dict[str, Any], dict[str, Any], dict[str, Any]] | None:
    evaluation = requested_state.reasoning.evaluation or {}
    targets = evaluation.get("targets") or {}
    preferred = targets.get("candidate_shapes") or ["H", "U", "O", "S", "C", "E"]
    avoid = {str(item) for item in (targets.get("avoid") or [])}
    if targets.get("avoid_shape"):
        avoid.add(str(targets["avoid_shape"]))
    tested: list[str] = []
    base_request = _request_from_state(requested_state)
    for shape in preferred:
        shape_code = str(shape)
        if shape_code in tested or shape_code in avoid or shape_code == str(existing.building.buildingType):
            continue
        tested.append(shape_code)
        candidate_request = copy.deepcopy(base_request)
        candidate_request.building_type = shape_code
        candidate_request.wing_parameters = {}
        try:
            fitted = _candidate_if_fit(
                candidate_request,
                action=action,
                iteration=existing.iteration,
                existing=existing,
                site=existing.site,
            )
        except ValueError:
            continue
        if fitted:
            candidate, raw, site_check = fitted
            return candidate, raw, site_check, {
                "type": "shape_alternative",
                "selected_shape": shape_code,
                "tested_shapes": tested,
            }
    return None


def _proposal_response(
    *,
    prompt: str,
    command_type: str,
    action: str,
    before: dict[str, float],
    existing: FrontendDesignState,
    requested_state: FrontendDesignState,
    requested_raw: dict[str, Any],
    failed_site_check: dict[str, Any],
    proposal: tuple[FrontendDesignState, dict[str, Any], dict[str, Any], dict[str, Any]] | None,
) -> dict[str, Any]:
    base_evaluation = copy.deepcopy(requested_state.reasoning.evaluation or {})
    if not proposal:
        alternative = _propose_shape_alternative(existing, requested_state, action)
        if alternative:
            candidate_state, candidate_raw, alternative_site_check, details = alternative
            message = (
                f"The exact operation left the site boundary, so I selected a fitted "
                f"{details['selected_shape']} alternative from the shape library."
            )
            evaluation = copy.deepcopy(base_evaluation)
            evaluation["site_check"] = alternative_site_check
            evaluation["autofit_attempted"] = True
            evaluation["shape_alternatives_tested"] = details.get("tested_shapes", [])
            evaluation["tool_result"] = {
                "final_result": "alternative_selected",
                "site_fit": alternative_site_check,
                "message": message,
            }
            candidate_state.reasoning = ReasoningState(
                message=message,
                action=action,
                source=requested_state.reasoning.source,
                intent_family=requested_state.reasoning.intent_family,
                target_elements=copy.deepcopy(requested_state.reasoning.target_elements),
                evaluation=evaluation,
            )
            _history(candidate_state, prompt, command_type, action, before, message)
            return _response(candidate_state, message, action, command_type, before, message, candidate_raw)

        message = (
            "I did not apply that change because the footprint would leave the site boundary, "
            "and I could not find a fitted alternative."
        )
        blocked = copy.deepcopy(existing)
        evaluation = copy.deepcopy(base_evaluation)
        evaluation["site_check"] = failed_site_check
        evaluation["autofit_attempted"] = True
        evaluation["autofit_proposal"] = {"available": False}
        evaluation["tool_result"] = {
            "final_result": "blocked",
            "site_fit": failed_site_check,
            "message": message,
        }
        blocked.reasoning = ReasoningState(
            message=message,
            action="site_boundary_blocked",
            evaluation=evaluation,
        )
        _history(blocked, prompt, command_type, "site_boundary_blocked", before, message)
        return _response(blocked, message, "site_boundary_blocked", command_type, before, message)

    candidate_state, candidate_raw, fitted_site_check, details = proposal
    message = _autofit_warning(action, details)
    pending = {
        "action": action,
        "command_type": command_type,
        "prompt": prompt,
        "requested_state": requested_state.model_dump(),
        "candidate_state": candidate_state.model_dump(),
        "requested_raw_backend_result": requested_raw,
        "candidate_raw_backend_result": candidate_raw,
        "failed_site_check": failed_site_check,
        "site_check": fitted_site_check,
        "autofit": details,
        "message": message,
        "apply_message": _autofit_apply_message(details),
    }
    proposal_state = copy.deepcopy(existing)
    semantic_memory = copy.deepcopy(requested_state.backend.semantic_memory or existing.backend.semantic_memory)
    semantic_memory["pending_autofit"] = pending
    proposal_state.backend.semantic_memory = semantic_memory
    evaluation = copy.deepcopy(base_evaluation)
    evaluation["site_check"] = failed_site_check
    evaluation["autofit_attempted"] = True
    evaluation["autofit_proposal"] = {
        "available": True,
        "message": message,
        "autofit": details,
        "site_check": fitted_site_check,
    }
    evaluation["tool_result"] = {
        "final_result": "auto_fitted",
        "site_fit": fitted_site_check,
        "message": message,
    }
    proposal_state.reasoning = ReasoningState(
        message=message,
        action="site_autofit_proposal",
        source=requested_state.reasoning.source,
        intent_family=requested_state.reasoning.intent_family,
        target_elements=copy.deepcopy(requested_state.reasoning.target_elements),
        evaluation=evaluation,
    )
    _history(proposal_state, prompt, command_type, "site_autofit_proposal", before, message)
    return _response(
        proposal_state,
        message,
        "site_autofit_proposal",
        command_type,
        before,
        message,
    )


def _guarded_geometry_response(
    *,
    prompt: str,
    command_type: str,
    action: str,
    before: dict[str, float],
    existing: FrontendDesignState,
    requested_state: FrontendDesignState,
    requested_raw: dict[str, Any],
    message: str,
) -> dict[str, Any]:
    site_check = _site_check_for_state(requested_state)
    if site_check["fits_inside_site"]:
        requested_state = _with_site_check(
            requested_state,
            message=message,
            action=action,
            site_check=site_check,
        )
        _history(requested_state, prompt, command_type, action, before, message)
        return _response(requested_state, message, action, command_type, before, message, requested_raw)

    return _proposal_response(
        prompt=prompt,
        command_type=command_type,
        action=action,
        before=before,
        existing=existing,
        requested_state=requested_state,
        requested_raw=requested_raw,
        failed_site_check=site_check,
        proposal=_propose_autofit(existing, requested_state, action),
    )


def _autofit_response(
    *,
    prompt: str,
    action: str,
    state: FrontendDesignState,
    before: dict[str, float],
) -> dict[str, Any]:
    pending = copy.deepcopy(state.backend.semantic_memory.get("pending_autofit"))
    if not pending:
        message = "There is no pending fitted alternative to apply or cancel."
        state.reasoning = ReasoningState(message=message, action="unknown")
        _history(state, prompt, "autofit", "unknown", before, message)
        return _response(state, message, "unknown", "autofit", before, message)

    if action == "cancel_autofit":
        state.backend.semantic_memory = copy.deepcopy(state.backend.semantic_memory)
        state.backend.semantic_memory.pop("pending_autofit", None)
        message = "Cancelled the fitted alternative. The previous site and footprint were preserved."
        state.reasoning = ReasoningState(
            message=message,
            action=action,
            evaluation={"autofit_proposal": {"cancelled": True}},
        )
        _history(state, prompt, "autofit", action, before, message)
        return _response(state, message, action, "autofit", before, message)

    candidate = FrontendDesignState(**pending["candidate_state"])
    candidate.history = copy.deepcopy(state.history)
    candidate.ui = copy.deepcopy(state.ui)
    candidate.constraints = copy.deepcopy(state.constraints)
    candidate.backend.semantic_memory = copy.deepcopy(state.backend.semantic_memory)
    candidate.backend.semantic_memory.pop("pending_autofit", None)
    site_check = _site_check_for_state(candidate)
    message = str(pending.get("apply_message") or "Applied the fitted alternative.")
    candidate.reasoning = ReasoningState(
        message=message,
        action=action,
        evaluation={
            "site_check": site_check,
            "autofit_proposal": {
                "applied": True,
                "autofit": pending.get("autofit", {}),
            },
        },
    )
    candidate = _sync_compatibility(candidate)
    _history(candidate, prompt, "autofit", action, before, message)
    return _response(
        candidate,
        message,
        action,
        "autofit",
        before,
        message,
        pending.get("candidate_raw_backend_result", {}),
    )


def _semantic_evaluation(
    state: FrontendDesignState,
    intent: dict[str, Any],
    before: dict[str, float],
    operations: list[str],
) -> dict[str, Any]:
    family = intent["intent_family"]
    targets = intent.get("targets", {})
    frame = intent.get("semantic_frame") or {}
    planned_operations = _semantic_operations(intent)
    planned_names = _operation_names(planned_operations)
    applied_names = operations or planned_names
    before_area = float(before.get("footprintArea", 0))
    scores: dict[str, float] = {
        "state_preservation": 1.0,
        "site_fit": 1.0 if _site_check_for_state(state)["fits_inside_site"] else 0.2,
    }

    if "shape_selection" in planned_names or "shape_reselection" in planned_names:
        target_shape = next(
            (
                operation.get("target_shape")
                for operation in planned_operations
                if operation.get("type") in {"shape_selection", "shape_reselection"}
            ),
            targets.get("target_shape"),
        )
        if target_shape:
            scores["target_shape"] = 1.0 if state.building.buildingType == target_shape else 0.45

    if "evaluate_candidate_shapes" in planned_names:
        criteria = targets.get("criteria", [])
        scores["criteria_recognized"] = 1.0 if criteria else 0.5
        avoid_shape = targets.get("avoid_shape")
        if avoid_shape:
            scores["avoid_rejected_shape"] = 1.0 if state.building.buildingType != avoid_shape else 0.2

    if "courtyard_creation" in planned_names or "courtyard_orientation" in planned_names:
        scores["courtyard_presence"] = 1.0 if state.building.voids else 0.35
        scores["courtyard_orientation"] = 1.0 if targets.get("courtyard_orientation") else 0.65

    if "orientation_alignment" in planned_names:
        direction = targets.get("facade_orientation")
        expected = _rotation_for_direction(direction)
        scores["long_facade_alignment"] = (
            1.0 if abs((state.building.rotation_degrees - expected) % 360) < 0.001 else 0.7
        )

    if "resize_wing" in planned_names or "assign_program_to_wing" in planned_names:
        wing = _parameter_wing(str(targets.get("resolved_wing") or targets.get("wing") or "east"))
        scores["target_wing_parameter"] = 1.0 if wing in state.backend.wing_parameters else 0.65
        if before_area:
            scores["area_response"] = 1.0 if state.metrics.footprintArea >= before_area * 0.98 else 0.45

    if "area_adjustment" in planned_names:
        factor = float(frame.get("factor", intent.get("factor", 1.15)))
        if before_area:
            if factor >= 1:
                scores["area_added"] = 1.0 if state.metrics.footprintArea > before_area else 0.35
            else:
                scores["area_reduced"] = 1.0 if state.metrics.footprintArea < before_area else 0.35

    if "extend_facade" in planned_names:
        scores["facade_extension"] = 1.0 if "extend_facade" in applied_names else 0.45

    overall = round(sum(scores.values()) / max(len(scores), 1), 3)
    site_fit = _site_check_for_state(state)
    selected_tool = _primary_tool_name(planned_operations)
    evaluation = {
        "intent_family": family,
        "targets": targets,
        "operation_sequence": applied_names,
        "semantic_frame": frame,
        "scores": scores,
        "overall_score": overall,
        "tradeoff": "Rule-based v1: semantic operations are applied to the current 2D footprint, then checked for state preservation, site fit, and target response.",
        "selected_tool": selected_tool,
        "tool_parameters": _tool_parameters(planned_operations, targets),
        "preserved_constraints": copy.deepcopy(frame.get("constraints") or {}),
        "exact_result": "applied" if site_fit["fits_inside_site"] else "failed_site_fit",
        "autofit_attempted": False,
        "shape_alternatives_tested": [],
        "tool_result": {
            "final_result": "applied" if site_fit["fits_inside_site"] else "blocked",
            "site_fit": site_fit,
            "message": site_fit.get("message", ""),
        },
    }
    if frame.get("llm_trace"):
        evaluation["llm_trace"] = frame["llm_trace"]
        evaluation["design_goals"] = frame.get("design_goals", [])
        evaluation["constraints"] = frame.get("constraints", {})
        evaluation["avoid"] = frame.get("avoid", [])
        evaluation["candidate_shapes"] = frame.get("candidate_shapes", [])
        evaluation["tradeoff"] = (
            "Cloudflare LLM produced the semantic design frame; TerraPilot applied only whitelisted geometry operations "
            "and checked state preservation plus site fit."
        )
    return evaluation


def _apply_semantic_metadata(
    state: FrontendDesignState,
    intent: dict[str, Any],
    message: str,
    operations: list[str],
    before: dict[str, float],
) -> FrontendDesignState:
    evaluation = _semantic_evaluation(state, intent, before, operations)
    semantic_frame = copy.deepcopy(intent.get("semantic_frame") or {})
    if semantic_frame:
        semantic_frame["operations_applied"] = operations
    memory = {
        "last_intent_family": intent["intent_family"],
        "last_action": intent["action"],
        "target_elements": intent.get("targets", {}),
        "operation_sequence": operations,
        "semantic_frame": semantic_frame,
        "evaluation": evaluation,
    }
    if intent.get("previous_intent_family"):
        memory["previous_intent_family"] = intent["previous_intent_family"]
    state.backend.semantic_memory = memory
    state.reasoning = ReasoningState(
        message=message,
        action=intent["action"],
        intent_family=intent["intent_family"],
        target_elements=intent.get("targets", {}),
        evaluation=evaluation,
    )
    return state


def _semantic_message(intent: dict[str, Any], state: FrontendDesignState) -> str:
    family = intent["intent_family"]
    targets = intent.get("targets", {})
    operations = state.reasoning.evaluation.get("operation_sequence", [])
    score = state.reasoning.evaluation.get("overall_score", 0)
    llm_trace = state.reasoning.evaluation.get("llm_trace", {})
    llm_prefix = ""
    if llm_trace.get("called") and llm_trace.get("provider"):
        llm_prefix = f"Using the {llm_trace.get('provider')} LLM frame, "
    if family == "courtyard_facade_orientation":
        patio = targets.get("courtyard_orientation", "available")
        facade = targets.get("facade_orientation")
        facade_text = f" and aligned the long facade to {facade}" if facade else ""
        return (
            f"{llm_prefix}I interpreted this as a courtyard intent, selected a courtyard-capable shape, set the patio target to {patio}{facade_text}, "
            f"and kept the existing site/floors/style. Intent score: {score:.2f}."
        )
    if family == "wing_manipulation":
        program = targets.get("program")
        program_text = f" for the {str(program).replace('_', ' ')}" if program else ""
        return (
            f"{llm_prefix}I treated the instruction as a wing edit{program_text}, adjusted the {targets.get('wing', 'east')} wing, "
            f"and preserved the rest of the design state. Intent score: {score:.2f}."
        )
    if family == "facade_edge_manipulation":
        return (
            f"{llm_prefix}I treated the instruction as a facade/edge edit, extended the long facade response, and checked that the footprint still fits the site. "
            f"Intent score: {score:.2f}."
        )
    if family == "shape_selection_by_criteria":
        criteria = ", ".join(str(item).replace("_", " ") for item in targets.get("criteria", [])) or "the design brief"
        return (
            f"{llm_prefix}I evaluated candidate footprint families against {criteria}, avoided the simple bar option, "
            f"and selected a {state.building.buildingType} shape for this site. Intent score: {score:.2f}."
        )
    if family == "shape_reselection":
        return (
            f"{llm_prefix}I kept the current design context and selected a different shape candidate: {targets.get('target_shape', state.building.buildingType)}. "
            f"Intent score: {score:.2f}."
        )
    if family == "area_proportion":
        return (
            f"{llm_prefix}I adjusted the footprint area from the current state and preserved the building metadata. "
            f"Intent score: {score:.2f}."
        )
    if family == "architectural_tool_router":
        selected_tool = state.reasoning.evaluation.get("selected_tool", "architectural_tool")
        parameters = state.reasoning.evaluation.get("tool_parameters", {})
        parameter_text = ", ".join(
            f"{key}: {value}"
            for key, value in parameters.items()
            if key not in {"must_fit_site"}
        )
        suffix = f" ({parameter_text})" if parameter_text else ""
        return (
            f"{llm_prefix}I selected the {str(selected_tool).replace('_', ' ')} tool{suffix}, "
            f"checked site fit, and preserved the current scenario context. Intent score: {score:.2f}."
        )
    operation_text = ", ".join(str(operation).replace("_", " ") for operation in operations) or "a semantic follow-up"
    return (
        f"{llm_prefix}I used semantic memory from the previous step and applied {operation_text} without starting over. "
        f"Intent score: {score:.2f}."
    )


def _run_semantic_on_request(
    request: ShapeGenerateRequest,
    intent: dict[str, Any],
    existing: FrontendDesignState | None,
    site: SiteState | None,
    before: dict[str, float],
    iteration: int,
) -> tuple[FrontendDesignState, dict[str, Any], str]:
    planned_operations = _semantic_operations(intent)
    operations: list[str] = []

    for operation in planned_operations:
        operation_type = str(operation.get("type", ""))
        if not operation_type:
            continue

        if operation_type == "evaluate_candidate_shapes":
            operations.append("evaluate_candidate_shapes")
            continue

        if operation_type == "set_building_program":
            operations.append("set_building_program")
            continue

        if operation_type == "set_height_category":
            floors = int(operation.get("floors") or request.floors)
            request.floors = max(1, floors)
            request.height_m = request.floors * 3.3
            operations.append("set_height_category")
            continue

        if operation_type == "prioritize_directional_views":
            direction = str(operation.get("direction") or intent.get("targets", {}).get("view_direction", "south"))
            request.rotation_degrees = _rotation_for_direction(direction)
            operations.append("prioritize_directional_views")
            continue

        if operation_type == "place_access_point":
            operations.append("place_access_point")
            continue

        if operation_type == "adjust_footprint_preserve_gfa":
            factor = float(operation.get("factor", intent.get("factor", 0.82)))
            current_gfa = float(before.get("gfa", 0))
            request.area *= factor
            if operation.get("compensate_with_floors", True) and current_gfa > 0:
                request.floors = max(request.floors, math.ceil(current_gfa / max(request.area, 1)))
                request.height_m = request.floors * 3.3
            operations.append("adjust_footprint_preserve_gfa")
            continue

        if operation_type == "reselect_shape_with_constraints":
            preferred = operation.get("prefer") or intent.get("targets", {}).get("candidate_shapes") or ["H", "U", "O", "S"]
            current_type = request.building_type
            target_shape = next(
                (str(shape) for shape in preferred if str(shape) != current_type),
                "H" if current_type != "H" else "O",
            )
            request.building_type = target_shape
            request.wing_parameters = {}
            operations.append("reselect_shape_with_constraints")
            continue

        if operation_type == "shape_selection":
            target_shape = operation.get("target_shape") or intent.get("targets", {}).get("target_shape")
            if target_shape:
                request.building_type = str(target_shape)
                request.wing_parameters = {}
            operations.append("shape_selection")
            continue

        if operation_type == "shape_reselection":
            target_shape = operation.get("target_shape") or intent.get("targets", {}).get("target_shape") or "H"
            request.building_type = str(target_shape)
            request.wing_parameters = {}
            operations.append("shape_reselection")
            continue

        if operation_type == "courtyard_creation":
            if request.building_type not in {"U", "O", "S"}:
                request.building_type = str(intent.get("targets", {}).get("target_shape", "O"))
                request.wing_parameters = {}
            operations.append("courtyard_creation")
            continue

        if operation_type == "courtyard_orientation":
            if request.building_type not in {"U", "O", "S"}:
                request.building_type = str(intent.get("targets", {}).get("target_shape", "O"))
                request.wing_parameters = {}
            operations.append("courtyard_orientation")
            continue

        if operation_type == "orientation_alignment":
            request.rotation_degrees = _rotation_for_direction(
                str(operation.get("direction") or intent.get("targets", {}).get("facade_orientation", "north"))
            )
            operations.append("orientation_alignment")
            continue

        if operation_type == "assign_program_to_wing":
            operations.append("assign_program_to_wing")
            continue

        if operation_type == "resize_wing":
            target = str(
                operation.get("target")
                or operation.get("user_target")
                or intent.get("targets", {}).get("resolved_wing")
                or intent.get("targets", {}).get("wing")
                or "east"
            )
            wing = _parameter_wing(target)
            if wing in {"north", "south"} and request.building_type not in {"O", "C", "E", "F", "Z", "K", "S"}:
                request.building_type = "O"
                request.wing_parameters = {}
            factor = float(operation.get("factor", intent.get("factor", 1.15)))
            params = copy.deepcopy(request.wing_parameters)
            wing_values = copy.deepcopy(params.get(wing, {}))
            factor_key = _wing_factor_key(wing)
            current_value = float(wing_values.get(factor_key, 1.0))
            wing_values[factor_key] = max(current_value * factor, factor) if factor >= 1 else min(current_value * factor, factor)
            params[wing] = wing_values
            request.wing_parameters = params
            if factor >= 1:
                request.area *= min(max(1.0 + (factor - 1.0) * 0.65, 1.04), 1.22)
            else:
                request.area *= max(factor, 0.72)
            operations.append("resize_wing")
            continue

        if operation_type == "area_adjustment":
            factor = float(operation.get("factor", intent.get("factor", 1.15)))
            if request.building_type == "I" and factor > 1:
                request.building_type = "H"
                request.wing_parameters = {}
                operations.append("shape_selection")
            request.area *= factor
            operations.append("area_adjustment")
            continue

        if operation_type == "extend_facade":
            factor = float(operation.get("factor", intent.get("factor", 1.12)))
            request.shape_ratio = min(0.82, max(request.shape_ratio + 0.04, request.shape_ratio * min(factor, 1.18)))
            request.area *= min(max(factor, 1.04), 1.16)
            direction = operation.get("direction") or intent.get("targets", {}).get("facade_orientation")
            if direction:
                request.rotation_degrees = _rotation_for_direction(str(direction))
                operations.append("orientation_alignment")
            operations.append("extend_facade")
            continue

    if not operations:
        factor = float(intent.get("factor", 1.12))
        request.area *= factor
        operations.append("area_adjustment")

    raw = run_shape_loader(request)
    state = result_to_frontend_state(
        raw,
        request,
        "",
        intent["action"],
        iteration,
        existing=existing,
        site=site,
    )
    state = _apply_semantic_metadata(state, intent, "", operations, before)
    message = _semantic_message(intent, state)
    state.reasoning.message = message
    return state, raw, message


def _history(
    state: FrontendDesignState,
    prompt: str,
    command_type: str,
    action: str,
    before: dict[str, float],
    reasoning: str,
) -> None:
    state.history.append(HistoryEntry(
        command=prompt,
        command_type=command_type,
        action=action,
        before_metrics=before,
        after_metrics=state.metrics.model_dump(),
        reasoning=reasoning,
    ))


def _response(
    state: FrontendDesignState | None,
    message: str,
    action: str,
    command_type: str,
    before: dict[str, float],
    reasoning: str,
    raw: dict[str, Any] | None = None,
) -> dict[str, Any]:
    after = state.metrics if state else None
    before_model = type(after)(**before) if after else None
    return {
        "message": message,
        "action": action,
        "command_type": command_type,
        "state": state.model_dump() if state else None,
        "metrics_delta": metric_delta(before_model, after) if before_model and after else {},
        "reasoning": reasoning,
        "raw_backend_result": raw or {},
    }


def run_agent(prompt: str, current_state: dict[str, Any] | None) -> dict[str, Any]:
    intent = parse_prompt(prompt, current_state)
    command_type = intent["command_type"]
    action = intent["action"]

    if current_state is None:
        if command_type == "semantic_manipulation":
            if action == "llm_error":
                message = (
                    "The semantic LLM is not ready, so I could not create a design from this instruction. "
                    f"{intent.get('targets', {}).get('error', 'Check the Cloudflare configuration.')}"
                )
                return _response(None, message, action, command_type, {}, message)
            graph_result = _AGENT_GRAPH.invoke({
                "mode": "semantic",
                "prompt": prompt,
                "current_state": None,
                "iteration": 1,
                "max_iterations": 2,
                "graph_trace": [],
            })
            return graph_result["response"]
        if action != "generate":
            return _response(
                None,
                "Please create a site and building first.",
                "await_generation",
                command_type,
                {},
                "A follow-up command needs an existing DesignState.",
            )
        width = intent.get("site_width")
        depth = intent.get("site_depth")
        site = _site_from_dimensions(width, depth) if width and depth else None
        request = ShapeGenerateRequest(
            area=intent["area"],
            building_type=intent["building_type"],
            height_m=intent["height_m"],
            floors=intent["floors"],
            site_area=intent["site_area"],
            style=intent["style"],
            roof_type=intent["roof_type"],
        )
        raw = _run_shape_loader_fitted(request, site)
        message = (
            f"Created a {site.width:g} × {site.depth:g} m site and " if site else "Created a site and "
        ) + f"generated a {request.floors}-storey {request.style.lower()}."
        state = result_to_frontend_state(raw, request, message, action, site=site)
        _history(state, prompt, command_type, action, {}, message)
        return _response(state, message, action, command_type, {}, message, raw)

    state = FrontendDesignState.model_validate(current_state).model_copy(deep=True)
    before = state.metrics.model_dump()
    state.iteration += 1

    if command_type == "autofit":
        state.iteration -= 1
        return _autofit_response(
            prompt=prompt,
            action=action,
            state=state,
            before=before,
        )

    if command_type == "semantic_manipulation":
        if action == "llm_error":
            message = (
                "The semantic LLM is not ready, so I preserved the complete design state. "
                f"{intent.get('targets', {}).get('error', 'Check the Cloudflare configuration.')}"
            )
            state.iteration -= 1
            evaluation = {
                "intent_family": intent.get("intent_family"),
                "targets": intent.get("targets", {}),
                "operation_sequence": [],
                "semantic_frame": intent.get("semantic_frame", {}),
                "scores": {"state_preservation": 1.0},
                "overall_score": 1.0,
                "tradeoff": "No geometry operation was applied because the LLM configuration or response was invalid.",
            }
            trace = (intent.get("semantic_frame") or {}).get("llm_trace")
            if trace:
                evaluation["llm_trace"] = trace
            state.reasoning = ReasoningState(
                message=message,
                action=action,
                intent_family=intent.get("intent_family"),
                target_elements=intent.get("targets", {}),
                evaluation=evaluation,
            )
            _history(state, prompt, command_type, action, before, message)
            return _response(state, message, action, command_type, before, message)
        state.iteration -= 1
        graph_result = _AGENT_GRAPH.invoke({
            "mode": "semantic",
            "prompt": prompt,
            "current_state": state.model_dump(),
            "iteration": state.iteration,
            "max_iterations": 2,
            "graph_trace": [],
        })
        return graph_result["response"]

    if command_type == "new_design":
        if action == "reset":
            return _response(None, "Reset the current design.", action, command_type, before, "The user explicitly requested a reset.")
        # Explicit new project generation is allowed to replace the state.
        width = intent.get("site_width")
        depth = intent.get("site_depth")
        site = _site_from_dimensions(width, depth) if width and depth else None
        request = ShapeGenerateRequest(
            area=intent["area"], building_type=intent["building_type"],
            height_m=intent["height_m"], floors=intent["floors"],
            site_area=intent["site_area"], style=intent["style"],
            roof_type=intent["roof_type"],
        )
        raw = _run_shape_loader_fitted(request, site)
        message = "Started a new design from the supplied brief."
        new_state = result_to_frontend_state(raw, request, message, action, site=site)
        _history(new_state, prompt, command_type, action, before, message)
        return _response(new_state, message, action, command_type, before, message, raw)

    if command_type == "ui":
        state.ui.control_handle_mode = intent["mode"]
        message = (
            "Corner mode keeps every real footprint angle editable. Collinear intermediate points are either attached to their parent edge or shown if they are needed for clean geometry."
            if intent["mode"] == "corner"
            else f"Changed control handles to {intent['mode'].title()} mode without changing geometry."
        )
        state.reasoning = ReasoningState(message=message, action=action)
        _history(state, prompt, command_type, action, before, message)
        return _response(state, message, action, command_type, before, message)

    if command_type == "site":
        if action == "change_site_shape":
            state.site = _site_from_dimensions(state.site.width, state.site.depth, intent["shape"])
            message = "Changed the site to an L-shaped plot. The building, floors, style, constraints, and UI settings were preserved."
        elif action == "resize_site":
            state.site = _site_from_dimensions(
                intent["width"],
                intent["depth"],
                intent.get("shape") or state.site.shape_type,
            )
            message = f"Changed the site to {intent['width']:g} × {intent['depth']:g} m while preserving the building."
        else:
            message = "The site command was not recognized."
        state = _recalculate(state)
        state.reasoning = ReasoningState(message=message, action=action)
        _history(state, prompt, command_type, action, before, message)
        return _response(state, message, action, command_type, before, message)

    if action == "change_floors":
        old_floors = state.building.floors
        old_gfa = state.metrics.gfa
        old_height = state.metrics.height
        state.building.floors = intent["floors"]
        state.building.height_m = state.building.floorHeight * state.building.floors
        state.backend.floors = state.building.floors
        state.backend.height_m = state.building.height_m
        state = _recalculate(state)
        gfa_direction = "increased" if state.metrics.gfa >= old_gfa else "decreased"
        message = (
            f"Updated the building from {old_floors} to {state.building.floors} floors. "
            f"The site and footprint were preserved. GFA {gfa_direction} from {old_gfa:.1f} sqm "
            f"to {state.metrics.gfa:.1f} sqm, and height changed from {old_height:.1f} m "
            f"to {state.metrics.height:.1f} m."
        )
        raw = {}
    elif command_type == "constraint":
        existing_state = state
        request = _request_from_state(state)
        if action == "set_coverage":
            state.constraints.target_site_coverage = intent["coverage"]
            request.area = state.site.area * intent["coverage"]
            message = f"Stored a {intent['coverage']:.0%} site coverage target and adjusted the footprint while preserving floors, style, and site."
        elif action == "set_fsr":
            state.constraints.target_fsr = intent["fsr"]
            request.area = state.site.area * intent["fsr"] / state.building.floors
            message = f"Stored an FSR target of {intent['fsr']:.2f} and adjusted the footprint."
        else:
            state.constraints.preserve_gfa = True
            state.constraints.target_gfa = state.metrics.gfa
            request.area *= 0.82
            request.floors = max(request.floors, math.ceil(state.metrics.gfa / request.area))
            request.height_m = request.floors * state.building.floorHeight
            message = "Reduced the footprint while preserving the current GFA through additional floors."
        raw = run_shape_loader(request)
        requested_state = result_to_frontend_state(
            raw, request, message, action, state.iteration,
            existing=existing_state, site=existing_state.site,
        )
        return _guarded_geometry_response(
            prompt=prompt,
            command_type=command_type,
            action=action,
            before=before,
            existing=existing_state,
            requested_state=requested_state,
            requested_raw=raw,
            message=message,
        )
    elif action == "scale_footprint":
        existing_state = state
        request = _request_from_state(state)
        request.area *= intent["factor"]
        raw = run_shape_loader(request)
        message = "Made the footprint smaller while preserving the current site, floors, style, constraints, and UI settings."
        requested_state = result_to_frontend_state(raw, request, message, action, state.iteration, existing=existing_state, site=existing_state.site)
        return _guarded_geometry_response(
            prompt=prompt,
            command_type=command_type,
            action=action,
            before=before,
            existing=existing_state,
            requested_state=requested_state,
            requested_raw=raw,
            message=message,
        )
    elif action in {"change_shape", "rotate", "edit_control_point"}:
        existing_state = state
        request = _request_from_state(state)
        edits = list(state.backend.control_point_edits)
        if action == "change_shape":
            request.building_type = intent["building_type"]
            edits = []
            message = (
                "I regenerated the building with a simpler shape family while preserving the target area and floor count. Metrics and 3D massing have been updated."
                if intent.get("reason") == "simplify"
                else f"Changed the building to a {request.building_type} shape while preserving the site, floors, style, constraints, and UI settings."
            )
        elif action == "rotate":
            request.rotation_degrees = (request.rotation_degrees + intent["angle"]) % 360
            message = f"Rotated the building by {intent['angle']:g} degrees while preserving all other state."
        else:
            target = intent.get("target")
            if not target:
                index = intent["vertex_number"] - 1
                target = state.backend.control_points[index]["id"]
            edits.append({"target": target, "move_by_xy": intent["move_by_xy"]})
            message = f"Moved control point {target} while preserving the rest of the design."
        raw = run_shape_loader(request, edits)
        requested_state = result_to_frontend_state(
            raw, request, message, action, state.iteration,
            edits, existing=existing_state, site=existing_state.site,
        )
        return _guarded_geometry_response(
            prompt=prompt,
            command_type=command_type,
            action=action,
            before=before,
            existing=existing_state,
            requested_state=requested_state,
            requested_raw=raw,
            message=message,
        )
    elif action == "adjust_height":
        request = _request_from_state(state)
        request.height_m += intent["height_delta"]
        message = f"Increased building height to {request.height_m:.1f} m."
        raw = _run_shape_loader_fitted(request, state.site)
        state = result_to_frontend_state(raw, request, message, action, state.iteration, existing=state, site=state.site)
    else:
        raw = {}
        message = "I did not recognize that instruction, so the complete design state was preserved."
        state.iteration -= 1

    state.reasoning = ReasoningState(message=message, action=action)
    _history(state, prompt, command_type, action, before, message)
    return _response(state, message, action, command_type, before, message, raw)
