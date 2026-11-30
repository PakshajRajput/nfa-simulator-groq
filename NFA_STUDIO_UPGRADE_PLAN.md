# NFA Studio — Full Codex Upgrade Brief

## Mission

Upgrade the existing repository into a polished, professional, desktop-first **NFA Studio**: a visual NFA construction, learning, validation and simulation environment with Groq-powered natural-language assistance.

This is a migration of the existing project, not a disconnected rewrite. Preserve and reuse the proven Python NFA engine and Groq generation/verification logic wherever appropriate. Replace the Streamlit presentation layer with a modern React + TypeScript frontend and expose the Python engine through a FastAPI backend.

## 1. Branch safety and working rules — mandatory

Repository: `PakshajRajput/nfa-simulator-groq`

Work exclusively on this branch:

`feat/nfa-studio-streamlit-upgrade`

The branch was created from `main` at commit `bafd8ceea6e634bc73f96f590d6b02cbebcf8245`. A planning document was committed to this branch. Do not switch to or commit to `main`.

Rules:
1. Verify the current branch before making any change. If not on the specified feature branch, stop and ask rather than writing to another branch.
2. Never push, commit, or merge changes to `main`.
3. Do not merge the feature branch automatically. Leave it ready for review.
4. Inspect the entire repository before moving, deleting, or replacing files.
5. Run and record the existing test suite before implementation.
6. Commit small, coherent phases with descriptive commit messages.
7. After each phase, run relevant backend/frontend tests and builds. Report exact commands and results; never claim a test passed unless it was run.
8. Do not implement the entire migration in one enormous change.
9. Do not leave fake controls, nonfunctional buttons, mock-only features, placeholder pages or TODOs presented as completed functionality.
10. If a requirement cannot be implemented reliably, explain the limitation and propose the best practical alternative before silently reducing scope.

## 2. Product scope — NFA only

The application is strictly an **NFA and epsilon-NFA studio**.

The product must focus on:
- Building NFAs visually from scratch.
- Generating NFAs from natural-language descriptions using Groq.
- Editing generated NFAs manually.
- Editing the graph and transition table with live synchronization.
- Validating NFA structure and diagnosing issues.
- Simulating strings with nondeterministic parallel paths.
- Explaining accepting and rejecting computations.
- Visualizing computation trees and detailed execution traces.
- Testing manually entered and randomly generated strings.
- Saving projects, version snapshots and exports.
- Producing polished academic reports.

Do not turn this into a general automata toolkit. Do not build a DFA simulator, NFA-to-DFA converter, regex-to-NFA workflow, grammar tool, Turing machine tool or unrelated automata module. Existing regex/DFA modules may remain temporarily if legacy tests or internal compatibility require them, but they must not appear as product features or be used as a required intermediate representation. Do not delete legacy modules until dependencies and tests have been audited.

## 3. Existing repository — inspect and reuse

The repository currently contains a Python 3.10+ Streamlit application.

Files already identified:
- `app.py`: current Streamlit interface.
- `nfa/core.py`: NFA model, validation, epsilon closure and simulation.
- `nfa/llm.py`: Groq natural-language NFA generation, structured tool output, bounded retry/verification, explanations and injectable client.
- `nfa/viz.py`: Graphviz DOT generation.
- `nfa/parse.py`: JSON load/save helpers.
- `nfa/compact.py`: NFA simplification utilities.
- `nfa/regex.py` and `nfa/convert.py`: legacy regex and DFA-related functionality; not part of the new product scope.
- `tests/test_nfa.py`: existing tests.
- `requirements.txt`, `README.md`, examples and CLI files.

Important existing engine properties observed:
- One start state.
- Multiple accepting states.
- Single-character alphabet symbols.
- Multiple destinations for the same state and input symbol.
- Epsilon transitions and epsilon-closure traversal.
- Active-state-set simulation.
- Acceptance/rejection result, per-input-step active-state trace and one reconstructed accepting path.
- Structural validation.
- Groq generation currently asks for accepted/rejected examples and verifies them with Python; it can retry up to three attempts.
- The Groq client can be injected for tests.
- Existing verification of examples and optional regex comparison is not a formal proof of language equivalence.

Before implementation, inspect the current branch files again. Do not rely only on this summary. Build a migration map showing:
- What can be reused unchanged.
- What needs an adapter.
- What needs extension.
- What is UI-only and will be replaced.
- What legacy modules should remain untouched for now.
- Existing test coverage and gaps.

Preserve the mathematical behaviour of `NFA` and `NFA.simulate()` unless a specific bug or missing requirement is demonstrated and covered by tests.

## 4. Target technology and architecture

### Frontend
- React
- TypeScript
- Vite
- Tailwind CSS
- React Flow via `@xyflow/react` for the visual graph editor
- Zustand for application/editor state
- Framer Motion or lightweight CSS/SVG animation for simulation visuals
- Vitest and React Testing Library for frontend tests

### Backend
- Python
- FastAPI
- Pydantic request/response schemas
- Existing `nfa/` engine reused as the mathematical core
- Pytest for backend tests
- ReportLab for PDF reports

### Deployment
- Frontend: Vercel
- Backend: Render or Railway (choose one after checking deployment constraints)
- Groq API key must remain exclusively on the backend.
- Configure CORS narrowly for the deployed frontend origin.
- Provide `.env.example`; never commit secrets.
- No account/login system in v1.
- No cloud database in v1. Projects are stored locally in the browser using IndexedDB.

Keep the backend modular so future providers or storage options can be added, but do not over-engineer v1.

## 5. UX and visual design

Create a professional, polished, spacious interface with a light theme as the primary experience:
- White/light panels and generous whitespace.
- Soft blue, violet, mint and coral accents.
- Clear typography, strong hierarchy and consistent spacing.
- Avoid cramped layouts, excessive borders, excessive gradients and unnecessary decoration.
- Provide a coherent dark theme.
- Desktop-first, responsive for tablets.
- The graph canvas must be the largest and most important workspace.
- Side panels should be collapsible; canvas should support full-screen mode.
- Make loading, success, warning, error and empty states clear and consistent.

Suggested main workspace:
- Left sidebar: projects, examples, AI assistant and editor tools.
- Center: large interactive NFA graph canvas.
- Right panel: selected state/transition properties, transition table, validation and explanations.
- Bottom expandable panel: simulation controls, trace timeline, computation tree and dead-path details.

Use a consistent component system. Do not use arbitrary one-off styles for every screen.

## 6. Canonical data model — single source of truth

Design a versioned canonical NFA project schema. The mathematical automaton and its visual layout must be separate.

Mathematical model:
- states
- alphabet
- start_state
- accept_states
- transitions, including epsilon transitions
- stable transition IDs to distinguish parallel edges

Visual metadata:
- state coordinates
- edge curve/offset data for parallel edges and self-loops
- viewport zoom and pan
- optional editor display metadata

Moving a state must never change the NFA's language or transition semantics.

The graph editor, transition table, validation, simulator, AI assistant, computation tree, explanations and reports must all use the same canonical model. Never maintain separate graph and table copies that can drift out of sync.

Use a schema version and migration strategy for JSON import/export. Validate imported projects before loading them. Preserve compatibility with the existing NFA JSON format through a tested adapter.

Do not assume the old transition dictionary alone can preserve visual edge identity. Introduce stable transition IDs in the project/editor representation and convert to the engine's transition representation through a tested adapter.

## 7. Interactive NFA graph editor

Use React Flow to build a real editor, not a static image.

Required capabilities:
- Add, select, drag, rename and delete states.
- Set exactly one start state.
- Toggle accepting status for any state.
- Create transitions by drag-to-connect and click-to-connect.
- Edit transition labels.
- Delete transitions.
- Support epsilon transitions.
- Support parallel edges between the same pair of states.
- Support self-loops.
- Display start arrow and double-circle accepting states.
- Highlight selected states/edges.
- Zoom, pan, fit-to-view and full-screen canvas.
- Provide clear empty-canvas guidance.
- Provide undo/redo for graph edits.

The transition table must update immediately after graph changes. Table edits must update the graph immediately. Both must update the same canonical model and trigger validation.

Ensure parallel transitions are not collapsed into one edge or overwritten. Test edge IDs, serialization and round-trip behaviour.

## 8. Backend API

Create a FastAPI backend with documented schemas and consistent error responses. Suggested endpoints:

- `GET /api/health`
- `POST /api/nfa/validate`
- `POST /api/nfa/simulate`
- `POST /api/nfa/diagnostics`
- `POST /api/nfa/generate`
- `POST /api/nfa/explain`
- `POST /api/nfa/explain-trace`
- `POST /api/nfa/suggest-improvements`
- `POST /api/reports/pdf`
- `POST /api/reports/svg`
- `POST /api/reports/png`

These are proposed API boundaries; adjust them if a cleaner design is justified. Keep API handlers thin. Put engine adaptation, Groq calls, diagnostics and report creation in service modules.

Use Pydantic validation and return useful errors. Do not expose stack traces, environment variables, API keys or internal secrets to the browser.

## 9. Simulation and computation tree

The existing engine uses active-state sets for correct NFA acceptance. Preserve that efficient mathematical approach.

Extend the simulation response to support rich UI animation. It should include, where applicable:
- accepted/rejected
- original input string
- initial epsilon closure
- input position and consumed symbol for each step
- active states before consuming the symbol
- transitions taken, including source, symbol and destination
- states reached after consuming the symbol
- epsilon transitions taken after consumption
- states after epsilon closure
- final active states
- accepting path or paths where available
- dead branches/path termination reasons
- computation-tree data or a way to request it

Important distinction:
- Active-state-set simulation merges configurations that reach the same state at the same input position.
- A computation tree must preserve individual path histories for visualization.
- Do not claim that the single accepting path returned by the current engine represents every possible computation.
- Protect against epsilon cycles.
- Use lazy expansion or a configurable display cap for large computation trees. The cap must affect only visualization, never the actual acceptance result.
- Explain why branches die: missing transition, input exhausted in a non-accepting state, or other precise reason.
- Support both automatic playback and manual step-by-step mode.
- Include play, pause, restart, previous/next step and speed controls.
- Animate parallel paths clearly and distinguish active, successful, rejected and dead paths.

Test empty input, epsilon cycles, multiple accepting paths, multiple transitions on the same symbol and rejected strings.

## 10. Groq AI assistant

Preserve the existing Groq generation/verification design and injectable client pattern, but adapt it to FastAPI.

AI actions must be separate:
1. **Generate NFA** — natural-language description to structured NFA JSON.
2. **Explain NFA** — explain states, transitions, start/accept states and the recognized language at an appropriate level.
3. **Explain Trace** — explain the execution of a particular input.
4. **Suggest Improvements** — propose simplifications or clarity improvements.

Generation pipeline:
Natural-language description → Groq structured output → Pydantic/schema validation → Python NFA validation → optional sample verification → canonical project model → graph editor.

Rules:
- Python validation is authoritative for structural correctness and sample execution.
- A model-generated NFA that passes a finite sample set is not thereby formally proven equivalent to the user's intended language.
- Clearly show verification level: structurally valid, sample tests passed/failed, and language equivalence not formally proven unless an actual formal method is implemented.
- Never silently overwrite user edits with an AI response.
- Suggest Improvements must show a proposed change/diff and require explicit user approval before applying it.
- Preserve the original generated version for comparison where practical.
- Revalidate after every manual edit and mark previous validation as stale.
- API keys must be read only by backend configuration from environment variables. Never expose the Groq key in frontend code, API responses, logs or browser storage.
- Keep Groq model selection configurable through backend environment settings.

## 11. Validation, diagnostics and test strings

Provide layered validation:

**Structural errors**
- Missing states or invalid state names.
- Invalid/missing start state.
- Unknown accepting states.
- Unknown transition sources/destinations.
- Symbols outside the alphabet.
- Invalid epsilon representation.
- Malformed transition data.

**Warnings**
- Unreachable states.
- States with no outgoing transitions.
- Alphabet symbols not used by any transition.
- Potentially suspicious but still valid structures.

Do not reject a mathematically valid NFA merely because it contains unreachable states or dead-end states.

Provide:
- User-entered test strings.
- Batch accepted/rejected example checks.
- Random test-string generator over the declared alphabet.
- Configurable number and maximum length.
- Optional reproducible random seed.
- Clear result list and summary.

Keep single-character alphabet symbols in v1 to match the existing engine. Token/multi-character alphabets are future scope, not a reason to destabilize the current model.

## 12. Projects, browser storage, undo/redo and snapshots

Support multiple named local projects:
- Create
- Open
- Rename
- Duplicate
- Delete with confirmation
- Auto-save
- Import/export JSON

Use IndexedDB for browser-side project storage. Handle quota errors and storage failures visibly. Do not imply that local projects automatically sync between browsers or devices. Encourage periodic JSON backups.

Include:
- Undo/redo for editing operations.
- Up to 20 named snapshots per project.
- Restore a snapshot.
- Show snapshot name and timestamp.
- Group/debounce drag operations so a single drag does not create hundreds of history entries.
- Persist visual layout and viewport as part of the project.

No user accounts or cloud database in v1.

## 13. Examples library

Include curated, tested textbook examples such as:
- Binary strings ending with 01.
- Strings containing 101.
- Strings containing at least one 1.
- Strings with an even number of 0s.
- An epsilon-NFA example.
- An NFA with multiple accepting computation paths.

Each example should include:
- Natural-language problem statement.
- Formal NFA definition.
- Graph layout.
- Transition table.
- A few accepted and rejected strings.
- A concise explanation.

Load examples into the editor as editable projects. Verify every example with automated tests.

## 14. Exports and academic reports

Support:
- Versioned JSON import/export including graph layout.
- SVG graph export.
- High-resolution PNG export.
- Quick PDF report.
- Detailed Academic PDF report.

Quick PDF should include:
- Problem statement or language description.
- NFA diagram.
- Formal definition.
- Transition table.
- Test input and result if selected.

Detailed Academic PDF should additionally include:
- State and transition explanation.
- Epsilon-closure details.
- Execution trace.
- Computation tree when within configured bounds.
- Accepted/rejected path discussion.
- Structural diagnostics.
- Sample verification results.
- Clear conclusion and verification limitations.

Use ReportLab for PDFs. Ensure diagrams are legible, pages do not clip, tables can span pages, and long traces/computation trees are bounded or paginated sensibly.

## 15. Suggested project layout

Adapt to the actual repository after audit; do not blindly move files.

```text
nfa-simulator-groq/
  nfa/                         # preserve existing mathematical engine
  backend/
    app/
      main.py
      api/
      schemas/
      services/
      config.py
    tests/
    requirements.txt
  frontend/
    src/
      app/
      components/
        graph/
        editor/
        simulation/
        ai/
        reports/
      stores/
      services/
      types/
    package.json
    vite.config.ts
  tests/                       # retain or migrate existing tests carefully
  examples/
  docs/
  .env.example
  .gitignore
  README.md
```

Potential frontend modules:
- `NFACanvas.tsx`
- `StateNode.tsx`
- `TransitionEdge.tsx`
- `TransitionTable.tsx`
- `AutomatonProperties.tsx`
- `SimulationControls.tsx`
- `SimulationTrace.tsx`
- `ComputationTree.tsx`
- `AIAssistant.tsx`
- `VerificationPanel.tsx`
- `automatonStore.ts`
- `simulationStore.ts`
- `historyStore.ts`
- `api.ts`
- `automaton.ts`

## 16. Migration phases and checkpoints

Do these sequentially. Do not skip ahead if the current phase is failing.

### Phase 0 — Audit and baseline
- Verify branch and clean working tree.
- Inspect every source file, test, example and dependency.
- Run existing tests and record exact output.
- Identify Streamlit-specific code and UI entry points.
- Map all imports and dependencies before moving files.
- Write a migration map and proposed file structure.
- Commit the audit document.

### Phase 1 — Backend extraction
- Preserve existing `nfa/` engine.
- Create FastAPI app and Pydantic schemas.
- Add adapters between canonical project JSON and existing `NFA` class.
- Move/reuse Groq service without Streamlit dependency.
- Replace Streamlit secrets fallback with backend environment configuration.
- Add health, validate, simulate and generation endpoints.
- Add tests for API schemas, engine adapter and endpoints.
- Verify the old engine tests still pass.

### Phase 2 — Frontend foundation
- Create React + TypeScript + Vite frontend.
- Add Tailwind, React Flow, Zustand and required testing tools.
- Build shared design tokens and light/dark theme.
- Build app shell, navigation, responsive layout and API client.
- Add clear loading/error/empty states.
- Ensure frontend can call local FastAPI backend.

### Phase 3 — Visual editor
- Build graph canvas and editable state/transition nodes.
- Add self-loops and parallel edges with stable IDs.
- Add transition table and live synchronization.
- Add properties panel and validation feedback.
- Add graph undo/redo.
- Test graph/table/model synchronization and serialization.

### Phase 4 — Simulation Lab
- Connect simulator endpoint.
- Add manual and automatic playback.
- Add active-state and transition animation.
- Add computation tree, trace and dead-path explanations.
- Test epsilon cycles and branching behaviour.
- Ensure visualization caps do not change mathematical results.

### Phase 5 — AI assistant
- Integrate Groq generation, explanation, trace explanation and improvement proposals.
- Validate all generated output with Python before loading it.
- Add verification labels and stale-validation handling.
- Add approval flow for suggested changes.
- Test using fake/injected Groq clients; do not require a real API key for unit tests.

### Phase 6 — Diagnostics and test generation
- Add structural errors and non-blocking warnings.
- Add batch string testing and random string generator.
- Add reproducible seed option.
- Test edge cases and regression examples.

### Phase 7 — Projects, history and examples
- Add IndexedDB project management and auto-save.
- Add JSON import/export with schema versioning.
- Add 20 named snapshots and undo/redo integration.
- Add textbook example library and verify all examples.

### Phase 8 — Reports and exports
- Add SVG and high-resolution PNG.
- Add Quick and Detailed Academic PDF.
- Test layout, pagination, large traces and export/import fidelity.

### Phase 9 — Deployment and release readiness
- Add production frontend/backend configurations.
- Configure environment variables, CORS and health checks.
- Deploy frontend to Vercel and backend to Render or Railway.
- Verify deployed API connectivity and confirm Groq key is never exposed.
- Update README with local development, tests, environment setup and deployment instructions.
- Run all backend/frontend tests and production builds.
- Review all changed files and branch diff.
- Leave the branch unmerged and provide a release report.

## 17. Required test plan

Preserve all relevant existing tests and add tests for the new architecture.

Core regression for the NFA that recognizes binary strings ending in 01:
- Accept: `01`, `001`, `1101`.
- Reject: `10`, `011`, empty string.

Also test:
- Epsilon closure with epsilon cycles.
- Empty-string acceptance through epsilon transitions.
- Multiple destinations on one symbol.
- Multiple accepting paths.
- Dead branches.
- Missing transitions.
- Invalid symbols.
- Unknown state references.
- Graph edge IDs and parallel edge persistence.
- Self-loop serialization.
- Graph ↔ transition-table synchronization.
- Undo/redo and named snapshot restoration.
- IndexedDB save/reload behaviour.
- JSON schema migration and round-trip.
- Groq retry/error handling using fake clients.
- Stale verification after edits.
- PDF generation and pagination.
- SVG/PNG export.
- API error handling, CORS and secret exposure.
- Frontend and backend production builds.

## 18. Definition of done

The project is ready for review only when:
- The new React frontend runs and communicates with FastAPI.
- The existing Python NFA engine is reused and its tests remain passing.
- The graph editor is genuinely editable.
- Graph and transition table stay synchronized.
- NFA and epsilon-NFA simulation works correctly.
- Parallel paths, computation tree and trace are usable.
- Groq actions work through the backend with no secret leakage.
- Projects save locally and can be exported/imported.
- Undo/redo and named snapshots work.
- SVG, PNG and both PDF report modes work.
- The UI is polished, responsive and supports light/dark themes.
- Documentation and deployment configuration are present.
- All test/build results are reported honestly.
- All changes remain on `feat/nfa-studio-streamlit-upgrade`; nothing is merged into `main`.

## 19. Start here

First verify that you are on `feat/nfa-studio-streamlit-upgrade`. Then perform Phase 0 only: audit the full repository, run baseline tests, produce the migration map and commit that audit.

After Phase 0 is complete, continue sequentially through the phases. You are expected to implement and test the application, not merely describe what should be done. If a requirement needs a design decision, make the safest reasonable choice consistent with this brief and document it. Ask only when blocked by a genuinely consequential ambiguity.

At every checkpoint, summarize:
- Files created/modified/deleted.
- Functionality completed.
- Tests and exact results.
- Known limitations.
- Next phase.

Never sacrifice NFA correctness for UI convenience, and never modify `main`.
