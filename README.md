# IntentOS · ProofLoop

**Speak an intention. Get a *verified* outcome.**

Civic complaint portals close tickets. They don't fix streetlights. ProofLoop sits between the citizen and the authority:
it turns a spoken complaint into a formal plan, files it, tracks the deadline, and when the authority says
"resolved" it **checks the evidence**. If the photo doesn't prove the fix, ProofLoop drafts the reopening request and
keeps going until the citizen, the evidence and the authority all agree.

```
 speak ──▶ compile plan ──▶ approve ──▶ file ──▶ authority "resolved"
                                                      │
                                          proof engine checks photos
                                          ┌───────────┴───────────┐
                                      VERIFIED                UNVERIFIED
                                          │                       │
                                  citizen confirms        reopen (drafted letter)
                                          │                       │
                                   ✅ proof card ◀─── repair ◀────┘
```

## Run it

```bash
docker compose up --build
```

Open http://localhost:3000. The API docs are at http://localhost:8000/docs.

**No keys needed.** Without keys, ProofLoop runs on its offline engines: a rules-based intent compiler, template letters, and
stored verdicts for the bundled demo photos. Put `NROUTER_API_KEY` in `.env` (see `.env.example`) to switch on live AI:

| Capability | Offline | With `NROUTER_API_KEY` |
|---|---|---|
| Voice | Browser speech recognition, or typing | Server speech-to-text (`NROUTER_TRANSCRIPTION_MODEL`) |
| Intent compiler | Keyword rules (6 categories, durations, locations) | LLM (`NROUTER_MODEL`), merged over the rules |
| Letters | Templates | LLM-drafted complaint, reopening and escalation letters |
| Proof check | Stored verdicts for demo photos; otherwise "inconclusive" | Vision model compares before / resolution / after photos |

Demo seeding always uses the offline engines, so every reset starts from the same state.

### Deploy (one service, free)

[Render](https://render.com): **New → Blueprint**, pick this repo. [`render.yaml`](render.yaml) builds
[`Dockerfile.web`](Dockerfile.web), which serves the web app and the API from one URL with no keys needed. The free plan
sleeps after 15 minutes idle (the first visit then takes about a minute) and restarts from the seeded demo.
Add `NROUTER_API_KEY` in the dashboard to switch on live AI.

### Local development

```bash
# API (SQLite by default)
cd backend && pip install -r requirements-dev.txt && uvicorn app.main:app --reload --port 8000
# Web app (proxies /api to :8000)
cd frontend && npm install && npm run dev        # http://localhost:3000
```

## The 3-minute demo

Press **Shift + D** (or click **🎬 Director** in the sidebar) to open the director panel. Every step below is one button in it,
or you can click through as the citizen.

1. **Overview.** Four live cases: a pothole already verified, a garbage pile where the proof check caught a false
   closure, a water leak waiting for a photo, and the streetlight we'll walk through.
2. **Speak.** Click *Speak a new intention*. Talk or type, and the plan review shows the category, the department, the deadline, a map pin, and what
   "done" means. *(Optional: create it to show the capture flow.)*
3. **Streetlight → Approve.** Read the drafted complaint, then approve. **File** it: you get a reference number and a 72-hour deadline.
4. **Director: Mark resolved (bad photo).** The authority closes the case with an unusable photo.
   The screen splits: **Authority says: Resolved ✓ / Proof says: Not proven ✗**, with the reasons. This is the key moment.
5. **No, still broken → Approve reopening.** ProofLoop drafts a reopening letter that cites the reference, dates and evidence.
   Send it.
6. *(Optional)* **+72 h.** Fast-forward time to show a missed deadline, an automatic escalation and the escalation letter.
7. **Director: Mark repaired (real fix).** The new photo passes the proof check. **Yes, it's fixed.**
8. **Proof card.** Open the shareable card: *"The authority said it was resolved. The evidence said otherwise."* Use it as the closing slide.

**Autoplay** in the director panel runs the whole story by itself. **Reset demo** restores the four seeded cases.

## Architecture

```
frontend/  React 18 + Vite + TypeScript, TanStack Query, React Router, Leaflet (OSM tiles)
  src/api/schema.d.ts      generated from the API's OpenAPI spec (npm run gen:api)
  src/components/          NextStep (state-driven action panel), CaptureModal, DirectorPanel, Evidence…
  nginx.conf               serves the build, proxies /api (SSE-safe)

backend/   FastAPI + SQLAlchemy 2 (Postgres in compose, SQLite locally/tests)
  app/workflow/machine.py  the state machine: one transition table, 409 on anything else
  app/workflow/service.py  use cases (create, clarify, approve, execute, verify, follow-up, fast-forward…)
  app/services/            compiler · drafting · verifier (proof engine) · authority_sim · llm · storage · events (SSE)
  app/seed/                demo scenarios + generated illustrations (python -m app.seed.make_assets)
```

The state machine is the core:
`NEEDS_INFORMATION → AWAITING_APPROVAL → READY_TO_SUBMIT → SUBMITTED → ACKNOWLEDGED → (IN_PROGRESS) →
AWAITING_USER_VERIFICATION → VERIFIED_COMPLETE`, with the loop
`AWAITING_USER_VERIFICATION → FOLLOW_UP_REQUIRED → REOPEN_REQUESTED → IN_PROGRESS → …`, plus pause, resume and cancel.
Every change is written to the audit timeline and pushed to the browser over `/api/stream`.

Evidence files are stored with a SHA-256 fingerprint and EXIF capture time/GPS when the photo has them.

## Tests

```bash
cd backend  && python -m pytest -q          # 218 tests: transition table, golden path, compiler, verifier (mocked LLM), evidence
cd frontend && npm test                      # unit tests: state mapping, director beats, proof milestones
cd frontend && npx playwright test           # end-to-end against a running app on :3000
```

The authority is **simulated**. There is no real municipal integration yet.
