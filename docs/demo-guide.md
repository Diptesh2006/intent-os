# ProofLoop demo guide

Use this to run the app, check that everything works, and rehearse the demo.

---

## 1. What has been built

| Part | What it does | Where |
|---|---|---|
| Voice capture | Mic button. Uses the browser's live speech recognition (Chrome/Edge). Server speech-to-text is used if the browser has none | `frontend/src/hooks/useVoice.ts` |
| Intent compiler | Turns a sentence into a plan: category, department, deadline, location, what "done" means. Rules offline; LLM when `NROUTER_API_KEY` is set | `backend/app/services/compiler.py` |
| State machine | Every step of a case (approve → file → resolved → proof check → reopen → verified). Wrong actions are refused | `backend/app/workflow/machine.py` |
| Letters | Complaint, reopening and escalation letters. Templates offline; LLM with a key | `backend/app/services/drafting.py` |
| Proof engine | Compares before / resolution / after photos. Demo photos use stored verdicts; your own photos go to the vision model when a key is set | `backend/app/services/verifier.py` |
| Simulated authority | Assigns crew, closes with a bad photo, repairs for real, misses deadlines | `backend/app/services/authority_sim.py` |
| Evidence vault | Stores uploaded photos with a SHA-256 fingerprint and EXIF time/GPS | `backend/app/services/storage.py` |
| Live updates | The page updates by itself when anything changes | `/api/stream` |
| Screens | Overview, case page, map, evidence, shareable proof card | `frontend/src/pages/` |
| Director panel | Buttons that play the authority's part, skip time, autoplay, reset | `frontend/src/components/DirectorPanel.tsx` |
| Demo data | 4 cases: streetlight (the walkthrough), pothole (verified), garbage (false closure caught), water leak (needs a photo) | `backend/app/seed/` |
| Tests | 219 backend, 8 frontend unit, 3 browser end-to-end | `backend/tests/`, `frontend/src/**/*.test.ts`, `frontend/e2e/` |

**Competition rule ("public, starts without any secret keys"):** met. The repo is public, `.env` is never committed, and
a fresh clone with no keys starts and passes all end-to-end tests.

---

## 2. Start it

Needs Python 3.12+ and Node 22+. Use two terminals.

```bash
# Terminal 1: API on :8000
cd backend
pip install -r requirements-dev.txt      # first time only
python -m uvicorn app.main:app --port 8000

# Terminal 2: web app on :3000
cd frontend
npm install                              # first time only
npm run dev
```

Open **http://localhost:3000** in **Chrome or Edge**. The API docs are at http://localhost:8000/docs.

**Optional settings** go in `.env` in the project root (copy `.env.example`):

| Setting | Effect |
|---|---|
| `PROFILE_NAME=Diptesh` | Greeting shows your name instead of "Citizen" |
| `NROUTER_API_KEY=...` | Live AI for compile, letters and photo checks. Each AI step adds roughly 10 seconds |

Restart the API after changing `.env`.

**If port 8000 is taken** (Docker often holds it), use another port and point the web app at it:
```bash
python -m uvicorn app.main:app --port 8001
# in frontend, Windows cmd:
set API_URL=http://localhost:8001 && npm run dev
# PowerShell:
$env:API_URL="http://localhost:8001"; npm run dev
```

Docker (`docker compose up --build`) is set up, but this laptop's Docker store is damaged, so run without it for now.

---

## 3. Five-minute pre-demo check

Do this every time before you present.

| # | Check | How | Expected |
|---|---|---|---|
| 1 | API is up | Open http://localhost:3000/api/health | `{"status":"ok","mode":"demo"}` |
| 2 | AI mode | Open http://localhost:3000/api/provider-status | `"ai_provider":"offline"` (no key) or `"nrouter"` (key loaded) |
| 3 | Fresh start | Shift+D → **Reset demo** | Overview shows 4 cases; streetlight says "Awaiting approval" |
| 4 | Mic | Speak a new intention → tap mic → allow → say a sentence → tap again | Words appear in the box as you talk |
| 5 | Map loads | Click **Map** | 4 pins on a Bengaluru map (needs internet for map tiles) |
| 6 | Story runs | Shift+D → **Autoplay** | Streetlight goes all the way to "Verified complete" |
| 7 | Reset again | Shift+D → **Reset demo** | Back to the start, ready to present |

Also: close other tabs, set browser zoom to 100–110 %, turn off notifications, and keep the laptop on power.

---

## 4. The demo script (3 minutes)

1. **Overview.** "Four real cases: one verified, one where we caught a false closure, one waiting for a photo, and this streetlight."
2. **Speak.** Click *Speak a new intention*. Talk, or click an example sentence. Click *Compile into a plan*: you see the category, department, deadline and map pin. Close it.
3. **Streetlight.** Open it → **Approve plan and complaint** → **File complaint**. A reference number and deadline appear.
4. **Shift+D → Mark resolved (bad photo).** The screen shows **Authority says: Resolved ✓ / Proof says: Not proven ✗**. *Pause here. This is the key moment.*
5. **No, still broken** → **Approve reopening request** → show the letter → **Send reopening request**.
6. *(Optional)* Director → **+72 h**. Missed deadline → automatic escalation letter.
7. Director → **Mark repaired (real fix)** → the proof check says Fixed ✓ → **Yes, it's fixed**.
8. **Open the shareable proof card.** Closing line: *"The authority said it was resolved. The evidence said otherwise."*

Backup: if anything goes wrong, Shift+D → **Reset demo**, or **Autoplay** to run it by itself.

---

## 5. Check each feature by hand

| Feature | Steps | What you should see |
|---|---|---|
| Compiler | Type "Big pothole on 5th Cross for two weeks" → Compile | Pothole · Roads & Infrastructure · 2 weeks · location "5th Cross" |
| Missing info | Type "Garbage not collected" (no place) → Compile | It asks for the location / a photo before you can approve |
| Add missing info | Open the **water leak** case → add a photo | Moves on to "Awaiting approval" |
| Wrong action blocked | http://localhost:8000/docs → try `verify` on a case that isn't waiting for verification | HTTP 409 with a reason |
| Evidence | Open **Evidence**, click a photo | Photo, SHA-256 fingerprint, time; before/after slider |
| Upload your own photo | On a case waiting for verification, add a photo | Appears in the evidence list; the proof check reruns |
| Deadline / escalation | After filing, Director → **+72 h** | "Deadline missed · escalated" plus an escalation letter |
| Pause / resume | On a case, Pause then Resume | Returns to exactly the step it was paused at |
| Live updates | Open the same case in two tabs; click a director button in one | The other tab updates by itself |
| Proof card | Open `/proof/demo-pothole` | A read-only card with milestones and a before/after slider |

---

## 6. Run the tests

```bash
cd backend  && python -m pytest -q        # expect: 219 passed
cd frontend && npx tsc --noEmit           # expect: no output (no type errors)
cd frontend && npm test                    # expect: 8 passed
cd frontend && npx playwright test         # app must be running on :3000; expect: 3 passed
```

Playwright leaves the streetlight case finished, so press **Reset demo** afterwards.
The first time on a new machine, run `npx playwright install chromium` first.

---

## 7. If something goes wrong

| Problem | Cause | Fix |
|---|---|---|
| Page loads but shows errors or no cases | API not running, or on a different port | Start the API; check http://localhost:3000/api/health; set `API_URL` if not on 8000 |
| `address already in use` on 8000 | Docker or an old server holds the port | Use `--port 8001` and `API_URL` (see section 2) |
| No mic button | Browser has no speech recognition (Firefox, Brave) | Use Chrome or Edge, or type |
| "Microphone permission was denied" | Mic was blocked | Click the lock icon in the address bar → allow the microphone → reload |
| "Speech recognition needs internet" | Chrome/Edge send speech to their servers | Connect to the internet, or type |
| Compile or letter takes about 10 seconds | Live AI is on (key in `.env`) | Expected. Talk through it, or remove the key for instant offline mode |
| Server transcription fails | NRouter's guardrail blocks audio uploads | Set the guardrail to "warn" in NRouter organization settings (browser voice works anyway) |
| Map is grey | No internet for map tiles | Connect to the internet; the rest of the app still works |
| Demo is in a strange state | Steps clicked out of order | Shift+D → **Reset demo** |
| Greeting says "Citizen" | `PROFILE_NAME` not set | Add `PROFILE_NAME=YourName` to `.env`, restart the API |

---

## 8. Not done yet / ideas for next

- **Docker on this laptop**: free disk space, then use Docker Desktop's *Troubleshoot → Clean / Purge data*. That deletes all local Docker images and volumes. Then run `docker compose up --build`.
- **Server speech-to-text**: blocked by the NRouter guardrail. Alternatively, add Gnani AI for Kannada and Hindi voice (needs their API docs and a key in `.env`).
- **Live AI not rehearsed on stage**: if you plan to present with the key, run the script once with it.
- **Real authority**: the authority is simulated. Next step: email to the ward office, or a municipal portal adapter.
