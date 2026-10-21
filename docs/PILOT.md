# Pilot (v0.1.0): complete

The pilot is the first end-to-end version: a guided web app and command line that takes the CV you already have, makes it editable, tailors it
per audience, tests how machines read it, and builds the result. This page records what it contains, what has and has not been verified, and
what to do before showing it to other people.

## What the pilot contains
| Area | What exists |
|---|---|
| **Guided flow** | Guide screen, then **Import → Fix → Tailor → Test → Build** in one web page ([GETTING_STARTED.md](GETTING_STARTED.md)) |
| **Import** | PDF, DOCX, text, Markdown → editable CVML, review markers, text-placed check, scan of the original, before/after score ([IMPORT.md](IMPORT.md)) |
| **CVML language** | Grammar, validator (36 diagnostic codes), audience views and tags, structured claims, writing lints ([cvml.md](cvml.md), [WRITING.md](WRITING.md)) |
| **Tailoring** | Select-and-order only, verified on every run, with a decision log and job coverage ([TAILORING.md](TAILORING.md)) |
| **Output** | PDF, DOCX, HTML, Markdown, text, JSON, JSON Resume; four single-column styles ([RENDERING.md](RENDERING.md)) |
| **Scoring and optimiser** | Readability and job-match scores; presentation search and content suggestions ([SCORING.md](SCORING.md), [OPTIMISER.md](OPTIMISER.md)) |
| **Lab** | Transparent reference ATS, 72 differential experiments, 42 representation measurements, frozen repro cases ([RESULTS.md](RESULTS.md), [RESULTS_PHASE_E.md](RESULTS_PHASE_E.md)) |
| **Service** | Stateless FastAPI app with token auth, size/rate/concurrency limits, strict CSP ([API.md](API.md)) |
| **Deployment** | `Dockerfile`, `.dockerignore`, `render.yaml` ([DEPLOYMENT.md](DEPLOYMENT.md)) |

## Verified
- **322 automated tests** pass, including a headless-browser test of the whole journey (upload → review → tailor → score → build), the guide
  screen, the API-token flow, and a phone-sized screen.
- The install path the Dockerfile uses (clean virtualenv, non-editable install from only `pyproject.toml` and `src/`) runs the app.
- **Import** matched a hand transcription of two real CVs on 243 of 245 field checks, and round-trips exactly across 36 generated
  style/heading/format combinations; 150 fuzz inputs and several hostile files are handled ([IMPORT.md](IMPORT.md#how-well-does-it-work-validation-honestly)).
- The UI runs under a strict content-security policy with zero console errors.

## Not verified
| Not verified | Why it matters |
|---|---|
| **The Docker image build** | the sandbox had a Docker client but no daemon; build it once locally before relying on it |
| **A real Render deployment and `render.yaml`** | Render's documentation was unreachable; field names are from its documented format |
| **Any real ATS** | every score describes this project's own reference parsers. Testing real systems needs written permission ([scope-and-ethics.md](scope-and-ethics.md)); none was sought or given |
| **Word's own DOCX→PDF export** | only LibreOffice's exporter was exercised |
| **Browsers other than Chromium** | the UI uses standard features (`<dialog>`, `fetch`, `FileReader`) but was only run in Chromium |
| **Load and real instance sizes** | no load testing; heavy endpoints are capped by concurrency and rate limits instead |
| **CVs unlike the tested ones** | import was tuned on two CVs of one template family; tables, text boxes, icons and non-English headings are expected to be weaker |
| **Accessibility beyond the basics** | labels, focus handling and keyboard dismissal exist; no audit or screen-reader testing |

## Known limits (by design, for the pilot)
No OCR; English headings only; one visual style family (single column, four presets); no accounts, sharing or saved sessions (the server stores nothing,
so a closed tab loses unsaved work: copy the CVML out); no LibreOffice in the hosted image; import is heuristic and flags what it guessed.

## Before showing it to other people
1. `docker build -t phoenix-cvml .` locally and run it once.
2. Deploy on Render ([DEPLOYMENT.md](DEPLOYMENT.md#hosting-on-render)); keep the API token on; decide on `PHOENIX_ENABLE_IMPORT` (it parses untrusted files).
3. Review Render's log retention, and tell users plainly what the server keeps (nothing) and that their file is sent to it.
4. Try it on 5 to 10 CVs from different people and layouts. Look at the **text placed** figure and the review list for each: that is the
   quickest way to find what the importer gets wrong. Turn each failure into a synthetic test fixture ([DEVELOPMENT.md](DEVELOPMENT.md#working-on-the-importer)); never commit someone's real CV.
5. Remind testers that the scores are readability checks from a research baseline, not predictions of any employer's system.

## Candidate next steps (not commitments)
OCR for scanned PDFs; permissioned testing of a real ATS sandbox; a CI workflow; more import coverage (tables, non-English headings) driven by pilot
feedback; saved sessions without storing CVs server-side (for example an export/import of the working file); more visual styles.
