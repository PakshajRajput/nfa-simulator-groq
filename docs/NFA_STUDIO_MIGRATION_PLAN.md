# NFA Studio migration plan

## Checkpoint 0: repository audit

### Current state

- Baseline: `python -m pytest -q` passes **128 tests** (1.41 seconds) on Python 3.10.
- The repository is a working Streamlit application. Its UI and state management live in `app.py` (about 700 lines); the simulator is a reusable Python package in `nfa/`.
- A verified backup of the entire repository, including its pre-existing dirty and untracked files, is at `D:\nfa-simulator\nfa-simulator-groq-pre-nfa-studio-backup`.
- The working tree was already dirty before this migration. Those changes are retained and must not be reset or folded into a migration commit without review.
- Available pieces include validated standard and epsilon-NFA simulation, epsilon closure, trace and accepting-path reconstruction, JSON import/export, Thompson regex construction, Groq generation and explanation, Graphviz output, ten tutorial benchmarks, and step frames for the existing Streamlit animation.
- The app currently has no visual graph editor, browser persistence, API service, PDF/report pipeline, or frontend test setup. Streamlit remains the only application UI. `nfa/llm.py` has an optional Streamlit secrets fallback that should be removed when the API owns configuration.

### Migration map

| Area | Decision | Notes |
|---|---|---|
| `nfa/core.py`, `nfa/parse.py`, `nfa/regex.py` | Preserve | Keep Python authoritative for validation, simulation, and regex construction. Add schemas/adapters around the engine, not a TypeScript simulator. |
| `nfa/llm.py` | Adapt | Keep verified Groq generation and explanations; configure secrets only from backend environment and expose through API. |
| `nfa/anim.py`, `nfa/viz.py` | Adapt | Reuse trace frames and diagram representation for exports while the browser graph is built. |
| `nfa/benchmarks.py` | Preserve | Retain textbook examples and their validation data. |
| `nfa/convert.py`, `nfa/compact.py` | Retain internally for compatibility | Existing tests and the verifier depend on equivalence/subset analysis. Do not surface a DFA editor or conversion workflow in NFA Studio. |
| `app.py` | Preserve during migration; retire only after parity | It contains the working Streamlit workflows. Do not delete it as part of the initial backend extraction. |
| `cli.py`, examples, existing tests | Preserve | Keep CLI and JSON format backwards compatible. |
| `backend/` | Add | FastAPI boundary with Pydantic input/output schemas and safe HTTP errors. |
| `frontend/` | Add in a later checkpoint | React/Vite/TypeScript UI using one canonical automaton model and separate layout data. |
| deployment/docs | Add after runtime behavior stabilizes | Environment-driven CORS and Groq configuration; no secrets in frontend. |

### Risks and decisions

1. The supplied prompt is much larger than the current app. Replacing the UI in one pass would risk losing proven construction, verification, and teaching behavior. Migration will keep the Streamlit app runnable until the new frontend covers its core workflows.
2. Existing Groq generation uses the current compact textbook approach and has extensive fake-client regression coverage. Reuse it directly; API tests should mock its client rather than require a live key.
3. The existing model serializes transition destinations as sets and has no transition IDs. Preserve this stable mathematical JSON format at the Python boundary. The future editor must assign stable IDs to visual edge records without duplicating the mathematical source of truth.
4. Existing regular-expression helpers internally use subset/equivalence operations. These remain implementation details and test utilities; the shipped product stays focused on constructing and simulating NFAs.
5. ReportLab is not installed in the current environment. PDF work needs an explicit dependency and should be added only when the report checkpoint is reached.

## Checkpoint 1: backend extraction

1. Add FastAPI/Pydantic schemas and health, validate, simulate, diagnostics, generation, and explanation routes.
2. Reuse `NFA` and existing Groq functions; normalize errors into safe client responses.
3. Configure CORS from environment variables and keep the API key server-side.
4. Keep Streamlit, CLI, and existing JSON files intact until frontend parity and migration are verified.

**Status:** Core routes are implemented and covered by direct endpoint contract tests. The FastAPI service was also started locally and exercised from the browser. Routes include health, validate, simulate, diagnostics, examples, generate, explain, and explain-trace. PDF/SVG/PNG report routes and richer trace-tree outputs remain open.

## Checkpoint 2: frontend foundation

**Status:** A Vite/React/TypeScript workspace is scaffolded with Tailwind, Zustand, React Flow, and Lucide. The current screen has a three-pane NFA editor, editable state properties, a transition matrix backed by the same canonical model as the graph, local auto-save, JSON import/export with layout and transition IDs, theme switching, undo/redo, AI generation, examples, and playback controls driven by the Python trace API. TypeScript and the production bundle build successfully. Full Vitest/React Testing Library and Playwright coverage remains open.

## Checkpoint 3: graph editor

**Status:** State drag/create/delete, initial/accepting state controls, drag and click-to-connect, self-loops, individually identified parallel edges, editable edge labels, epsilon transitions, synchronized table edits, and undo/redo are implemented. Additional work remains for auto-layout, multi-select/copy/paste, fuller keyboard accessibility, and diagnostics in the UI.

## Checkpoint 4: simulation

**Status:** The UI uses the Python service for validation and simulation; the service returns complete traces, an accepting path, and playback frames. The UI highlights active states and played transitions. A computation tree, multiple accepting-path view, detailed dead-branch explanation panel, and independently selectable animation speed remain open.

## Checkpoint 5: AI

**Status:** The existing Groq implementation remains the generation and explanation authority. The API exposes generation, NFA explanation, and trace explanation routes, and the UI calls the verified generation route. Frontend controls for explanations and improvement suggestions remain open. A live Groq call was not made during verification.

## Checkpoint 6: storage and exports

**Status:** The browser auto-saves the active project locally and supports validated JSON import/export with a separate layout object and editor transition IDs. Regex conversion now exposes the existing Thompson compiler in the UI and loads its result as an editable epsilon-NFA. A ReportLab PDF endpoint and toolbar action download a report with the formal definition, transition table, verdict, and trace. Multiple named projects, 20 named snapshots, SVG/PNG exports, and selectable PDF report modes remain open.

## Checkpoint 7: production release

**Status:** Local setup instructions and environment variables are documented. No hosting account, deployment credentials, or production origin was supplied, so Vercel/Render deployment and live health checks remain open. Production browser testing, responsive checks across a device matrix, and the full E2E workflow also remain open.

## Later checkpoints

Build the React foundation and graph editor against the API; add simulation playback and computation views; then persistence, examples, exports/reports, deployment, and documentation. Each phase should retain the existing Python regression suite and add targeted checks for its own behavior.

## Current handoff verification — 2026-11-30

- The frontend now has a cohesive light-first professional visual theme, a matching dark theme, improved tablet behavior, and floating workspace panels. Larger regex-generated NFAs use a compact circular layout. The browser preview converted `(a|b)*abb`, simulated `aabb` as accepted, and downloaded a PDF report.
- Final local checks: `.venv\Scripts\python.exe -m pytest -q` — **136 passed**; `pnpm exec tsc -b` — passed; `pnpm run test` — **4 passed**; `pnpm run build` — passed.
- The original working tree contained user changes before this migration, so no commit was created. The pre-implementation backup remains available at `D:\nfa-simulator\nfa-simulator-groq-pre-nfa-studio-backup`.
- The full master brief is not yet complete. Remaining product work includes computation-tree and dead-branch views; validation diagnostics and AI explain/improve controls; multi-project IndexedDB and named snapshots; SVG/PNG and expanded PDF reports; random-string generation; broader automated UI/E2E coverage; and deployment with user-supplied hosting credentials/origins.

