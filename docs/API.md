# HTTP API

The web UI is a thin client of this API; anything the UI does you can script. The server is **stateless**: it stores nothing,
every request is independent, and temporary files exist only for the duration of one call.

```bash
pip install ".[api]"
uvicorn phoenix.api.app:app --port 8000          # UI at http://localhost:8000/
```
There is no interactive `/docs` page (it would load third-party assets, which the content-security policy forbids); this
document is the reference.

## Conventions
- JSON in, JSON out, except `/api/build` (a ZIP) and `/api/example` (text).
- `source` is CVML text. All `view`-based endpoints take `view` (an audience name defined in the source) and optionally a
  `job`: `{"title": "...", "required": ["..."], "preferred": ["..."]}` (max 50 keywords each).
- Errors are `{"detail": "...", "diagnostics": [...]}` with these statuses:

| Status | Meaning |
|---|---|
| 400 | a well-formed request that cannot be satisfied (unknown view, style, format; representation unavailable) |
| 401 | `PHOENIX_API_TOKEN` is set and the token is missing or wrong |
| 413 | CVML source (or request body) over the size limit |
| 422 | the CVML has errors (the response lists diagnostics), a schema problem, or an invalid draft |
| 429 | rate limit exceeded (`Retry-After: 60`) |
| 503 | all heavy-job slots are busy (`Retry-After: 5`) |

## Endpoints
### Open (no token needed)
| | |
|---|---|
| `GET /healthz` | `{"status": "ok", "version": ...}`; used by the host's health check |
| `GET /api/config` | version, `auth_required`, limits, available formats/styles/headings/representations, verb lexicon, slot table |
| `GET /` and `/static/*` | the web UI |

### Light (cheap; rate-limit cost 1)
| Endpoint | Body | Returns |
|---|---|---|
| `GET /api/example` | – | the bundled example CVML (text) |
| `POST /api/check` | `{source}` | `{ok, errors, warnings, diagnostics[{severity, code, message, line, col}], views[], summary{claims, verified, …}, composed[{item, line, verb, text}]}` |
| `POST /api/tailor` | `{source, view, job?}` | `{view, sections, counts, decisions[{action, item, reason}], document, job?}`; `job` = `{covered, available[], absent}` |
| `POST /api/draft` | `{verb, slots}` | `{past, present, line}` for one structured claim ([WRITING.md](WRITING.md)) |

### Heavy (CPU; rate-limit cost 5; at most `PHOENIX_MAX_CONCURRENT` at once)
| Endpoint | Body (besides `source`, `view`, `job?`) | Returns |
|---|---|---|
| `POST /api/import` | `{filename, data_base64}` (no `source`/`view`) | `{ok, cvml, kind, pages, diagnostics[], notes[], review[], stats, coverage{ratio, words_not_placed}, scan{issues[], findings[], agreement, readability}, rebuilt{readability, band, pages, findings}}` ([IMPORT.md](IMPORT.md)); 403 if disabled, 413 over the upload limit, 422 for an unreadable file |
| `POST /api/preview` | `style`, `headings`, `max_pages` | `{pages: [data-URI PNG], page_count, notes, ok, findings[]}` |
| `POST /api/build` | `formats[]`, `style`, `headings`, `max_pages`, `embed_json` | a ZIP (`cv-<view>.zip`) of the requested files, plus `NOTES.txt` if any step had notes |
| `POST /api/score` | `representations[]`, `style`, `headings`, `normalise`, `max_pages`; `job` optional | `{<representation>: {card, text}}` ([SCORING.md](SCORING.md)) |
| `POST /api/optimise` | `job` (required), `target`, `budget`, `max_pages`, `mode`, `content`, `content_target`, `max_additions` | `{stop_reason, baseline_readability, best, trials[], ceiling, absent, content{before, after, additions[]}}` ([OPTIMISER.md](OPTIMISER.md)) |

`budget` is capped server-side at `PHOENIX_OPT_MAX_BUDGET`. Optimise only ever *suggests*; no endpoint modifies or stores your source.

## Example
```bash
curl -s localhost:8000/api/check -H 'Content-Type: application/json' \
  -d "$(jq -n --rawfile s examples/cvml/jordan_views.cvml '{source: $s}')" | jq '.summary'

curl -s localhost:8000/api/build -H 'Content-Type: application/json' -o cv.zip \
  -d "$(jq -n --rawfile s examples/cvml/jordan_views.cvml '{source: $s, view: "backend", formats: ["pdf","docx"]}')"
```
With a token: add `-H 'X-API-Key: <token>'` (or `Authorization: Bearer <token>`).

## Configuration (environment variables, all optional)
| Variable | Default | Effect |
|---|---|---|
| `PHOENIX_API_TOKEN` | unset | if set, every `/api/*` call except `/api/config` needs it |
| `PHOENIX_MAX_SOURCE_KB` | 200 | largest CVML source accepted |
| `PHOENIX_MAX_UPLOAD_MB` | 5 | largest CV file accepted by `/api/import` (travels as base64, about 4/3 larger on the wire) |
| `PHOENIX_ENABLE_IMPORT` | 1 | `0`/`false`/`off` disables `/api/import` (it parses untrusted files); the UI hides the Import step |
| `PHOENIX_MAX_CONCURRENT` | 2 | simultaneous heavy jobs; extra requests get 503 |
| `PHOENIX_RATE_LIMIT_PER_MIN` | 120 | per client address, POSTs only (heavy calls cost 5); 0 disables. In-memory and per instance |
| `PHOENIX_OPT_MAX_BUDGET` | 24 | cap on presentation trials per optimise request |
| `PHOENIX_CORS_ORIGINS` | unset | comma-separated origins allowed cross-origin; unset = same-origin only |

## Security properties (tested in `tests/test_api.py`)
- Strict CSP: scripts and styles only from the server itself, no frames or plugins, no inline script/style; plus
  `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`; API responses are `no-store`.
- The UI inserts user content with `textContent` only (a test forbids `innerHTML` and friends).
- Token comparison is constant-time. Request size, rate and concurrency are bounded.
- Temporary files are removed after every request (a test asserts none remain).
- No document content is logged by the application. Whatever your host logs (for example request paths and addresses) is
  outside its control; see [DEPLOYMENT.md](DEPLOYMENT.md).
