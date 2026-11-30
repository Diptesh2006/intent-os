# ProofLoop v2: completion report

**Date:** 30 Nov 2026 · **Branch:** `main`

## Goal

Turn the single-scenario streetlight prototype into a **demo that wins**. The authority stays simulated, but everything the
audience sees is real: voice capture, AI intent parsing, stored photo evidence, an AI check of before/after photos, a map,
several live cases, and a director control that runs the story the same way every time.

## What changed

| Area | Before | After |
|---|---|---|
| Backend | One 150-line file; JSON file storage; Postgres configured but unused | Modular FastAPI app; SQLAlchemy on Postgres (SQLite locally); explicit state-machine table |
| Workflow | Dead ends (`NEEDS_INFORMATION`, `VERIFICATION_FAILED`); verify unguarded; resume lost state | Every state has a way forward; invalid actions return 409; pause/resume restores state |
| Compiler | Always "Repair broken streetlight" | 6 categories, word durations ("five days"), location phrases; LLM when configured |
| Evidence | Metadata only, file bytes discarded | Files stored and served; SHA-256 fingerprint; EXIF time/GPS |
| Verification | A yes/no from the user | **Proof engine**: vision model compares before / resolution / after photos, with offline verdicts for demo images |
| Letters | None | Complaint, reopening and escalation letters (LLM or template) |
| Deadlines | None | Deadline per category; fast-forward triggers breach and escalation |
| Frontend | Minified vanilla JS, one hard-coded card; UI could never reach "verified" | React + TS app: overview, intent detail, map, evidence vault, public proof card, capture modal, director panel |
| Live updates | Polling by hand | Server-Sent Events |
| Tests | 2 tests | 218 backend + 8 unit + 3 Playwright end-to-end |

## Verified

- `pytest`: 218 passed.
- `tsc --noEmit` clean; `vitest`: 8 passed; `vite build` succeeds.
- Playwright against the running dev servers: 3 passed. This covers the full streetlight story (false resolution caught →
  reopened → repaired → verified → proof card), compiling a spoken intention into a plan and creating it, and the map and evidence pages.
- SSE, evidence serving and the dev proxy were checked by hand with curl.

## Not verified

- **`docker compose up --build`** has not been run: Docker Desktop was not running and the disk was nearly full.
  The Dockerfiles, nginx config and compose file are written but untested.
- **Live AI paths** (NRouter transcription, compile, drafting, vision) are covered by mocked tests only. No real API key was used.
- **Microphone capture** was not exercised in a real browser with a microphone.

## Suggested next steps

1. Run `docker compose up --build` once with Docker running, then do a full pass with a real `NROUTER_API_KEY`.
2. Rehearse the 3-minute script in the README with the director panel.
3. Next product step after the demo: a real outbound channel (email to the ward office, or a municipal portal adapter)
   to replace `authority_sim`.
