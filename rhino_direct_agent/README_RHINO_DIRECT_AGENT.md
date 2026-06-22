# TerraPilot Rhino Direct Agent

This additive Rhino 8 tool uses Rhino as an interactive geometry frontend while
the existing FastAPI service remains the source of truth for prompts, shape
generation, control-point edits, DesignState, and metrics.

It does not modify or replace the React/Konva application.

## Requirements

- Rhino 8 with its Python 3 scripting environment
- The existing TerraPilot FastAPI backend
- No extra Rhino Python packages; HTTP calls use Python's standard library

## 1. Start the backend

Open PowerShell and run:

```powershell
cd "C:\Users\danie\Documents\GitHub\term 3\agent"
python -m uvicorn backend.main:app --reload --port 8000
```

TerraPilot expects `http://127.0.0.1:8000`. Confirm it at
`http://127.0.0.1:8000/api/health`.

## 2. Load the Rhino tool

The entry point is:

```text
C:\Users\danie\Documents\GitHub\term 3\agent\rhino_direct_agent\terrapilot_rhino_direct.py
```

Recommended named-command setup:

1. Open Rhino 8's ScriptEditor.
2. Create or open a Python 3 command plug-in project.
3. Add `terrapilot_rhino_direct.py` and keep the other Python modules in the
   same folder.
4. Build and load the project.
5. Rhino exposes `TerraPilotStart`, `TerraPilotPrompt`,
   `TerraPilotSyncPoints`, `TerraPilotReset`, and
   `TerraPilotShowState`.

For quick testing, run Rhino's `RunPythonScript` command and select
`terrapilot_rhino_direct.py`. A small dispatcher offers the same five actions.

## 3. Basic workflow

1. Run `TerraPilotStart`.
2. Run `TerraPilotPrompt`.
3. Enter:

   ```text
   Build a 2-storey French house on a 10x10m site
   ```

4. TerraPilot draws the site, footprint, simple massing, courtyard curves,
   editable Rhino Point objects, and metrics.
5. Select a point on `TerraPilot::Control_Points`.
6. Move it with Gumball or Rhino's `Move` command.
7. Run `TerraPilotSyncPoints`.

The sync command compares every handle with its stored original position,
sends all moved backend IDs in one request, receives the updated DesignState,
and redraws the Rhino geometry.

Corner mode keeps every true angle editable. Safely reconstructable collinear
points follow their parent edge when either endpoint moves. If a backend point
cannot be reconstructed safely, it remains visible.

## Commands

### `TerraPilotStart`

Checks backend health, initializes persistent session state, and creates:

- `TerraPilot::Site`
- `TerraPilot::Building_Footprint`
- `TerraPilot::Building_Massing`
- `TerraPilot::Courtyard_Voids`
- `TerraPilot::Control_Points`
- `TerraPilot::Metrics`
- `TerraPilot::Debug`

### `TerraPilotPrompt`

Sends the prompt and current DesignState to `POST /api/agent/chat`. Follow-up
prompts edit the active design rather than silently starting over.

Useful test sequence:

```text
Build a 2-storey French house on a 10x10m site
Make it 3 floors
Change the site to an L-shaped plot
Use only 50% site coverage
Show every angle point
```

### `TerraPilotSyncPoints`

Each generated Rhino Point retains these object user strings:

- `terrapilot_type`
- `backend_control_point_id`
- `label`
- `original_x`
- `original_y`
- `original_z`
- `hidden_dependents`

The command submits `move_by_xy` edits to
`POST /api/shape/edit-control-point`. Hidden collinear points on adjacent edges
are interpolated and included in the same request.

### `TerraPilotShowState`

Prints the current DesignState JSON in Rhino's command history.

### `TerraPilotReset`

Deletes generated TerraPilot objects and clears the active design while keeping
the backend URL and connection status.

## Persistence

The tool stores the following in `scriptcontext.sticky` during the Rhino
session:

- backend URL and connection status
- current DesignState
- generated Rhino object IDs
- control-point dependency records
- command history

## Known v1 limitations

- Viewport dragging uses a reliable manual `TerraPilotSyncPoints` step.
  Automatic document-event sync is deferred to avoid repeated backend requests
  during Gumball movement.
- Massing is a simple capped footprint extrusion. Courtyard curves are drawn,
  but boolean subtraction from the solid is deferred.
- Roofs use the backend-provided total height rather than detailed roof
  surfaces.
- If the backend is unavailable, commands report the error and preserve the
  Rhino session state; Rhino does not duplicate backend shape logic locally.
