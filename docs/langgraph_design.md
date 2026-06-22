# LangGraph Design

This project currently runs as a Flask prototype with a lightweight graph
orchestrator. It is not using the external LangGraph package yet, but the code
is structured around graph nodes. The current runtime flow is:

```text
User command -> graph.py -> parser/state nodes -> score -> UI response
```

The intended graph should separate reasoning, missing information, site context,
form generation, and positioning so the system can later connect cleanly to
Grasshopper or Rhino.Compute.

## Proposed Nodes

```text
START
  |
  v
Reason
  |--------------------------|
  |                          |
  v                          v
Ask User Question      Get Site Information
  |                          |
  |                          v
  |                    Generate Building Form
  |                          |
  |                          v
  |                    Position
  |                          |
  |--------------------------|
              |
              v
            Score
              |
              v
             END
```

## Node Responsibilities

### Reason

Interprets the user intent and decides the next action.

Inputs:
- Raw user text
- Current shape state
- Known site information
- Conversation history

Outputs:
- Parsed command JSON
- Confidence
- Next route

Example:

```json
{
  "action": "move",
  "params": {
    "dx": -10,
    "dy": 0,
    "dz": 0
  },
  "confidence": 0.92,
  "next": "position"
}
```

### Ask User Question

Used when the command is ambiguous or missing required information.

Examples:
- "Move it left relative to the screen or relative to site north?"
- "Which canopy should be increased?"
- "How much taller should it be?"

Outputs:
- Clarifying question
- Pending command context

### Get Site Information

Collects or retrieves site constraints.

Future sources:
- Manual user input
- Local JSON project file
- GIS data
- Rhino model context
- Grasshopper parameters

Example site fields:

```json
{
  "boundary": null,
  "north_angle_deg": 0,
  "setbacks": {
    "front": 3,
    "side": 1.5,
    "rear": 3
  },
  "max_height": 12
}
```

### Generate Building Form

Updates massing parameters such as height, bays, scale, and canopy projection.

Handles commands:
- `scale`
- `height_change`
- `bay_change`
- `create_building`

Output should be a normalized geometry payload that can later be translated into
Grasshopper or Rhino.Compute inputs.

For site-aware generation, this node also computes:
- Site area
- Footprint area
- GFA
- FAR
- Floors
- Overall height
- Floor height

### Position

Updates transform parameters.

Handles commands:
- `move`
- `rotate`

Output:

```json
{
  "position": {
    "x": 0,
    "y": 0,
    "z": 0
  },
  "rotation_deg": 30
}
```

### Score

Scores the resulting state from 0 to 100.

Current scoring is a placeholder. Future scoring can include:
- Site boundary compliance
- Setback compliance
- Maximum height compliance
- Structural plausibility
- Program fit
- Daylight or view quality

## Current Code Mapping

| Graph node | Current file | Current status |
| --- | --- | --- |
| Reason | `parser.py` | Partial. Parses command JSON with optional LLM fallback. |
| Ask User Question | `graph.py` | Implemented as a clarification placeholder. |
| Get Site Information | `graph.py` | Implemented with placeholder site data. |
| Generate Building Form | `shape_state.py` | Partial. Handles height, bay, scale, canopy. |
| Position | `shape_state.py` | Partial. Handles move and rotate. |
| Score | `shape_state.py` | Partial placeholder scoring. |
| UI | `static/index.html`, `static/app.js` | Implemented for testing. |

## Recommended Next Step

`graph.py` now owns the orchestration:

```text
parse/reason -> route -> ask/site/form/position -> score -> response
```

The Flask route calls the graph instead of directly calling `parse_text_command`
and `ShapeState.apply_command`.

## Suggested State Shape

```json
{
  "user_text": "",
  "parsed_command": null,
  "shape_state": {},
  "site_info": {},
  "geometry_payload": {},
  "score": null,
  "question": null,
  "errors": []
}
```

## When To Use Real LangGraph

Use a real LangGraph implementation when at least one of these becomes true:

- The agent must ask follow-up questions.
- The agent must choose between multiple tools.
- Site information affects the command result.
- Building form generation becomes multi-step.
- Rhino.Compute calls can fail and need recovery.
- Conversation memory matters across several turns.

Until then, the current Flask pipeline is acceptable for a simple command parser
and placeholder geometry demo.
