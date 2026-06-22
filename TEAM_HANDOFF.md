# TerraPilot Team Handoff

## Before Sharing

- The root folder can be renamed safely. The active paths are relative: `backend/` and `terrapilot-konva-agent/`.
- Do not share a real `.env` file. Share `.env.example` files only.
- Do not include `node_modules/`, `dist/`, caches, logs, local Codex folders, or private course PDFs.
- The current Git branch is `main`.

## Folder Setup For A Teammate

1. Clone or copy the repo.
2. Rename the root folder to the team-agreed name.
3. In the root folder, create a backend `.env` from `.env.example` only if LLM providers are needed.
4. In `terrapilot-konva-agent/`, create `.env` from `.env.example` and add a Mapbox token if the real map is needed.
5. Start backend and frontend using `terrapilot_startup_instructions.md`.

## Verification Commands

Run from the root folder:

```powershell
python -m pytest backend/tests
```

Run from `terrapilot-konva-agent/`:

```powershell
npm install
npm run build
```

## Main Project Entry Points

- `backend/main.py`: FastAPI app.
- `backend/agent.py`: active agent logic and site-fit gatekeeper.
- `backend/semantic.py`: rule-based semantic parser and LLM routing.
- `backend/site_checker.py`: footprint vs site boundary validation.
- `terrapilot-konva-agent/src/App.tsx`: main React UI.
- `terrapilot-konva-agent/src/components/MapboxSiteCanvas.tsx`: map and site drawing.
- `terrapilot-konva-agent/src/components/ThreeMassingViewer.tsx`: 3D massing view.

## Notes

- `docs/langgraph_design.md` and root `graph.py` are older prototype references.
- The active backend is `backend/main.py` plus `backend/agent.py`.
- Geometry safety should remain in the backend: the LLM can plan operations, but it should not generate raw polygons.
