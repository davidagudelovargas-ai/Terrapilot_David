from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .state import DesignState
from .utils import rotate_polygon, signed_polygon_area


def _closed(vertices: list[tuple[float, float]]) -> np.ndarray:
    points = np.asarray(vertices, dtype=float)
    return np.vstack([points, points[0]])


def _transformed_footprint(state: DesignState) -> list[tuple[float, float]]:
    return rotate_polygon(state.footprint_vertices, state.rotation)


def _triangulate(vertices: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    if len(vertices) < 3:
        return []
    remaining = list(range(len(vertices)))
    if signed_polygon_area(vertices) < 0:
        remaining.reverse()
    points = np.asarray(vertices, dtype=float)
    triangles: list[tuple[int, int, int]] = []
    while len(remaining) > 3:
        ear_found = False
        for position, current in enumerate(remaining):
            previous = remaining[position - 1]
            following = remaining[(position + 1) % len(remaining)]
            a, b, c = points[previous], points[current], points[following]
            if np.cross(b - a, c - b) <= 1e-8:
                continue
            triangles.append((previous, current, following))
            remaining.pop(position)
            ear_found = True
            break
        if not ear_found:
            break
    if len(remaining) == 3:
        triangles.append(tuple(remaining))
    return triangles


def _add_massing(fig: go.Figure, state: DesignState, row: int = 1, col: int = 1) -> None:
    if not state.has_geometry:
        return
    site = _closed(state.site_polygon)
    fig.add_trace(
        go.Scatter3d(
            x=site[:, 0], y=site[:, 1], z=np.zeros(len(site)), mode="lines",
            line=dict(color="#536572", width=7), surfaceaxis=2,
            surfacecolor="#DDE7D7", showlegend=False, hoverinfo="skip",
        ),
        row=row, col=col,
    )
    plan = np.asarray(_transformed_footprint(state), dtype=float)
    count = len(plan)
    wall_height = state.floors * state.floor_height
    x = np.concatenate([plan[:, 0], plan[:, 0]])
    y = np.concatenate([plan[:, 1], plan[:, 1]])
    z = np.concatenate([np.zeros(count), np.full(count, wall_height)])
    faces: list[tuple[int, int, int]] = []
    for a, b, c in _triangulate([tuple(point) for point in plan]):
        faces.extend([(a, c, b), (a + count, b + count, c + count)])
    for index in range(count):
        next_index = (index + 1) % count
        faces.extend([(index, next_index, next_index + count), (index, next_index + count, index + count)])
    if faces:
        i, j, k = zip(*faces)
        fig.add_trace(
            go.Mesh3d(
                x=x, y=y, z=z, i=i, j=j, k=k,
                color="#E9D8C4" if state.building_style == "French" else "#E2E6EA",
                opacity=0.97, flatshading=True, showlegend=False,
            ),
            row=row, col=col,
        )
    roof_z = wall_height + state.roof_height
    fig.add_trace(
        go.Scatter3d(
            x=plan[:, 0], y=plan[:, 1], z=np.full(count, roof_z),
            mode="markers", marker=dict(size=1, color="#5E6B78"),
            showlegend=False, hoverinfo="skip",
        ),
        row=row, col=col,
    )


def create_2d_site_plan(state: DesignState, show_vertex_labels: bool = True) -> go.Figure:
    fig = go.Figure()
    if not state.has_geometry:
        return fig
    site = _closed(state.site_polygon)
    footprint = np.asarray(_transformed_footprint(state))
    building = np.vstack([footprint, footprint[0]])
    fig.add_trace(go.Scatter(
        x=site[:, 0], y=site[:, 1], fill="toself", name=f"Site · {state.site_area:.1f} m²",
        fillcolor="rgba(139,166,126,0.24)", line=dict(color="#536572", width=3),
    ))
    fig.add_trace(go.Scatter(
        x=building[:, 0], y=building[:, 1], fill="toself", name=f"Footprint · {state.footprint_area:.1f} m²",
        fillcolor="rgba(235,121,76,0.54)", line=dict(color="#D95F32", width=3),
    ))
    if show_vertex_labels:
        fig.add_trace(create_vertex_labels(state))
    fig.update_layout(
        height=500, margin=dict(l=15, r=15, t=20, b=15),
        xaxis=dict(scaleanchor="y", title="metres"), yaxis=dict(title="metres"),
        plot_bgcolor="#F8F8F5", paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def create_vertex_labels(state: DesignState) -> go.Scatter:
    points = np.asarray(_transformed_footprint(state))
    return go.Scatter(
        x=points[:, 0], y=points[:, 1], mode="markers+text",
        marker=dict(size=7, color="#17202A"),
        text=[f"V{i + 1}" for i in range(len(points))],
        textposition="top center", showlegend=False, name="Vertices",
    )


def create_3d_massing(state: DesignState) -> go.Figure:
    fig = make_subplots(specs=[[{"type": "scene"}]])
    _add_massing(fig, state)
    extent = max(state.site_width, state.site_depth, 10.0) * 0.66
    fig.update_layout(
        height=500, margin=dict(l=0, r=0, t=15, b=0),
        scene=dict(
            xaxis=dict(range=[-extent, extent]),
            yaxis=dict(range=[-extent, extent]),
            zaxis=dict(range=[0, max(state.height * 1.35, 8)]),
            aspectratio=dict(x=1, y=1, z=0.72), aspectmode="manual",
            camera=dict(eye=dict(x=1.45, y=1.5, z=1.2)),
        ),
    )
    return fig


def create_before_after_view(before: DesignState, after: DesignState) -> go.Figure:
    fig = make_subplots(
        rows=1, cols=2, specs=[[{"type": "scene"}, {"type": "scene"}]],
        subplot_titles=("BEFORE", "AFTER"),
    )
    _add_massing(fig, before, 1, 1)
    _add_massing(fig, after, 1, 2)
    extent = max(before.site_width, before.site_depth, after.site_width, after.site_depth, 10.0) * 0.68
    max_height = max(before.height, after.height, 8.0) * 1.35
    scene = dict(
        xaxis=dict(range=[-extent, extent]), yaxis=dict(range=[-extent, extent]),
        zaxis=dict(range=[0, max_height]), aspectmode="manual",
        aspectratio=dict(x=1, y=1, z=0.72),
        camera=dict(eye=dict(x=1.45, y=1.5, z=1.2)),
    )
    fig.update_layout(scene=scene, scene2=scene, height=520, margin=dict(l=0, r=0, t=45, b=0))
    return fig
