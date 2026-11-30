# Phase 9: deployment and final audit

## Deployment configuration

- `render.yaml` defines the FastAPI service, its health check, and the two backend environment variables. Add `GROQ_API_KEY` as a secret in Render when AI features are enabled. Set `NFA_STUDIO_CORS_ORIGINS` to the exact deployed Vercel origin.
- `frontend/vercel.json` defines the Vite production build and static output. Configure `VITE_API_URL` in Vercel with the deployed API base URL (for example, `https://your-api.example.com`). The value must not include `/api` because the client adds the route paths.
- `frontend/.env.example` documents the local API URL. No credentials are stored in the frontend.

## Release steps

1. Connect the repository to Render and deploy the Blueprint from `render.yaml`.
2. Configure the backend environment variables and verify `/api/health`.
3. Deploy `frontend/` to Vercel with `VITE_API_URL` set to the backend origin.
4. Set the backend CORS origin to the deployed frontend origin, redeploy the service, and verify frontend-to-API requests.

This repository contains deployment configuration only. No hosting account, production secret, domain, or live deployment was available during this phase.

## Product-surface audit

The shipped client and API are NFA-only. There is no regex-to-NFA UI or API route and no DFA conversion UI or API route. Python regex/DFA utilities remain internal to the existing engine and its compatibility tests; the Streamlit entry point has been retired.

## Verification

Phase 9 verification completed on 2026-12-01:

- `python -m pytest -v` — **148 passed**.
- Frontend Vitest — **11 passed**.
- TypeScript project build (`tsc -b`) — passed.
- Vite production build — passed; generated the production bundle.
- OpenAPI inspection listed only NFA, AI, health, and report endpoints; there are no regex conversion or DFA conversion routes.
- `git diff --check` reports one trailing-whitespace line in the pre-existing modified `nfa/viz.py`; it is outside this phase's deployment and documentation edits.
