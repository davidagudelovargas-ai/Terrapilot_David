from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ApiModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="allow")


class Point2D(ApiModel):
    x: float
    y: float


class ControlPointEdit(ApiModel):
    target: str
    move_by_xy: tuple[float, float] | None = None
    move_to_xy: tuple[float, float] | None = None


class ShapeGenerateRequest(ApiModel):
    area: float = Field(gt=0)
    building_type: str = "I"
    building_depth: float = Field(default=15, gt=0)
    shape_ratio: float = Field(default=0.66, gt=0, lt=1)
    height_m: float = Field(default=9, gt=0)
    floors: int = Field(default=2, ge=1)
    location_xy: tuple[float, float] = (0, 0)
    rotation_degrees: float = 0
    wing_parameters: dict[str, dict[str, float]] = Field(default_factory=dict)
    site_area: float | None = None
    style: str = "Contemporary"
    roof_type: str = "flat"


class ShapeEditRequest(ShapeGenerateRequest):
    control_point_edits: list[ControlPointEdit] = Field(default_factory=list)


class AgentChatRequest(ApiModel):
    prompt: str
    state: dict[str, Any] | None = None
    parent_scenario_id: str | None = None


class ScenarioGenerateRequest(ApiModel):
    prompt: str
    site_geojson: dict[str, Any] | None = None
    geo_context: dict[str, Any] = Field(default_factory=dict)


class MetricSummary(ApiModel):
    siteArea: float = 0
    footprintArea: float = 0
    gfa: float = 0
    fsr: float = 0
    siteCoverage: float = 0
    openSpace: float = 0
    perimeter: float = 0
    height: float = 0


class SiteState(ApiModel):
    area: float
    width: float = 0
    depth: float = 0
    shape: str = "generated"
    shape_type: str = "rectangle"
    boundary: list[Point2D] = Field(default_factory=list)
    polygon: list[Point2D] = Field(default_factory=list)
    setbacks: dict[str, float] = Field(default_factory=dict)


class BuildingState(ApiModel):
    footprint: list[Point2D] = Field(default_factory=list)
    controlPoints: list[dict[str, Any]] = Field(default_factory=list)
    editableEdges: list[dict[str, Any]] = Field(default_factory=list)
    style: str = "Contemporary"
    buildingType: str = "I"
    floors: int = 2
    floorHeight: float = 3.3
    roofHeight: float = 0
    roofType: str = "flat"
    rotation: float = 0
    semanticProfile: dict[str, Any] = Field(default_factory=dict)
    shapeGraph: dict[str, Any] = Field(default_factory=dict)
    wingZones: list[dict[str, Any]] = Field(default_factory=list)
    voids: list[list[list[float]]] = Field(default_factory=list)
    heightSummary: dict[str, Any] = Field(default_factory=dict)
    boundary: list[Point2D] = Field(default_factory=list)
    area_target: float = 0
    height_m: float = 0
    location_xy: tuple[float, float] = (0, 0)
    rotation_degrees: float = 0


class ConstraintState(ApiModel):
    target_site_coverage: float | None = None
    target_fsr: float | None = None
    target_gfa: float | None = None
    max_height: float | None = None
    preserve_gfa: bool = False
    preserve_style: bool = True
    preserve_site_shape: bool = True


class UiState(ApiModel):
    control_handle_mode: str = "corner"
    active_view: str = "2D"
    visible_control_points: list[str] = Field(default_factory=list)


class HistoryEntry(ApiModel):
    command: str
    command_type: str
    action: str
    before_metrics: dict[str, float] = Field(default_factory=dict)
    after_metrics: dict[str, float] = Field(default_factory=dict)
    reasoning: str = ""


class BackendState(ApiModel):
    area: float
    building_type: str
    building_depth: float
    shape_ratio: float
    height_m: float
    floors: int
    wing_parameters: dict[str, dict[str, float]] = Field(default_factory=dict)
    location_xy: tuple[float, float] = (0, 0)
    rotation_degrees: float = 0
    control_points: list[dict[str, Any]] = Field(default_factory=list)
    editable_edges: list[dict[str, Any]] = Field(default_factory=list)
    semantic_profile: dict[str, Any] = Field(default_factory=dict)
    shape_graph: dict[str, Any] = Field(default_factory=dict)
    control_point_edits: list[dict[str, Any]] = Field(default_factory=list)
    raw_backend_result: dict[str, Any] = Field(default_factory=dict)
    backend_parameters: dict[str, Any] = Field(default_factory=dict)
    latest_shape_graph: dict[str, Any] = Field(default_factory=dict)
    semantic_memory: dict[str, Any] = Field(default_factory=dict)


class ReasoningState(ApiModel):
    message: str = ""
    action: str = ""
    source: str = "backend"
    intent_family: str | None = None
    target_elements: dict[str, Any] = Field(default_factory=dict)
    evaluation: dict[str, Any] = Field(default_factory=dict)


class FrontendDesignState(ApiModel):
    site: SiteState
    building: BuildingState
    metrics: MetricSummary
    backend: BackendState
    reasoning: ReasoningState
    constraints: ConstraintState = Field(default_factory=ConstraintState)
    ui: UiState = Field(default_factory=UiState)
    history: list[HistoryEntry] = Field(default_factory=list)
    iteration: int = 1
    # Compatibility fields keep the working 2D/3D components stable.
    siteWidth: float = 0
    siteDepth: float = 0
    siteShape: str = "generated"
    sitePolygon: list[Point2D] = Field(default_factory=list)
    footprint: list[Point2D] = Field(default_factory=list)
    buildingStyle: str = "Contemporary"
    buildingType: str = "I"
    floors: int = 2
    floorHeight: float = 3.3
    roofHeight: float = 0
    roofType: str = "flat"
    rotation: float = 0
