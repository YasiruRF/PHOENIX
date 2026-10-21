# Tech stack, running it, and hosting on Render

## What exists
| Piece | State |
|---|---|
| CLI (`cvml`, `python -m phoenix.*`) | done |
| HTTP API ([API.md](API.md)) | done: FastAPI, stateless |
| Web UI | done: a single static page served by the same process (plain HTML/CSS/JS, no build step) |
| Container | `Dockerfile` + `.dockerignore` |
| Render | `render.yaml` Blueprint |

### Stack
| Layer | Technology | Notes |
|---|---|---|
| Language | Python (tested on 3.13; declared ≥ 3.10) | |
| API + UI server | FastAPI + uvicorn | one process serves `/api/*` and the UI; no database, no queue, no cache |
| Frontend | vanilla HTML/CSS/JS | no framework or bundler; user content is only ever inserted with `textContent` |
| Grammar / parser | ANTLR4 4.13.2 (`antlr4-python3-runtime` pinned) | Java only to regenerate the parser; generated code is committed |
| Models | Pydantic v2 | |
| PDF in/out | PyMuPDF, pypdf, pdfminer.six, ReportLab | three independent extractors; deterministic output |
| DOCX | python-docx | optional LibreOffice (`soffice`) only for the lab's `docx>pdf` experiment |
| Lab storage | SQLite file (gitignored) | lab experiments only, synthetic data |
| Tests | pytest, jsonschema, httpx/httpx2, optional Playwright | see [DEVELOPMENT.md](DEVELOPMENT.md) |

## Run it locally
```bash
pip install ".[api]"
uvicorn phoenix.api.app:app --port 8000        # open http://localhost:8000/
```
Everything stays on your machine. With the image (see "What was verified" below):
```bash
docker build -t phoenix-cvml .
docker run --rm -p 8000:10000 -e PHOENIX_API_TOKEN=choose-something phoenix-cvml
```

## Configuration
All optional, via environment variables (full table in [API.md](API.md#configuration-environment-variables-all-optional)):
`PHOENIX_API_TOKEN`, `PHOENIX_MAX_SOURCE_KB`, `PHOENIX_MAX_CONCURRENT`, `PHOENIX_RATE_LIMIT_PER_MIN`, `PHOENIX_OPT_MAX_BUDGET`,
`PHOENIX_CORS_ORIGINS`. The container listens on `$PORT` (default 10000).

## Hosting on Render
The service is a single Docker web service: no database, disk, worker or cron job is needed.

### Steps
1. **Push the repository to GitHub** (the deploy branch is normally `main`).
2. In the Render dashboard choose **New → Blueprint**, pick the repository, and apply. Render reads `render.yaml` and creates
   the `phoenix-cvml` web service. *(Or: New → Web Service → connect the repo → Language "Docker", then add the environment
   variables below and set the health-check path to `/healthz`.)* Menu names can differ; follow Render's current docs.
3. Wait for the first build and deploy to finish (the image installs PyMuPDF and ReportLab, so the first build takes a few minutes).
4. **Get your token.** The Blueprint asks Render to generate `PHOENIX_API_TOKEN`; read it in the service's Environment settings.
5. Open the service URL. The page shows an **API token** field because auth is on; paste the token. It is kept in
   `sessionStorage` (cleared when the tab closes) and sent as the `X-API-Key` header over HTTPS.
6. Click **Load example** to confirm the whole path works: live diagnostics, preview, build and download.

### Recommended settings
| Variable | Suggested | Why |
|---|---|---|
| `PHOENIX_API_TOKEN` | keep the generated value | a public URL accepting CVs should not be open to everyone |
| `PHOENIX_ENABLE_IMPORT` | `1`, or `0` on a public instance that does not need it | import parses untrusted PDF/Word files, the riskiest surface; see [IMPORT.md](IMPORT.md#privacy-and-security) |
| `PHOENIX_MAX_CONCURRENT` | 1–2 on small plans | PDF rendering, scoring and optimise are CPU-heavy; extras get a polite 503 instead of exhausting memory |
| `PHOENIX_OPT_MAX_BUDGET` | 12–24 | bounds the work one optimise request can ask for |
| `PHOENIX_RATE_LIMIT_PER_MIN` | 60–120 | per client address; heavy calls cost 5 |
| `PHOENIX_CORS_ORIGINS` | leave unset | the UI is same-origin; set it only if another site must call the API |

### Things to know
- **Small or free instances** have limited CPU and memory and may spin down when idle, so the first request after a quiet
  period can be slow. Check Render's current plan limits. If builds time out or requests are killed, lower
  `PHOENIX_MAX_CONCURRENT`.
- **The rate limiter is in memory and per instance.** If you scale to several instances, limits are not shared.
- **Client addresses:** the container runs uvicorn with `--proxy-headers --forwarded-allow-ips='*'` so the limiter sees the
  real client behind Render's proxy. That trusts forwarding headers from any peer, which is right behind a trusted proxy and
  wrong if the container were exposed directly to the internet.
- **No LibreOffice in the image**, so the lab's `docx>pdf` representation is unavailable in the hosted app (`/api/config` lists
  what is). Building DOCX, PDF and the other formats is unaffected.
- **Fonts:** the image installs DejaVu Sans so names with characters outside Windows-1252 still render. Without it such a
  document is refused with a clear error rather than printed wrongly.
- **Updating:** pushing to the deploy branch redeploys if auto-deploy is enabled on the service; check that setting.
- **Other hosts:** the same image runs anywhere that runs containers; set the same environment variables.

## Privacy and data protection
- The application **stores nothing**: no database, no uploads directory, no user accounts. Per-request temporary files are
  deleted when the request ends (a test asserts this).
- The application **does not log document content**. Your host still keeps its own logs (typically request paths, status and
  client addresses). Review Render's logging and retention settings for your plan.
- Transport security comes from Render's HTTPS; do not serve it over plain HTTP.
- A hosted copy receives other people's CVs if you share the URL. Before inviting others, check the data-protection rules
  that apply to them (for example Sri Lanka's Personal Data Protection Act, or the GDPR for EU residents) and say plainly what
  you keep. This is a pointer, not legal advice.
- The lab's external-testing gate is not part of the hosted app: the server has no adapter for any real hiring system.

## What was verified, and what was not
Verified here:
- The API (including auth, size, rate and concurrency limits, headers, cleanup) by automated tests.
- The real UI in headless Chromium against a live server with the production CSP, including the token prompt, with zero
  console errors.
- The install path the Dockerfile uses: a clean virtualenv, non-editable `pip install` from only `pyproject.toml` and `src/`,
  then running the app from another directory.

**Not verified from this repository's environment:**
- **The Docker image build.** The sandbox has a Docker client but no daemon, so `docker build` was never run. Build it once
  locally before relying on it.
- **`render.yaml` and a real Render deployment.** I could not reach Render's documentation from here, so the Blueprint is written
  from its documented format and unvalidated; confirm field names (notably `generateValue` and `healthCheckPath`) on first use.
- Behaviour under real load or on Render's actual instance sizes.

## CI (suggested, not present)
`pip install -e ".[dev]"`, `python -m pytest -q`, regenerate `docs/RESULTS*.md` and fail on `git diff --exit-code docs/ datasets/`
(see [REPRODUCING.md](REPRODUCING.md)); optionally `docker build .` to catch image regressions. Encoding tests need DejaVu Sans
and the browser test needs Chromium, otherwise they skip.
