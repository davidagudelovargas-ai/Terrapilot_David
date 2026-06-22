# TerraPilot - Agent and System Architecture

This document explains your current TerraPilot tool in simple English. The level is close to B1. It does not depend on the root folder name; it is about the real app inside this repo.

## 1. What TerraPilot Does

TerraPilot is a computational design tool for architecture.

It can:

- Draw a site on Mapbox.
- Read a design prompt.
- Generate building footprint options.
- Select one option.
- Refine the selected option with natural language.
- Show the result in map, 2D plan, 3D massing, and JSON.
- Calculate design metrics.
- Show why the agent made a decision.

The main idea is:

```text
User intention -> JSON intent -> geometry parameters -> footprint -> metrics -> UI
```

## 2. System Architecture

Main flow:

```text
User
  -> React UI
  -> FastAPI backend
  -> semantic parser
  -> LangGraph agent
  -> shape_library_loader
  -> architectural_shape_library
  -> site check and metrics
  -> DesignState JSON
  -> UI views
```

Diagram:

```mermaid
flowchart TD
    A["User prompt"] --> B["React / Vite UI"]
    B --> C["FastAPI backend"]
    C --> D["parse_prompt"]
    D --> E["semantic intent"]
    E --> F["LangGraph StateGraph"]
    F --> G["shape_library_loader"]
    G --> H["architectural_shape_library"]
    H --> I["geometry JSON"]
    I --> J["site check + metrics"]
    J --> K["DesignState"]
    K --> L["Mapbox / 2D / 3D / Metrics"]
```

## 3. Tool Stack

Backend stack:

- Python.
- FastAPI.
- Pydantic.
- LangGraph.
- Cloudflare Workers AI for the LLM.
- A custom architectural shape library.

Frontend stack:

- React.
- Vite.
- TypeScript.
- Mapbox GL and Mapbox Draw.
- Konva for 2D editing.
- Three.js and React Three Fiber for 3D massing.

Important files:

- `backend/main.py`: API.
- `backend/agent.py`: agent, LangGraph, decisions, loops.
- `backend/parser.py`: first prompt parser.
- `backend/semantic.py`: semantic logic.
- `backend/llm_semantic.py`: Cloudflare LLM connection.
- `backend/schema.py`: state structure.
- `backend/site_checker.py`: site boundary validation.
- `backend/tools/architectural_shape_library.py`: geometry generator.
- `backend/tools/architectural_shape_adapter.py`: geometry JSON adapter.
- `terrapilot-konva-agent/src/App.tsx`: main UI.
- `terrapilot-konva-agent/src/components/MetricsPanel.tsx`: metrics and evidence.
- `terrapilot-konva-agent/src/components/AgentAuditPanel.tsx`: agent audit.

Important note: `docs/langgraph_design.md` and the root `graph.py` are older prototype files. The active agent is in `backend/agent.py`.

## 4. Real State Graph

The real LangGraph flow is:

```text
START
  -> reason_node
  -> plan_node
  -> tool_node
  -> evaluate_node
      -> commit_node
      -> replan_node -> tool_node
      -> clarify_node
  -> END
```

What each node does:

- `reason_node`: understands the prompt.
- `plan_node`: creates a plan or candidate options.
- `tool_node`: runs the geometry tool.
- `evaluate_node`: scores the candidates.
- `replan_node`: tries again if the first options are weak.
- `commit_node`: accepts the best result.
- `clarify_node`: asks for more information when needed.

The UI can show a trace like:

```text
reason_node -> plan_node -> tool_node -> evaluate_node -> commit_node
```

## 5. Main Tools

### `shape_library_loader`

This is the main geometry tool.

It receives parameters like:

```text
area
building_type
building_depth
shape_ratio
height_m
floors
rotation_degrees
wing_parameters
control_point_edits
```

It returns:

```text
boundary
voids
wing_zones
control_points
editable_edges
semantic_profile
shape_graph
parameters
```

The shape library supports:

```text
I, L, T, U, H, X, Y, Z, O, C, E, F, V, K, S
```

### `check_site_fit`

This checks if the building footprint is inside the site boundary.

It checks:

- Points outside the site.
- Edges crossing the site boundary.
- Self-crossing footprint edges.
- Tolerance of `0.01 m`.

### Cloudflare LLM semantic frame

The LLM does not draw geometry. It creates a semantic JSON plan.

The backend only accepts allowed operations, for example:

```text
shape_selection
resize_wing
area_adjustment
orientation_alignment
courtyard_creation
adjust_footprint_preserve_gfa
reselect_shape_with_constraints
```

The backend then applies the geometry safely.

## 6. From Intention To Geometry

Example prompt:

```text
Make the east wing 30% bigger.
```

The parser creates this intent:

```json
{
  "command_type": "semantic_manipulation",
  "action": "resize_wing",
  "intent_family": "wing_manipulation",
  "targets": {
    "wing": "east",
    "resolved_wing": "east"
  },
  "factor": 1.3
}
```

Then TerraPilot:

1. Reads the intent.
2. Creates a geometry request.
3. Runs `shape_library_loader`.
4. Creates the footprint.
5. Checks site fit.
6. Calculates metrics.
7. Sends `DesignState` back to the UI.

## 7. DesignState

`DesignState` is the main JSON state of the project.

It contains:

- `site`: the site polygon and area.
- `building`: footprint, floors, type, control points.
- `metrics`: GFA, FSR, site coverage, open space, height.
- `backend`: internal parameters and raw result.
- `reasoning`: agent explanation.
- `constraints`: design constraints.
- `ui`: current UI mode.
- `history`: previous actions.
- `iteration`: current version number.

This state is what connects backend and frontend.

## 8. What Is The shape_graph?

The `shape_graph` is not the same as the LangGraph agent.

The `shape_graph` describes parts of the building geometry.

It contains:

- One building node.
- Wing nodes.
- Void or courtyard nodes.
- Edges like `has_wing`.
- Edges like `contains_void`.
- Control points.
- Editable edges.
- Semantic handles.

Simple example:

```text
building
  -> has_wing -> east wing
  -> has_wing -> west wing
  -> contains_void -> central_void
```

This helps the system edit named parts, not random vertices.

## 9. Memory State

The memory is inside:

```text
state.backend.semantic_memory
```

It is not a vector database. It is a small JSON memory for the current design.

It stores:

```text
last_intent_family
last_action
target_elements
operation_sequence
semantic_frame
evaluation
pending_autofit
```

This helps with follow-up prompts like:

```text
make it bigger
try another option
apply it
cancel
```

## 10. Decision Tree

Simple decision tree:

```text
User prompt
  |
  |-- Is there a pending auto-fit?
  |     |-- apply it -> apply saved option
  |     |-- cancel -> keep old design
  |
  |-- Is it a semantic design request?
  |     |-- use semantic parser or Cloudflare LLM
  |
  |-- Is it a new design?
  |     |-- generate new building
  |
  |-- Is it a UI request?
  |     |-- change control point mode
  |
  |-- Is it a site request?
  |     |-- resize or change site
  |
  |-- Is it a constraint?
  |     |-- set coverage, FSR, or preserve GFA
  |
  |-- Is it a simple geometry edit?
        |-- floors, rotate, scale, shape, control point
```

## 11. Backend Loops

TerraPilot has three important loops.

### LangGraph loop

The agent can plan, use a tool, evaluate, and replan.

```text
plan -> tool -> evaluate -> replan -> tool -> evaluate
```

### Auto-fit loop

If the requested geometry leaves the site, TerraPilot tries to find a smaller safe option.

It can fit:

- Rotation.
- Area.
- Control point movement.

### Human confirmation loop

If TerraPilot proposes a fitted option, the user must confirm:

```text
apply it
```

or reject:

```text
cancel
```

## 12. Existing Semantic Logic

TerraPilot has two semantic layers.

### Rule-based semantic layer

This is in `backend/semantic.py`.

It recognizes:

- Courtyard requests.
- Wing changes.
- Facade direction.
- Area changes.
- Shape selection by criteria.
- Follow-up commands.

### LLM semantic layer

This uses Cloudflare.

The LLM creates a semantic frame. The backend checks it before using it.

The LLM must not:

- Create raw polygons.
- Invent coordinates.
- Use unknown tools.

The backend keeps control of geometry and safety.

## 13. Limits

Current limits:

- Prompts must be clear.
- Long mixed direction prompts can confuse the parser.
- There is no full building code validation.
- There is no real structure analysis.
- There is no cost analysis.
- There is no real sunlight simulation.
- The 3D view is massing, not BIM.
- The score is heuristic, not advanced optimization.

Better prompt:

```text
Patio facing east. Long facade facing north.
```

Less clear prompt:

```text
I want an east-facing patio with the long facade to the north street.
```

## 14. How To Extend The Tool

To add a new design action:

1. Add the operation to `ALLOWED_OPERATIONS`.
2. Add recognition rules in `backend/semantic.py`.
3. Add the geometry action in `backend/agent.py`.
4. Add or update shape logic in `architectural_shape_library.py`.
5. Add evidence in the UI.
6. Add tests.

Example new action:

```text
Align the entrance to the main street.
```

Possible JSON operation:

```json
{
  "type": "place_access_point",
  "direction": "north",
  "access_type": "pedestrian"
}
```

## 15. Good Test Prompts

Generate scenarios:

```text
Generate 3 compact housing options with daylight and open space.
```

```text
Quiero 3 alternativas con patio y buena fachada urbana.
```

Refine a selected scenario:

```text
Make the east wing 30% bigger.
```

```text
Create a 2-storey courtyard building on a 30x30m site. Patio facing east. Long facade facing north.
```

```text
Reduce the footprint by 20% and preserve GFA.
```

```text
Avoid a simple bar and select a shape with daylight, access, and program flexibility for a 30x30m site.
```

```text
Rotate the building 45 degrees.
```

Auto-fit:

```text
apply it
```

```text
cancel
```

## 16. Key Vocabulary

- `StateGraph`: the agent execution graph.
- `node`: one step in the graph.
- `tool`: a function that does real work.
- `semantic_frame`: JSON plan of the user intention.
- `DesignState`: full design state.
- `shape_graph`: graph of building parts.
- `site_fit`: check if the footprint is inside the site.
- `pending_autofit`: saved fitted option waiting for confirmation.
- `candidate`: one design option.
- `score`: value used to choose the best option.
