# NFA Studio — Streamlit Upgrade Plan (branch: feat/nfa-studio-streamlit-upgrade)

This branch is dedicated to upgrading the existing Streamlit app. Keep `main` unchanged.

## Repository facts observed on main
- Default branch: `main`
- Starting commit: `bafd8ceea6e634bc73f96f590d6b02cbebcf8245`
- Main entry point: `app.py` (single-page Streamlit UI, currently ~12.9 KB)
- Core modules: `nfa/core.py`, `nfa/llm.py`, `nfa/viz.py`, `nfa/parse.py`, `nfa/compact.py`
- Additional modules: `nfa/convert.py`, `nfa/regex.py`, `cli.py`
- Tests: `tests/test_nfa.py`
- Current requirements: Streamlit 1.50, Groq SDK, python-dotenv, Graphviz, pytest.
- The current UI exposes natural-language Groq generation, Regex→NFA, JSON editor/import/export, Graphviz display, transition table, input simulation, trace, one accepting path, and NFA→DFA subset construction.
- `NFA` validates its structure, supports one start state, multiple accepting states, single-character alphabet symbols, multiple destinations per state/symbol and epsilon transitions. `simulate()` returns active-state trace and optionally one accepting path.
- `nfa/llm.py` contains Groq tool-schema generation, up to 3 attempts, structural/example validation, optional bounded regex equivalence verification, NFA-preference retry, explanations and injectable client support.
- `nfa/viz.py` creates static Graphviz DOT, with start arrow, double-circle accept states and optional active-state highlighting.
- `nfa/parse.py` has JSON load/save helpers.
- Existing tests cover core simulation, epsilon cycles, JSON roundtrip, Groq retry/validation, regex compilation, compaction, and DFA subset construction.

## Non-negotiable scope correction
The desired product is strictly an NFA learning/construction/simulation studio. Do not add or foreground DFA simulation or NFA-to-DFA conversion. Remove the NFA-to-DFA section from the Streamlit user interface and remove Regex→NFA from the primary product workflow. Do not delete underlying modules or tests blindly: preserve legacy code when tests or internal compatibility need it, but make sure it is not part of the NFA Studio user-facing experience. Keep Groq generation based on natural-language NFA descriptions; do not require regex as an intermediate representation.

## Branch workflow
1. Work only on `feat/nfa-studio-streamlit-upgrade`.
2. Never push changes to `main`.
3. Before edits, inspect all files and run baseline tests.
4. Commit in small logical commits, one phase at a time.
5. Run tests after each phase; do not claim tests pass unless executed.
6. Do not create placeholder controls, fake interactions, or TODO-only features.
7. Do not rewrite the NFA engine unless a verified gap requires it.
8. Do not change technologies: remain Python + Streamlit. No React, Vite, FastAPI or split frontend/backend.
9. At the end, leave the branch ready for review. Do not merge it into main.

## Phase 0 — Audit and baseline
- Inspect the full tree and all Python modules, including tests and examples.
- Run `python -m pytest -q` and record exact result.
- Run app startup/import checks where possible.
- Document the actual functions/APIs and dependencies.
- Identify which existing features can be retained directly.
- Produce a concise migration map before implementation.

## Phase 1 — Stabilize the Streamlit experience
- Redesign the existing Streamlit app using a clean, spacious light-first visual system with violet/blue accents; provide a dark theme if it can be implemented robustly.
- Organize the product into clear Streamlit pages/workspaces: Dashboard, NFA Editor, Simulation Lab, AI Assistant, Validation & Testing, Examples, Reports.
- Use Streamlit's native multipage/navigation support where it fits the installed version; avoid brittle CSS hacks tied to internal Streamlit DOM selectors.
- Centralize shared state in a well-defined `st.session_state` model. Use stable widget keys and callbacks; prevent state loss on reruns.
- Keep the graph canvas prominent and avoid excessive nested cards, cramped columns, clipping and overlapping panels.
- Make the application usable on common laptop widths and tablet widths.
- Keep every existing working NFA workflow accessible during the redesign.

## Phase 2 — Authoritative NFA model and visual editor
- Keep Python `NFA` as the mathematical authority.
- Add a canonical project/session model for the NFA plus separate visual layout metadata (coordinates, viewport, edge routing).
- Never let moving a node change automaton semantics.
- Implement genuine graph editing, not only static Graphviz rendering. Evaluate Streamlit-compatible components based on verified support for adding/moving/deleting nodes and edges, editing edge labels, self-loops and parallel edges.
- If no maintained component meets the requirements, implement a narrow custom Streamlit component or choose a realistic constrained editor and document the limits.
- Support add/rename/delete states, select start state, toggle accepting state, add/edit/delete transitions, epsilon moves, self-loops and parallel edges.
- Use stable transition IDs so multiple edges are never collapsed or overwritten.
- Provide an editable transition table. All graph/table edits must pass through the same canonical model and stay synchronized.
- Validate every edit and give useful errors without losing the previous valid state.

## Phase 3 — Simulation Lab
- Preserve `NFA.simulate()` acceptance semantics and epsilon-closure logic.
- Extend trace data only where needed, with tests.
- Provide manual step navigation and auto-play/pause/restart/speed controls using Streamlit-safe rerun/state patterns.
- Show active state sets, transitions used, epsilon closure, and final accept/reject result.
- Provide branch/dead-path explanation. Do not imply that one reconstructed accepting path represents all nondeterministic paths.
- Add computation-tree data based on configurations (input position, state), with cycle protection for epsilon cycles and bounded/lazy display so large trees do not freeze the UI. Display limits must never alter the engine's acceptance result.

## Phase 4 — Groq assistant
- Preserve `nfa/llm.py` generation/retry/verification and injectable client design.
- Keep API key server-side in environment/Streamlit secrets; never print it or persist it in UI state.
- Separate Generate NFA, Explain NFA, Explain Trace, and Suggest Improvements actions.
- All generated output must be parsed into `NFA` and validated by Python before it replaces the current project.
- For Suggest Improvements, produce a proposed change/diff and require user approval before applying it.
- Clearly distinguish structural validation and sample checks from a formal proof of language equivalence.
- Invalidate stale verification when the automaton changes.

## Phase 5 — Diagnostics and testing
- Add unreachable-state diagnostics, no-outgoing-transition warnings, unused alphabet warnings, malformed-edge errors and batch sample verification.
- Add random strings over the declared single-character alphabet, configurable length/count, with deterministic seed option.
- Preserve current engine constraint of one-character symbols unless a separately tested migration is agreed.
- Keep warnings separate from errors; do not reject valid NFAs just because they have unreachable states.

## Phase 6 — Projects and history
- Support multiple named local projects, save/open/rename/duplicate/delete and import/export.
- Prefer SQLite for durable local project metadata and JSON project payloads, or justify a simpler robust solution.
- Include visual layout in project persistence.
- Implement undo/redo for edits and up to 20 named snapshots. Debounce/group drag operations; do not create one snapshot per pointer movement.
- Add clear backup/export behaviour and handle storage errors safely.

## Phase 7 — Examples and reporting
- Add curated, mathematically tested NFA examples: strings ending in 01, containing 101, containing at least one 1, even number of 0s, epsilon-NFA, multiple accepting computation paths.
- Load examples directly into the canonical model.
- Add JSON import/export with schema versioning and validation.
- Add SVG and high-resolution PNG output.
- Add Quick PDF and Detailed Academic PDF reports with diagram, formal definition, transition table, trace, computation tree where bounded, diagnostics, sample checks and conclusion.
- Verify PDF pagination and diagram readability.

## Phase 8 — verification and release
- Run all existing and new tests.
- Add regression cases for strings ending in 01: `01`, `001`, `1101` accepted; `10`, `011`, empty string rejected.
- Test epsilon cycles, multiple destinations, parallel edge persistence, self-loops, serialization, editor/table sync, snapshots and report generation.
- Run Streamlit app and manually verify key workflows.
- Update README with Windows PowerShell setup/run/test commands and feature guide.
- Review diff for unrelated files, secrets, accidental deletions and generated artifacts.
- Summarize commit list, tests, known limitations and next steps.

## Technical caution
Streamlit reruns the script on interactions. Design session-state ownership before building multiple pages. Do not assume a graph library provides editing capabilities without testing. Avoid custom CSS that depends on unstable generated class names. If custom components are introduced, document build/runtime requirements and test browser-to-Python state synchronization.

## First action requested
Start Phase 0 now: audit the actual code on this branch, run baseline tests in the user's local Codex environment, and write the migration map. Do not implement all phases in one giant change. Complete and verify each phase in sequence.