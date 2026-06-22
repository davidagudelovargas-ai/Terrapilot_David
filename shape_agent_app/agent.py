from __future__ import annotations

from dataclasses import dataclass, replace

from .geometry import (
    add_courtyard,
    change_site_to_l_shape,
    generate_basic_house,
    generate_french_house,
    move_vertex,
    rotate_house,
    stretch_wing,
)
from .metrics import calculate_metrics
from .state import DesignState, copy_design_state
from .utils import polygon_area, scale_polygon


@dataclass
class AgentResult:
    before: DesignState
    after: DesignState
    reasoning: str
    actions: list[str]
    intent: dict[str, object]


def apply_intent(intent: dict[str, object], current: DesignState) -> AgentResult:
    before = calculate_metrics(copy_design_state(current))
    action = str(intent.get("action", "unknown"))
    actions: list[str] = []

    if action == "generate_house":
        style = str(intent.get("style", "Modern house"))
        generator = generate_french_house if "french" in style.lower() else generate_basic_house
        after = generator(
            before,
            float(intent["width"]),
            float(intent["depth"]),
            int(intent["floors"]),
            style,
            str(intent.get("site_shape", "Rectangle")),
        )
        actions = ["create_site", "generate_house"]
        reasoning = (
            f"Created a {intent['width']:g} × {intent['depth']:g} m site and generated a "
            f"{intent['floors']}-storey {style.lower()}."
        )
    elif not before.has_geometry:
        return AgentResult(
            before,
            before,
            "Start by describing a site and building, for example: "
            '"Build a 2-storey French house on a 10x10m site."',
            [],
            intent,
        )
    elif action == "change_site_to_l_shape":
        after = change_site_to_l_shape(before)
        actions = ["change_site_to_l_shape"]
        reasoning = "Changed the remembered site to an L shape and refitted the building footprint."
    elif action == "add_courtyard":
        after = add_courtyard(before)
        actions = ["add_courtyard"]
        reasoning = "Introduced a courtyard to increase internal frontage and open space."
    elif action == "stretch_wing":
        after = stretch_wing(before, float(intent.get("amount", 2.0)))
        actions = ["stretch_wing"]
        reasoning = "Extended a side wing while retaining the main building volume."
    elif action == "rotate_house":
        angle = float(intent.get("angle", 20.0))
        after = rotate_house(before, angle)
        actions = ["rotate_house"]
        reasoning = f"Rotated the house by {angle:g}° without changing its floor area."
    elif action == "move_vertex":
        try:
            after = move_vertex(
                before,
                int(intent["vertex_index"]),
                float(intent["dx"]),
                float(intent["dy"]),
            )
            actions = ["move_vertex"]
            reasoning = f"Moved footprint vertex V{int(intent['vertex_index']) + 1}."
        except ValueError as error:
            after = before
            reasoning = str(error)
    elif action == "set_floors":
        floors = max(1, int(intent["floors"]))
        after = replace(before, floors=floors)
        actions = ["set_floors"]
        reasoning = f"Set the building to {floors} floors while retaining its footprint."
    elif action == "set_coverage":
        target = float(intent["coverage"])
        current_area = polygon_area(before.footprint_vertices)
        target_area = polygon_area(before.site_polygon) * target
        factor = (target_area / max(current_area, 0.01)) ** 0.5
        after = replace(before, footprint_vertices=scale_polygon(before.footprint_vertices, factor))
        actions = ["set_coverage"]
        reasoning = f"Scaled the footprint to approximately {target:.0%} site coverage."
    else:
        after = before
        reasoning = "I could not map that prompt to a geometry action. Try changing floors, rotation, a vertex, a wing, the site shape, or adding a courtyard."

    if actions:
        after = replace(after, iteration_number=before.iteration_number + 1)
    return AgentResult(before, calculate_metrics(after), reasoning, actions, intent)
