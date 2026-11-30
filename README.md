# NFA Studio

NFA Studio is a browser-based editor and simulator for nondeterministic finite automata and epsilon-NFAs. The React client edits projects and stores them in browser IndexedDB. A FastAPI service uses the existing Python NFA engine for validation, diagnostics, simulation, AI assistance, and reports.

The product scope is NFA construction, editing, validation, learning, and simulation. The former Streamlit interface has been retired. Internal regex/DFA utilities remain only for existing engine tests and verification; they are not exposed by the Studio UI or API.

## Features

- React, TypeScript, Vite, Tailwind, React Flow, and Zustand workspace with light and dark themes.
- Interactive states and transitions, including epsilon moves, self-loops, parallel edges, and a synchronized transition table.
- Python-backed validation, diagnostics, manual simulation, trace playback, bounded computation tree, batch tests, and seeded random test generation.
- Groq generation, explanation, trace explanation, and improvement proposals. Groq keys stay on the backend. Generated automata remain proposals until explicitly applied.
- Multiple local projects, IndexedDB autosave, undo/redo, viewport persistence, JSON import/export, and up to 20 named snapshots per project.
- SVG and high-resolution PNG diagrams, quick PDF reports, and detailed academic PDF reports.

## Run locally

Use Python 3.10+ and Node.js LTS. From the repository root, set up the backend:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn backend.main:app --reload
```

The API listens on `http://localhost:8000`. Check `http://localhost:8000/api/health`; the OpenAPI page is at `http://localhost:8000/docs`. Add a Groq key to `.env` to enable AI actions. Simulation, validation, examples, and reports work without a Groq key.

In a second terminal:

```powershell
cd frontend
corepack pnpm install
corepack pnpm run dev
```

Open `http://localhost:5173`. Set `VITE_API_URL` in `frontend/.env.local` only when the backend is hosted at a different URL. Set `NFA_STUDIO_CORS_ORIGINS` on the backend to a comma-separated list of permitted frontend origins.

## Tests and production build

From the repository root:

```powershell
python -m pytest -v
```

From `frontend/`:

```powershell
corepack pnpm run test
corepack pnpm run build
```

## Deployment

Deployment configuration is included in `render.yaml` and `frontend/vercel.json`.

1. Deploy the repository's backend service to Render using `render.yaml`.
2. Set `GROQ_API_KEY` as a Render secret if AI actions are enabled.
3. Set `NFA_STUDIO_CORS_ORIGINS` to the exact Vercel frontend origin.
4. Deploy the `frontend/` directory to Vercel and set `VITE_API_URL` to the Render API base URL.
5. Check the deployed `/api/health` endpoint and exercise frontend-to-API requests.

No account system, cloud database, production credentials, or live deployment is included in v1. Project data stays in the user's browser.

## API overview

- `GET /api/health`
- `GET /api/nfa/examples`
- `POST /api/nfa/validate`
- `POST /api/nfa/diagnostics`
- `POST /api/nfa/simulate`
- `POST /api/nfa/batch-simulate`
- `POST /api/nfa/generate`
- `POST /api/nfa/explain`
- `POST /api/nfa/explain-trace`
- `POST /api/nfa/suggest-improvements`
- `POST /api/nfa/verify-suggestion`
- `POST /api/reports/pdf`
- `POST /api/reports/svg`
- `POST /api/reports/png`

## Compatibility

The Python `NFA` model and original JSON automaton format remain supported. Project JSON adds `schema_version`, editor transition IDs, layout positions, and viewport metadata while retaining the original automaton fields. Old NFA JSON files can still be imported.
