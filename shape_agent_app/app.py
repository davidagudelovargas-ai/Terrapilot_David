from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

# Keep the documented `streamlit run shape_agent_app/app.py` command reliable.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shape_agent_app.agent import AgentResult, apply_intent
from shape_agent_app.parser import parse_prompt
from shape_agent_app.state import design_state_to_dict, initialize_design_state
from shape_agent_app.visualization import (
    create_2d_site_plan,
    create_3d_massing,
    create_before_after_view,
)


st.set_page_config(page_title="Shape Agent", page_icon="🏠", layout="wide")
st.title("Shape Agent")
st.caption("Conversational site planning and architectural massing")

if "design_state" not in st.session_state:
    st.session_state.design_state = initialize_design_state()
if "last_result" not in st.session_state:
    st.session_state.last_result = None
if "messages" not in st.session_state:
    st.session_state.messages = []


def reset_design() -> None:
    st.session_state.design_state = initialize_design_state()
    st.session_state.last_result = None
    st.session_state.messages = []


with st.sidebar:
    st.subheader("Design memory")
    state = st.session_state.design_state
    if state.has_geometry:
        st.write(f"**{state.building_style} {state.building_type}**")
        st.caption(f"Iteration {state.iteration_number}")
        st.metric("Overall score", f"{state.overall_score:.1f} / 100")
        st.metric("Daylight score", f"{state.daylight_score:.1f} / 100")
        st.download_button(
            "Export design JSON",
            json.dumps(design_state_to_dict(state), indent=2),
            f"shape_agent_iteration_{state.iteration_number}.json",
            "application/json",
            use_container_width=True,
        )
    else:
        st.info("No design yet. Enter a brief to create one.")
    st.button("Reset design", on_click=reset_design, use_container_width=True)

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

prompt = st.chat_input("Build a 2-storey French house on a 10x10m site")
if prompt:
    intent = parse_prompt(prompt)
    result = apply_intent(intent, st.session_state.design_state)
    st.session_state.design_state = result.after
    st.session_state.last_result = result
    st.session_state.messages.extend(
        [
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": result.reasoning},
        ]
    )
    st.rerun()

state = st.session_state.design_state
result: AgentResult | None = st.session_state.last_result

if not state.has_geometry:
    st.info(
        'Start with a brief such as: "Build a 2-storey French house on a 10x10m site." '
        "The app intentionally starts without default geometry."
    )
else:
    if result:
        left, middle, right = st.columns([1.3, 1.3, 2.4])
        left.markdown("**Intent**")
        left.write(result.intent.get("action", "unknown"))
        middle.markdown("**Selected actions**")
        middle.write(" → ".join(result.actions) if result.actions else "No geometry action")
        right.markdown("**Reasoning**")
        right.write(result.reasoning)

    st.subheader("Design metrics")
    metric_specs = [
        ("Site area", state.site_area, "m²"),
        ("Footprint", state.footprint_area, "m²"),
        ("GFA", state.gfa, "m²"),
        ("FSR", state.fsr, ""),
        ("Coverage", state.site_coverage * 100, "%"),
        ("Open space", state.open_space, "m²"),
        ("Perimeter", state.perimeter, "m"),
        ("Compactness", state.compactness, "/ 100"),
        ("Daylight", state.daylight_score, "/ 100"),
        ("Overall", state.overall_score, "/ 100"),
    ]
    for column, (label, value, suffix) in zip(st.columns(5), metric_specs[:5]):
        column.metric(label, f"{value:.1f} {suffix}".strip())
    for column, (label, value, suffix) in zip(st.columns(5), metric_specs[5:]):
        column.metric(label, f"{value:.1f} {suffix}".strip())

    plan_tab, massing_tab, compare_tab = st.tabs(["2D site plan", "3D massing", "Before / after"])
    with plan_tab:
        st.plotly_chart(create_2d_site_plan(state), use_container_width=True)
    with massing_tab:
        st.plotly_chart(create_3d_massing(state), use_container_width=True)
    with compare_tab:
        before = result.before if result else state
        st.plotly_chart(create_before_after_view(before, state), use_container_width=True)
