"""TerraPilot conversational shape manipulation prototype.

Run:
    pip install streamlit plotly numpy
    streamlit run shape_agent_mvp.py
"""

from __future__ import annotations

import copy
import math
import re
from dataclasses import asdict, dataclass, field, replace
from typing import Callable

import numpy as np
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots


# =============================================================================
# Data model and geometry utilities
# =============================================================================


@dataclass
class ShapeState:
    """The persistent architectural design state edited by the agent."""

    shape_type: str = "L"
    vertices: list[tuple[float, float]] = field(default_factory=list)
    length: float = 42.0
    width: float = 30.0
    depth: float = 14.0
    height: float = 10.5
    floors: int = 3
    rotation: float = 0.0
    courtyard_ratio: float = 0.28
    compactness: float = 0.0
    position_x: float = 0.0
    position_y: float = 0.0
    area: float = 0.0
    perimeter: float = 0.0
    daylight_score: float = 0.0
    openness_score: float = 0.0
    height_score: float = 0.0
    overall_score: float = 0.0


@dataclass
class AgentResult:
    prompt: str
    intent: str
    actions: list[str]
    reasoning: list[str]
    before: ShapeState
    after: ShapeState


Action = tuple[str, Callable[[ShapeState], tuple[ShapeState, str]]]


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def polygon_area(vertices: list[tuple[float, float]]) -> float:
    points = np.asarray(vertices, dtype=float)
    return abs(
        float(
            np.dot(points[:, 0], np.roll(points[:, 1], -1))
            - np.dot(points[:, 1], np.roll(points[:, 0], -1))
        )
        / 2.0
    )


def signed_polygon_area(vertices: list[tuple[float, float]]) -> float:
    points = np.asarray(vertices, dtype=float)
    return float(
        np.dot(points[:, 0], np.roll(points[:, 1], -1))
        - np.dot(points[:, 1], np.roll(points[:, 0], -1))
    ) / 2.0


def polygon_perimeter(vertices: list[tuple[float, float]]) -> float:
    points = np.asarray(vertices, dtype=float)
    segments = points - np.roll(points, 1, axis=0)
    return float(np.linalg.norm(segments, axis=1).sum())


def update_dimensions(state: ShapeState) -> ShapeState:
    xs = [point[0] for point in state.vertices]
    ys = [point[1] for point in state.vertices]
    length = max(xs) - min(xs)
    width = max(ys) - min(ys)
    return replace(state, length=length, width=width, depth=min(length, width))


def evaluate_shape(
    state: ShapeState,
    previous_state: ShapeState | None = None,
    intent: str = "",
) -> ShapeState:
    """Recompute geometric and design-performance metrics from the polygon."""

    state = update_dimensions(state)
    area = polygon_area(state.vertices)
    perimeter = polygon_perimeter(state.vertices)
    compactness = clamp(4.0 * math.pi * area / max(perimeter**2, 0.001), 0.0, 1.0)

    diagonal = abs((state.rotation % 90.0) - 45.0)
    orientation_score = 100.0 * (1.0 - diagonal / 45.0)
    depth_score = 100.0 * (1.0 - clamp((state.depth - 9.0) / 28.0, 0.0, 1.0))
    court_score = 100.0 * clamp(state.courtyard_ratio / 0.55, 0.0, 1.0)
    daylight = 0.38 * orientation_score + 0.34 * depth_score + 0.28 * court_score

    porosity = 100.0 * (1.0 - compactness)
    openness = 0.58 * porosity + 0.42 * court_score

    height_score = 100.0 * clamp((state.height - 7.0) / 35.0, 0.0, 1.0)
    if (
        previous_state is not None
        and state.height > previous_state.height
        and "height" in intent.lower()
    ):
        height_score += 24.0
    height_score = clamp(height_score, 0.0, 100.0)
    overall = 0.44 * daylight + 0.36 * openness + 0.20 * height_score

    return replace(
        state,
        area=round(area, 1),
        perimeter=round(perimeter, 1),
        compactness=round(compactness, 3),
        daylight_score=round(clamp(daylight, 0.0, 100.0), 1),
        openness_score=round(clamp(openness, 0.0, 100.0), 1),
        height_score=round(height_score, 1),
        overall_score=round(clamp(overall, 0.0, 100.0), 1),
    )


# =============================================================================
# Shape generators
# =============================================================================


def create_l_shape(floors: int = 3) -> ShapeState:
    vertices = [(-21, -15), (21, -15), (21, -5), (-7, -5), (-7, 15), (-21, 15)]
    return evaluate_shape(
        ShapeState(
            shape_type="L",
            vertices=vertices,
            floors=floors,
            height=floors * 3.5,
            courtyard_ratio=0.28,
        )
    )


def create_u_shape(floors: int = 3) -> ShapeState:
    # Open to the north; the central indentation reads as a courtyard.
    vertices = [
        (-24, -18),
        (24, -18),
        (24, 18),
        (12, 18),
        (12, -5),
        (-12, -5),
        (-12, 18),
        (-24, 18),
    ]
    return evaluate_shape(
        ShapeState(
            shape_type="U",
            vertices=vertices,
            floors=floors,
            height=floors * 3.5,
            courtyard_ratio=0.38,
        )
    )


def create_bar_shape(floors: int = 3) -> ShapeState:
    vertices = [(-28, -7), (28, -7), (28, 7), (-28, 7)]
    return evaluate_shape(
        ShapeState(
            shape_type="Bar",
            vertices=vertices,
            floors=floors,
            height=floors * 3.5,
            courtyard_ratio=0.04,
        )
    )


def create_tower_shape(floors: int = 10) -> ShapeState:
    vertices = [(-10, -10), (10, -10), (10, 10), (-10, 10)]
    return evaluate_shape(
        ShapeState(
            shape_type="Tower",
            vertices=vertices,
            floors=floors,
            height=floors * 3.5,
            courtyard_ratio=0.02,
        )
    )


# =============================================================================
# Shape manipulation tools
# =============================================================================


def move_vertex(
    state: ShapeState,
    vertex_index: int,
    delta_x: float,
    delta_y: float,
) -> tuple[ShapeState, str]:
    vertices = list(state.vertices)
    if not 0 <= vertex_index < len(vertices):
        return state, f"Vertex {vertex_index + 1} does not exist."
    x, y = vertices[vertex_index]
    vertices[vertex_index] = (x + delta_x, y + delta_y)
    updated = replace(state, vertices=vertices)
    return updated, (
        f"Moved vertex {vertex_index + 1} by "
        f"({delta_x:+.1f}, {delta_y:+.1f}) m."
    )


def stretch_left_wing(state: ShapeState) -> tuple[ShapeState, str]:
    min_x = min(x for x, _ in state.vertices)
    threshold = min_x + state.length * 0.28
    vertices = [(x - 5.0 if x <= threshold else x, y) for x, y in state.vertices]
    return replace(state, vertices=vertices), "Extended the left wing 5 m along the X axis."


def stretch_right_wing(state: ShapeState) -> tuple[ShapeState, str]:
    max_x = max(x for x, _ in state.vertices)
    threshold = max_x - state.length * 0.28
    vertices = [(x + 5.0 if x >= threshold else x, y) for x, y in state.vertices]
    return replace(state, vertices=vertices), "Extended the right wing 5 m along the X axis."


def stretch_shape(state: ShapeState) -> tuple[ShapeState, str]:
    points = np.asarray(state.vertices, dtype=float)
    centre_x = float(points[:, 0].mean())
    vertices = [((x - centre_x) * 1.16 + centre_x, y) for x, y in state.vertices]
    return replace(state, vertices=vertices), "Stretched the full mass 16% along its long axis."


def reduce_depth(state: ShapeState) -> tuple[ShapeState, str]:
    points = np.asarray(state.vertices, dtype=float)
    centre_y = float(points[:, 1].mean())
    vertices = [(x, (y - centre_y) * 0.86 + centre_y) for x, y in state.vertices]
    return replace(state, vertices=vertices), "Reduced the footprint depth by 14%."


def increase_height(state: ShapeState) -> tuple[ShapeState, str]:
    updated = replace(state, floors=state.floors + 2, height=state.height + 7.0)
    return updated, "Added two floors while preserving the current footprint."


def enlarge_courtyard(state: ShapeState) -> tuple[ShapeState, str]:
    vertices = list(state.vertices)
    if state.shape_type == "U" and len(vertices) >= 8:
        # Pull the two inner courtyard walls away from the centre.
        for index in (3, 4):
            x, y = vertices[index]
            vertices[index] = (x + 2.5, y)
        for index in (5, 6):
            x, y = vertices[index]
            vertices[index] = (x - 2.5, y)
    elif state.shape_type == "L" and len(vertices) >= 6:
        x3, y3 = vertices[3]
        x4, y4 = vertices[4]
        vertices[3] = (x3 - 3.0, y3)
        vertices[4] = (x4 - 3.0, y4)
    else:
        # Rectangular types become less compact through a central-axis stretch.
        temp, _ = stretch_shape(state)
        vertices = temp.vertices
    updated = replace(
        state,
        vertices=vertices,
        courtyard_ratio=clamp(state.courtyard_ratio + 0.10, 0.0, 0.65),
    )
    return updated, "Enlarged the courtyard void and increased exposed inner facade."


def open_courtyard(state: ShapeState) -> tuple[ShapeState, str]:
    updated, _ = enlarge_courtyard(state)
    return (
        replace(updated, courtyard_ratio=clamp(updated.courtyard_ratio + 0.05, 0.0, 0.68)),
        "Opened the courtyard further to create a clearer connection to the exterior.",
    )


def rotate_shape(state: ShapeState, angle: float) -> tuple[ShapeState, str]:
    updated = replace(state, rotation=(state.rotation + angle) % 360.0)
    return updated, f"Rotated the building by {angle:g}° to {updated.rotation:g}°."


def move_shape(
    state: ShapeState, distance: float, direction: str
) -> tuple[ShapeState, str]:
    vectors = {
        "left": (-1, 0),
        "west": (-1, 0),
        "right": (1, 0),
        "east": (1, 0),
        "up": (0, 1),
        "north": (0, 1),
        "down": (0, -1),
        "south": (0, -1),
    }
    dx, dy = vectors.get(direction.lower(), (1, 0))
    updated = replace(
        state,
        position_x=state.position_x + dx * distance,
        position_y=state.position_y + dy * distance,
    )
    return updated, f"Moved the building {distance:g} m {direction}."


def pull_north_east_corner(state: ShapeState) -> tuple[ShapeState, str]:
    index = max(
        range(len(state.vertices)),
        key=lambda i: state.vertices[i][0] + state.vertices[i][1],
    )
    updated, _ = move_vertex(state, index, 4.0, 4.0)
    return updated, f"Pulled north-east vertex {index + 1} outward by 4 m."


# =============================================================================
# Rule-based conversational agent
# =============================================================================


def extract_number(text: str, default: float) -> float:
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    return abs(float(match.group())) if match else default


def extract_floors(text: str, default: int) -> int:
    match = re.search(r"(\d+)\s*(?:floors?|storeys?|stories?)", text)
    return max(1, int(match.group(1))) if match else default


def interpret_prompt(
    prompt: str, state: ShapeState
) -> tuple[str, list[Action], list[str]]:
    """Map natural language to one or more architectural editing operations."""

    text = prompt.lower().strip()

    # Shape generation requests intentionally replace the current form.
    if any(word in text for word in ("create", "generate", "start", "make")):
        if re.search(r"\bu[\s-]?shape\b", text) or "courtyard building" in text:
            floors = extract_floors(text, 3)
            return (
                "Generate a U-shaped courtyard building",
                [("Create U shape", lambda _s, f=floors: (create_u_shape(f), f"Generated a U shape with {f} floors."))],
                ["A U footprint frames a protected courtyard while keeping one side open."],
            )
        if re.search(r"\bl[\s-]?shape\b", text):
            floors = extract_floors(text, 3)
            return (
                "Generate an L-shaped building",
                [("Create L shape", lambda _s, f=floors: (create_l_shape(f), f"Generated an L shape with {f} floors."))],
                ["The L footprint creates two wings and a clear external court."],
            )
        if "tower" in text:
            floors = extract_floors(text, 10)
            return (
                "Generate a compact tower",
                [("Create tower", lambda _s, f=floors: (create_tower_shape(f), f"Generated a compact tower with {f} floors."))],
                ["A compact square plate minimizes envelope and supports vertical development."],
            )
        if "bar" in text or "linear" in text:
            floors = extract_floors(text, 3)
            return (
                "Generate a linear bar building",
                [("Create bar", lambda _s, f=floors: (create_bar_shape(f), f"Generated a bar building with {f} floors."))],
                ["A shallow linear plate gives rooms strong facade access and a legible axis."],
            )

    if "daylight" in text or "sunlight" in text or "more light" in text:
        target_delta = 45.0 - (state.rotation % 90.0)
        return (
            "Improve daylight access",
            [
                ("Rotate toward 45°", lambda s, a=target_delta: rotate_shape(s, a)),
                ("Reduce depth", reduce_depth),
                ("Open courtyard", open_courtyard),
            ],
            ["The agent combines orientation, a shallower plate, and more inner facade exposure."],
        )

    if "stretch the left" in text or "extend the left" in text:
        return (
            "Extend the left wing",
            [("Stretch left wing", stretch_left_wing)],
            ["Only vertices on the left side move, preserving the rest of the design."],
        )

    if "stretch the right" in text or "extend the right" in text:
        return (
            "Extend the right wing",
            [("Stretch right wing", stretch_right_wing)],
            ["Only vertices on the right side move, preserving the rest of the design."],
        )

    if "north-east" in text or "northeast" in text:
        return (
            "Sculpt the north-east corner",
            [("Pull north-east corner", pull_north_east_corner)],
            ["The most north-easterly vertex is identified spatially and moved outward."],
        )

    vertex_match = re.search(r"(?:move\s+)?vertex\s+(\d+)", text)
    if vertex_match:
        display_index = int(vertex_match.group(1))
        distance = extract_number(text[vertex_match.end() :], 3.0)
        direction_match = re.search(r"\b(left|right|up|down|north|south)\b", text)
        direction = direction_match.group(1) if direction_match else "left"
        vectors = {
            "left": (-distance, 0.0),
            "right": (distance, 0.0),
            "up": (0.0, distance),
            "north": (0.0, distance),
            "down": (0.0, -distance),
            "south": (0.0, -distance),
        }
        dx, dy = vectors[direction]
        return (
            f"Move vertex {display_index}",
            [
                (
                    f"Move vertex {display_index} {direction}",
                    lambda s, i=display_index - 1, x=dx, y=dy: move_vertex(s, i, x, y),
                )
            ],
            ["The numbered polygon vertex is edited directly without regenerating the footprint."],
        )

    if "courtyard" in text and any(word in text for word in ("larger", "bigger", "enlarge")):
        return (
            "Enlarge the courtyard",
            [("Enlarge courtyard", enlarge_courtyard)],
            ["Inner courtyard edges move outward, subtracting mass and increasing porosity."],
        )

    if "open the courtyard" in text or "more open" in text:
        return (
            "Open the courtyard",
            [("Open courtyard", open_courtyard)],
            ["The courtyard is widened to strengthen openness and daylight access."],
        )

    if "reduce" in text and "depth" in text:
        return (
            "Reduce floor-plate depth",
            [("Reduce depth", reduce_depth)],
            ["All Y coordinates contract around the footprint centre."],
        )

    if "taller" in text or "increase height" in text or "more floors" in text:
        return (
            "Increase building height",
            [("Add two floors", increase_height)],
            ["Vertical capacity increases while every footprint vertex remains fixed."],
        )

    if "too compact" in text or "less compact" in text:
        return (
            "Make the form less compact",
            [("Stretch mass", stretch_shape), ("Enlarge courtyard", enlarge_courtyard)],
            ["The mass lengthens and its void expands, reducing geometric compactness."],
        )

    if "rotate" in text or "turn" in text:
        angle = extract_number(text, 15.0)
        if any(word in text for word in ("counterclockwise", "anticlockwise", "anti-clockwise")):
            angle *= -1
        return (
            "Reorient the building",
            [(f"Rotate {angle:g}°", lambda s, a=angle: rotate_shape(s, a))],
            ["The requested angle is added to the current orientation."],
        )

    if "move" in text or "shift" in text:
        distance = extract_number(text, 5.0)
        match = re.search(r"\b(left|right|up|down|north|south|east|west)\b", text)
        direction = match.group(1) if match else "right"
        return (
            "Reposition the building",
            [(f"Move {distance:g} m {direction}", lambda s, d=distance, w=direction: move_shape(s, d, w))],
            ["The entire footprint translates; its vertices and proportions are preserved."],
        )

    return (
        "Conservative form refinement",
        [("Stretch mass", stretch_shape)],
        ["No exact phrase matched, so the agent applies a modest, reversible proportional edit."],
    )


def run_agent(current: ShapeState, prompt: str) -> AgentResult:
    before = evaluate_shape(copy.deepcopy(current))
    intent, actions, reasoning = interpret_prompt(prompt, before)
    working = copy.deepcopy(before)
    action_names: list[str] = []
    explanations = list(reasoning)
    for action_name, action in actions:
        working, explanation = action(working)
        action_names.append(action_name)
        explanations.append(explanation)
    after = evaluate_shape(working, previous_state=before, intent=intent)
    return AgentResult(prompt, intent, action_names, explanations, before, after)


# =============================================================================
# Polygon triangulation and Plotly massing
# =============================================================================


def point_in_triangle(point: np.ndarray, a: np.ndarray, b: np.ndarray, c: np.ndarray) -> bool:
    def sign(p1: np.ndarray, p2: np.ndarray, p3: np.ndarray) -> float:
        return float((p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1]))

    d1, d2, d3 = sign(point, a, b), sign(point, b, c), sign(point, c, a)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


def triangulate_polygon(vertices: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Ear-clipping triangulation for the simple concave footprints used here."""

    points = np.asarray(vertices, dtype=float)
    remaining = list(range(len(vertices)))
    if signed_polygon_area(vertices) < 0:
        remaining.reverse()
    triangles: list[tuple[int, int, int]] = []
    guard = 0
    while len(remaining) > 3 and guard < len(vertices) ** 2:
        ear_found = False
        for position, current in enumerate(remaining):
            previous = remaining[position - 1]
            following = remaining[(position + 1) % len(remaining)]
            a, b, c = points[previous], points[current], points[following]
            cross = np.cross(b - a, c - b)
            if cross <= 1e-8:
                continue
            if any(
                point_in_triangle(points[index], a, b, c)
                for index in remaining
                if index not in (previous, current, following)
            ):
                continue
            triangles.append((previous, current, following))
            remaining.pop(position)
            ear_found = True
            break
        if not ear_found:
            break
        guard += 1
    if len(remaining) == 3:
        triangles.append(tuple(remaining))
    return triangles


def transformed_vertices(state: ShapeState) -> np.ndarray:
    points = np.asarray(state.vertices, dtype=float)
    angle = math.radians(state.rotation)
    matrix = np.array([[math.cos(angle), -math.sin(angle)], [math.sin(angle), math.cos(angle)]])
    return points @ matrix.T + np.array([state.position_x, state.position_y])


def massing_mesh(state: ShapeState) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[int], list[int], list[int]]:
    plan = transformed_vertices(state)
    count = len(plan)
    x = np.concatenate([plan[:, 0], plan[:, 0]])
    y = np.concatenate([plan[:, 1], plan[:, 1]])
    z = np.concatenate([np.zeros(count), np.full(count, state.height)])
    triangles = triangulate_polygon(state.vertices)
    faces: list[tuple[int, int, int]] = []
    for a, b, c in triangles:
        faces.append((a, c, b))  # bottom
        faces.append((a + count, b + count, c + count))  # roof
    for index in range(count):
        following = (index + 1) % count
        faces.extend(
            [
                (index, following, following + count),
                (index, following + count, index + count),
            ]
        )
    i, j, k = zip(*faces)
    return x, y, z, list(i), list(j), list(k)


def add_massing(fig: go.Figure, state: ShapeState, column: int, color: str, label: str) -> None:
    x, y, z, i, j, k = massing_mesh(state)
    fig.add_trace(
        go.Mesh3d(
            x=x,
            y=y,
            z=z,
            i=i,
            j=j,
            k=k,
            color=color,
            opacity=0.93,
            flatshading=True,
            lighting=dict(ambient=0.52, diffuse=0.75, specular=0.18, roughness=0.8),
            lightposition=dict(x=70, y=50, z=110),
            name=label,
            hovertemplate=(
                f"<b>{label}: {state.shape_type}</b><br>"
                f"Area: {state.area:.1f} m²<br>Height: {state.height:.1f} m"
                "<extra></extra>"
            ),
            showlegend=False,
        ),
        row=1,
        col=column,
    )
    plan = transformed_vertices(state)
    labels = [f"V{index + 1}" for index in range(len(plan))]
    fig.add_trace(
        go.Scatter3d(
            x=plan[:, 0],
            y=plan[:, 1],
            z=np.full(len(plan), state.height + 0.7),
            mode="markers+text",
            marker=dict(size=5, color="#17202A", line=dict(color="white", width=1)),
            text=labels,
            textposition="top center",
            textfont=dict(size=11, color="#17202A"),
            hovertemplate="%{text}<br>X: %{x:.1f}<br>Y: %{y:.1f}<extra></extra>",
            showlegend=False,
        ),
        row=1,
        col=column,
    )


def comparison_figure(before: ShapeState, after: ShapeState) -> go.Figure:
    fig = make_subplots(
        rows=1,
        cols=2,
        specs=[[{"type": "scene"}, {"type": "scene"}]],
        subplot_titles=("<b>BEFORE</b>", "<b>AFTER</b>"),
        horizontal_spacing=0.025,
    )
    add_massing(fig, before, 1, "#9AA3B2", "Before")
    add_massing(fig, after, 2, "#F2673A", "After")
    extent = max(
        before.length,
        before.width,
        after.length,
        after.width,
        abs(before.position_x) + 25,
        abs(after.position_x) + 25,
    ) * 0.72
    max_height = max(before.height, after.height) * 1.35
    scene = dict(
        xaxis=dict(range=[-extent, extent], title="X", showbackground=True, backgroundcolor="#F7F8FA"),
        yaxis=dict(range=[-extent, extent], title="Y", showbackground=True, backgroundcolor="#F7F8FA"),
        zaxis=dict(range=[0, max_height], title="Height", showbackground=True, backgroundcolor="#F7F8FA"),
        aspectmode="manual",
        aspectratio=dict(x=1, y=1, z=0.72),
        camera=dict(eye=dict(x=1.45, y=1.55, z=1.25)),
    )
    fig.update_layout(
        scene=scene,
        scene2=scene,
        height=570,
        margin=dict(l=0, r=0, t=48, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def plan_figure(state: ShapeState, selected_vertex: int) -> go.Figure:
    plan = transformed_vertices(state)
    closed = np.vstack([plan, plan[0]])
    colors = ["#17202A"] * len(plan)
    colors[selected_vertex] = "#F2673A"
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=closed[:, 0],
            y=closed[:, 1],
            fill="toself",
            fillcolor="rgba(242,103,58,0.16)",
            line=dict(color="#F2673A", width=3),
            hoverinfo="skip",
            showlegend=False,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=plan[:, 0],
            y=plan[:, 1],
            mode="markers+text",
            marker=dict(size=11, color=colors, line=dict(color="white", width=2)),
            text=[f"V{i + 1}" for i in range(len(plan))],
            textposition="top center",
            hovertemplate="%{text}<br>X: %{x:.1f}<br>Y: %{y:.1f}<extra></extra>",
            showlegend=False,
        )
    )
    fig.update_layout(
        height=330,
        margin=dict(l=10, r=10, t=20, b=10),
        xaxis=dict(scaleanchor="y", scaleratio=1, gridcolor="#E2E4E8", zeroline=False),
        yaxis=dict(gridcolor="#E2E4E8", zeroline=False),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#F8F8F6",
    )
    return fig


# =============================================================================
# Streamlit interface
# =============================================================================


st.set_page_config(
    page_title="TerraPilot Shape Agent",
    page_icon="◩",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stApp { background: #F3F2EE; color: #17202A; }
    .block-container { max-width: 1520px; padding-top: 1.8rem; }
    h1 { letter-spacing: -0.045em; margin-bottom: 0; }
    h2, h3 { letter-spacing: -0.025em; }
    .eyebrow { color:#F2673A; font-size:.72rem; font-weight:800;
        letter-spacing:.16em; text-transform:uppercase; }
    .subtitle { color:#68707C; font-size:1.05rem; margin-top:-.3rem; }
    .agent-card { background:white; border:1px solid #E2E0DA; border-radius:14px;
        padding:1rem 1.1rem; min-height:112px; box-shadow:0 10px 30px rgba(24,31,38,.035); }
    .card-label { color:#737B86; font-size:.68rem; font-weight:800;
        letter-spacing:.13em; text-transform:uppercase; margin-bottom:.35rem; }
    .card-value { font-size:1.05rem; font-weight:720; line-height:1.35; }
    .flow { color:#737B86; font-size:.82rem; letter-spacing:.03em; }
    div[data-testid="stMetric"] { background:white; border:1px solid #E2E0DA;
        border-radius:12px; padding:.7rem .85rem; }
    div[data-testid="stButton"] button { border-radius:999px; }
    div[data-testid="stChatMessage"] { background:white; border:1px solid #E5E3DE;
        border-radius:14px; padding:.25rem .6rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def initial_result(state: ShapeState) -> AgentResult:
    return AgentResult(
        prompt="",
        intent="Ready to sculpt",
        actions=[],
        reasoning=["Create a new mass or give feedback on the current L-shaped starting point."],
        before=state,
        after=state,
    )


if "shape_state" not in st.session_state:
    st.session_state.shape_state = create_l_shape(3)
if "last_result" not in st.session_state:
    st.session_state.last_result = initial_result(st.session_state.shape_state)
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "prompt_input" not in st.session_state:
    st.session_state.prompt_input = "Create an L shape building with 3 floors"
if "iteration" not in st.session_state:
    st.session_state.iteration = 0


def reset_app() -> None:
    state = create_l_shape(3)
    st.session_state.shape_state = state
    st.session_state.last_result = initial_result(state)
    st.session_state.chat_history = []
    st.session_state.prompt_input = "Create an L shape building with 3 floors"
    st.session_state.iteration = 0


def commit_result(result: AgentResult) -> None:
    st.session_state.last_result = result
    st.session_state.shape_state = result.after
    st.session_state.iteration += 1
    st.session_state.chat_history.append(
        {
            "prompt": result.prompt,
            "intent": result.intent,
            "actions": result.actions,
            "reasoning": result.reasoning,
            "score": result.after.overall_score,
        }
    )


# Sidebar: persistent state plus direct vertex editing.
with st.sidebar:
    st.markdown('<div class="eyebrow">Direct geometry control</div>', unsafe_allow_html=True)
    st.markdown("## Vertex editor")
    current = st.session_state.shape_state
    selected = st.selectbox(
        "Select footprint vertex",
        options=list(range(len(current.vertices))),
        format_func=lambda index: f"Vertex {index + 1}",
    )
    vertex_x, vertex_y = current.vertices[selected]
    st.plotly_chart(plan_figure(current, selected), use_container_width=True, config={"displayModeBar": False})
    st.caption(f"Local coordinate: X {vertex_x:.1f} m · Y {vertex_y:.1f} m")
    delta_x = st.slider("Move selected vertex in X", -12.0, 12.0, 0.0, 0.5)
    delta_y = st.slider("Move selected vertex in Y", -12.0, 12.0, 0.0, 0.5)
    if st.button("Apply vertex move", type="primary", use_container_width=True):
        before = copy.deepcopy(current)
        edited, explanation = move_vertex(current, selected, delta_x, delta_y)
        after = evaluate_shape(edited, previous_state=before, intent="Direct vertex edit")
        result = AgentResult(
            prompt=f"Move vertex {selected + 1} by ({delta_x:+.1f}, {delta_y:+.1f}) m",
            intent="Direct vertex-level manipulation",
            actions=[f"Move vertex {selected + 1}"],
            reasoning=[
                "The selected footprint coordinate was edited directly.",
                explanation,
            ],
            before=before,
            after=after,
        )
        commit_result(result)
        st.rerun()

    st.divider()
    st.markdown("### Current shape")
    st.caption(f"Iteration {st.session_state.iteration} · {current.shape_type} mass")
    st.metric("Overall score", f"{current.overall_score:.1f}")
    st.markdown(
        f"""
        - **Vertices:** {len(current.vertices)}
        - **Floors:** {current.floors}
        - **Height:** {current.height:.1f} m
        - **Rotation:** {current.rotation:.1f}°
        - **Position:** ({current.position_x:.1f}, {current.position_y:.1f}) m
        """
    )
    with st.expander("Raw design state"):
        st.json(asdict(current))
    st.button("↺ Reset conversation", on_click=reset_app, use_container_width=True)


header, iteration_col = st.columns([5, 1])
with header:
    st.markdown('<div class="eyebrow">Conversational architectural editor</div>', unsafe_allow_html=True)
    st.title("TerraPilot Shape Agent")
    st.markdown('<div class="subtitle">Sculpt building massing through language and vertex-level control</div>', unsafe_allow_html=True)
with iteration_col:
    st.write("")
    st.metric("Design iteration", st.session_state.iteration)

st.markdown(
    '<div class="flow">USER PROMPT &nbsp;→&nbsp; DESIGN INTENT &nbsp;→&nbsp; '
    'MANIPULATION STRATEGY &nbsp;→&nbsp; GEOMETRY &nbsp;→&nbsp; METRICS</div>',
    unsafe_allow_html=True,
)

st.markdown("#### Start a form or continue sculpting")
sample_prompts = [
    "Create an L shape building with 3 floors",
    "Create a U shape courtyard building",
    "Create a compact tower",
    "Create a bar building",
    "I want more daylight",
    "It feels too compact",
    "Make it taller",
    "Stretch the left wing",
    "Make the courtyard larger",
    "Reduce the depth",
    "Pull the north-east corner outward",
    "Move vertex 2 to the left",
]
sample_rows = [st.columns(4), st.columns(4), st.columns(4)]
for index, sample in enumerate(sample_prompts):
    if sample_rows[index // 4][index % 4].button(sample, key=f"sample_{index}", use_container_width=True):
        st.session_state.prompt_input = sample

prompt_col, button_col = st.columns([6, 1])
with prompt_col:
    prompt = st.text_input(
        "Architectural instruction",
        key="prompt_input",
        label_visibility="collapsed",
        placeholder="Create a U shape, stretch a wing, move a vertex…",
    )
with button_col:
    run_clicked = st.button("Run Agent →", type="primary", use_container_width=True)

if run_clicked:
    if prompt.strip():
        commit_result(run_agent(st.session_state.shape_state, prompt))
    else:
        st.warning("Describe a shape or manipulation first.")

result: AgentResult = st.session_state.last_result

st.divider()
intent_col, strategy_col, reasoning_col = st.columns([1.2, 1.5, 2.3])
with intent_col:
    st.markdown(
        f'<div class="agent-card"><div class="card-label">Understood intent</div>'
        f'<div class="card-value">{result.intent}</div></div>',
        unsafe_allow_html=True,
    )
with strategy_col:
    action_text = "<br>".join(f"→ {item}" for item in result.actions) or "Waiting for an instruction"
    st.markdown(
        f'<div class="agent-card"><div class="card-label">Selected strategy</div>'
        f'<div class="card-value">{action_text}</div></div>',
        unsafe_allow_html=True,
    )
with reasoning_col:
    st.markdown(
        f'<div class="agent-card"><div class="card-label">Agent reasoning</div>'
        f'<div>{" ".join(result.reasoning)}</div></div>',
        unsafe_allow_html=True,
    )

st.markdown("### Geometry transformation")
st.plotly_chart(
    comparison_figure(result.before, result.after),
    use_container_width=True,
    config={"displaylogo": False, "scrollZoom": True},
)

st.markdown("### Updated design metrics")
metrics = [
    ("Area", "area", " m²"),
    ("Perimeter", "perimeter", " m"),
    ("Height", "height", " m"),
    ("Compactness", "compactness", ""),
    ("Courtyard", "courtyard_ratio", ""),
    ("Daylight", "daylight_score", ""),
    ("Openness", "openness_score", ""),
    ("Overall", "overall_score", ""),
]
metric_columns = st.columns(8)
for column, (label, attribute, suffix) in zip(metric_columns, metrics):
    before_value = getattr(result.before, attribute)
    after_value = getattr(result.after, attribute)
    if attribute == "courtyard_ratio":
        display = f"{after_value:.0%}"
        delta = f"{after_value - before_value:+.0%}"
    elif attribute == "compactness":
        display = f"{after_value:.3f}"
        delta = f"{after_value - before_value:+.3f}"
    else:
        display = f"{after_value:.1f}{suffix}"
        delta = f"{after_value - before_value:+.1f}"
    column.metric(label, display, delta=delta)

history_col, parameters_col = st.columns([1.55, 1])
with history_col:
    st.markdown("### Conversation & reasoning history")
    if not st.session_state.chat_history:
        st.caption("Your design conversation will appear here.")
    for step, item in reversed(list(enumerate(st.session_state.chat_history, start=1))):
        with st.chat_message("user"):
            st.markdown(item["prompt"])
        with st.chat_message("assistant"):
            st.markdown(
                f"**Iteration {step} · {item['intent']}**  \n"
                f"Strategy: {' → '.join(item['actions'])}  \n"
                f"{' '.join(item['reasoning'])}  \n"
                f"Overall score: **{item['score']:.1f}**"
            )

with parameters_col:
    st.markdown("### Current shape parameters")
    state = st.session_state.shape_state
    parameter_data = [
        ("Shape type", state.shape_type),
        ("Footprint vertices", len(state.vertices)),
        ("Length", f"{state.length:.1f} m"),
        ("Width / depth", f"{state.width:.1f} m"),
        ("Floors", state.floors),
        ("Height", f"{state.height:.1f} m"),
        ("Rotation", f"{state.rotation:.1f}°"),
        ("Position X / Y", f"{state.position_x:.1f} / {state.position_y:.1f} m"),
    ]
    st.dataframe(
        [{"Parameter": key, "Current value": value} for key, value in parameter_data],
        hide_index=True,
        use_container_width=True,
    )
    with st.expander("Current footprint coordinates"):
        st.dataframe(
            [
                {"Vertex": f"V{index + 1}", "X": round(x, 2), "Y": round(y, 2)}
                for index, (x, y) in enumerate(state.vertices)
            ],
            hide_index=True,
            use_container_width=True,
        )

st.info(
    "This prototype demonstrates João’s feedback: the agent does not merely select "
    "a predefined form. It keeps a continuous geometric state, interprets design "
    "feedback, selects sculpting operations, edits the current footprint, evaluates "
    "the result, and leaves every vertex available for direct refinement.",
    icon="💡",
)
