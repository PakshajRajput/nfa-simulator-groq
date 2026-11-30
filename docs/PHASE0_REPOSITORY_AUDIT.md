# Phase 0: Repository Audit

Date: 2026-12-01

## Branch and working tree safety

- The repository is `D:\nfa-simulator\nfa-simulator-groq`.
- The requested branch `feat/nfa-studio-streamlit-upgrade` was absent from both local and remote branch listings.
- It was created locally at the verified `main` HEAD (`bafd8ce Add Groq-powered natural language NFA simulator`). The `main` ref was not changed or checked out after that.
- Before this audit made any file changes, the working tree was already dirty: modified `.env.example`, `.gitignore`, `README.md`, `app.py`, `nfa/convert.py`, `nfa/core.py`, `nfa/llm.py`, `nfa/viz.py`, `requirements.txt`, and `tests/test_nfa.py`; untracked `backend/`, `docs/`, `frontend/`, `nfa/anim.py`, `nfa/benchmarks.py`, `tests/test_api.py`, and `tests/test_benchmarks.py`.
- These pre-existing modifications were retained. They are not represented by the Phase 0 audit commit; only this audit document is committed for Phase 0.

## Baseline tests

Command: `python -m pytest -v`

Environment: Python 3.10.6, pytest 9.1.1, Windows.

Result: **136 passed in 0.87s; exit code 0.** Pytest printed a non-fatal interpreter-shutdown `pyreadline3` `OSError: [WinError -1073741816]` after the passing summary.

This is the exact starting checkout's test result, including tests and code already present as uncommitted working-tree changes. It is not a test run against a clean `main` worktree. An earlier uncommitted migration note records 128 tests; that count is stale for the current checkout.

## Existing architecture and dependencies

- `nfa/core.py` contains the authoritative NFA/epsilon-NFA validation, epsilon closure, active-state-set simulation, trace construction, and one accepting-path reconstruction. It is dependency-light and should remain the mathematical authority.
- `nfa/parse.py` reads/writes the existing unversioned mathematical JSON format. It has no visual layout or stable edge identity; a versioned project adapter must preserve import compatibility.
- `nfa/llm.py` owns Groq generation, example verification/retries, and explanations, with injectable clients covered by fake-client tests. It currently imports `dotenv` and has a Streamlit secrets fallback in `_api_key`; the backend boundary should use server environment configuration only.
- `nfa/viz.py` renders Graphviz NFA diagrams and also retains DFA rendering. `nfa/anim.py` builds Streamlit-friendly frames from the engine trace.
- `nfa/regex.py`, `nfa/compact.py`, and `nfa/convert.py` are coupled: regex compilation and compaction use equivalence/subset operations; tests use DFA conversion as a verification oracle. Keep mathematical helpers internally for compatibility and regression checks, while removing regex/DFA conversion from the NFA Studio user-facing workflow as required.
- `nfa/benchmarks.py` supplies the existing tested examples. `cli.py`, `examples/`, and `tests/test_nfa.py` depend on the Python package and legacy JSON format.
- `app.py` is the existing Streamlit product and directly imports the Python engine, Groq helpers, Graphviz, regex compilation, benchmarks, animation, and conversion diagnostics. Preserve it during migration; retire it only after frontend parity is achieved.
- `backend/main.py` currently imports the engine, Groq, examples, regex compiler, and ReportLab in one module. It exposes health, validation, simulation, diagnostics, generation, explanations, examples, a regex endpoint, and a PDF endpoint. This is a working extraction but needs modular schemas/services/reporting and removal of the regex user workflow.
- `frontend/` currently contains a React/TypeScript/Vite app, React Flow, Zustand, and a single model/store/app implementation. Its model separates state/transition data from canvas positions and maps to the Python engine. Transition IDs and positions are frontend metadata. The existing persistence uses Zustand browser storage rather than the requested multi-project IndexedDB/snapshots design. Current test setup is Vitest; no React Testing Library dependency is present.
- `requirements.txt` includes the legacy Streamlit/Groq stack plus FastAPI, Uvicorn, and ReportLab. Frontend dependencies include React Flow and Tailwind; Vite and Vitest scripts are configured.

## Migration map

| Area | Decision | Migration direction |
|---|---|---|
| `nfa/core.py` | Preserve and extend | Keep Python authoritative. Add richer transitions/path detail only without changing active-set acceptance semantics; guard epsilon cycles. |
| `nfa/parse.py`, examples, CLI | Adapt | Maintain old JSON loading while adding versioned project import/export with visual layout and stable transition IDs. |
| `nfa/llm.py` | Adapt | Retain Groq verification/retries and injectable clients; route through backend-only credentials and separate generate/explain/trace/improvement actions. |
| `nfa/viz.py`, `nfa/anim.py` | Adapt | Retain NFA diagram and trace utilities; add service-ready SVG/PNG/report use and richer simulation data. |
| `nfa/benchmarks.py` | Extend | Preserve and mathematically test the requested textbook examples; expose them as editable frontend projects. |
| `nfa/regex.py`, regex routes/UI | Retire from user-facing product | The user brief is strictly NFA construction/editing/simulation and explicitly excludes regex-to-NFA workflows. Keep internal helpers only where existing tests or verification depend on them. |
| `nfa/convert.py` DFA conversion/rendering | Retire from user-facing product; retain internally | No DFA simulator or NFA-to-DFA feature. Keep conversion/equivalence helpers only for backward compatibility and internal testing until safely disentangled. |
| `nfa/compact.py` | Retain internally | It is an internal NFA transformation used by the current regex path; do not expose a general automata toolkit action. Reassess dependencies when the regex path is removed. |
| `app.py` | Preserve during migration; retire after parity | Keep current Streamlit workflows runnable until the React studio covers supported NFA use cases. Remove retired regex/DFA UI in the migration. |
| `backend/main.py` | Refactor | Split Pydantic contracts, adapters, NFA/simulation/AI/report services, and thin API routers. Remove the regex endpoint; add missing report formats and trace/tree output incrementally. |
| `frontend/` | Extend and modularize | Keep React, TypeScript, Vite, Tailwind, React Flow, and Zustand; establish canonical versioned project data, synchronized editor/table, IndexedDB projects/snapshots, accessibility, tests, and explicit AI approval. |
| deployment/docs | Extend | Document local run, server-only Groq secrets, CORS, and deployment configuration; do not claim a live deployment without credentials and verification. |

## Phase 0 outcome and open work

The existing implementation has already crossed into backend and frontend work before this audit checkpoint. It is not a clean phase boundary: substantial working-tree changes predate this task and require review before those files can be committed. The current suite validates existing behavior but does not cover all required project persistence, editor synchronization, complete computation-tree semantics, AI improvement approval, report formats, or deployment requirements. Continue from the current branch, review existing changes, and commit only scoped logical phases.
