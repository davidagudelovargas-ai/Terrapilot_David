from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

try:
    from .env_config import load_project_env
    from .agent import result_to_frontend_state, run_agent, run_scenarios, run_shape_loader, scenario_from_agent_result
    from .schema import AgentChatRequest, ScenarioGenerateRequest, ShapeEditRequest, ShapeGenerateRequest
except ImportError:  # Supports `uvicorn main:app` from backend/.
    from env_config import load_project_env
    from agent import result_to_frontend_state, run_agent, run_scenarios, run_shape_loader, scenario_from_agent_result
    from schema import AgentChatRequest, ScenarioGenerateRequest, ShapeEditRequest, ShapeGenerateRequest


load_project_env()

app = FastAPI(title="TerraPilot Shape Backend", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):517\d",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True, "service": "terrapilot-shape-backend"}


@app.post("/api/shape/generate")
def generate_shape(request: ShapeGenerateRequest) -> dict[str, Any]:
    result = run_shape_loader(request)
    state = result_to_frontend_state(
        result,
        request,
        "Generated architectural shape using David's shape library.",
        "generate_shape",
    )
    return {
        **result,
        "metrics": state.metrics.model_dump(),
        "state": state.model_dump(),
    }


@app.post("/api/shape/edit-control-point")
def edit_control_point(request: ShapeEditRequest) -> dict[str, Any]:
    edits = [edit.model_dump(exclude_none=True) for edit in request.control_point_edits]
    try:
        result = run_shape_loader(request, edits)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    state = result_to_frontend_state(
        result,
        request,
        "Updated the selected semantic control point.",
        "edit_control_point",
        control_point_edits=edits,
    )
    return {
        **result,
        "metrics": state.metrics.model_dump(),
        "state": state.model_dump(),
    }


@app.post("/api/agent/chat")
def agent_chat(request: AgentChatRequest) -> dict[str, Any]:
    try:
        result = run_agent(request.prompt, request.state)
        if request.parent_scenario_id and result.get("state"):
            result["derived_scenario"] = scenario_from_agent_result(
                result,
                scenario_id=f"{request.parent_scenario_id}-iter-{result['state']['iteration']}",
                name=f"Iteration {result['state']['iteration']}",
                strategy="cli_rework",
                status="derived",
                parent_scenario_id=request.parent_scenario_id,
            )
        return result
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/api/agent/scenarios")
def agent_scenarios(request: ScenarioGenerateRequest) -> dict[str, Any]:
    try:
        return run_scenarios(request.prompt, request.site_geojson, request.geo_context)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
