from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field


Point = tuple[float, float]


@dataclass
class DesignState:
    site_width: float = 0.0
    site_depth: float = 0.0
    site_shape: str = ""
    site_polygon: list[Point] = field(default_factory=list)
    building_style: str = ""
    building_type: str = ""
    floors: int = 0
    floor_height: float = 3.3
    roof_height: float = 0.0
    roof_type: str = ""
    footprint_vertices: list[Point] = field(default_factory=list)
    courtyard_area: float = 0.0
    rotation: float = 0.0
    iteration_number: int = 0
    site_area: float = 0.0
    footprint_area: float = 0.0
    gfa: float = 0.0
    fsr: float = 0.0
    site_coverage: float = 0.0
    open_space: float = 0.0
    perimeter: float = 0.0
    compactness: float = 0.0
    daylight_score: float = 0.0
    overall_score: float = 0.0
    height: float = 0.0
    design_notes: list[str] = field(default_factory=list)

    @property
    def has_geometry(self) -> bool:
        return bool(self.site_polygon and self.footprint_vertices)


def initialize_design_state() -> DesignState:
    """Return an intentionally empty design state."""
    return DesignState()


def copy_design_state(state: DesignState) -> DesignState:
    return copy.deepcopy(state)


def design_state_to_dict(state: DesignState) -> dict[str, object]:
    return asdict(state)
