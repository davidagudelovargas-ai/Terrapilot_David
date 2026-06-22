# TerraPilot Shape Agent

React + Konva architectural editing with synchronized Three.js massing and an
optional FastAPI agent backend.

## Frontend

```bash
npm install
npm run dev
```

The frontend runs at `http://127.0.0.1:5173`. It continues to work with local
rule-based fallback logic when the backend is unavailable.

## Backend

From the sibling workspace root (`...\term 3\agent`):

```bash
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.main:app --reload --port 8000
```

Or:

```bash
cd ..\backend
python -m uvicorn main:app --reload --port 8000
```

The API runs at `http://localhost:8000` and exposes:

- `GET /api/health`
- `POST /api/shape/generate`
- `POST /api/shape/edit-control-point`
- `POST /api/agent/chat`

Set `VITE_API_BASE_URL` if the backend is hosted somewhere other than
`http://localhost:8000`.
