# Shape Manipulation Agent

The layered Streamlit application lives in `shape_agent_app/`.

Run:

```bash
pip install -r requirements.txt
streamlit run shape_agent_app/app.py
```

The app starts with an empty `DesignState`. Site and building geometry are
created only after the first generation prompt.

The earlier Flask prototype remains available at the repository root.

Simple prototype: natural language -> JSON command -> Flask backend updates a placeholder shape and returns a score.

Run:

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5055/ and try commands like "move 10m left", "rotate 30", "make it taller", "reduce one bay".
You can also try a site-aware building command like "向南 建一个10m高的cutain 两层高的住宅" to generate building metrics.

Notes:
- `graph.py` contains the lightweight Reason / route / site / form / position / score orchestration.
- `parser.py` contains a simple rule-based parser and an LLM stub (`llm_parse`) for future integration.
- `shape_state.py` contains placeholder geometry logic, building metrics, and scoring.
- Structure is prepared to later connect to Grasshopper / Rhino.Compute.
- `docs/langgraph_design.md` describes the intended Reason / Ask User Question / Get Site Information / Generate Building Form / Position graph.
- The frontend includes an isometric 3D massing preview driven by height, footprint area, floors, orientation, and GFA.
