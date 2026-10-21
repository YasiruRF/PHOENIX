# Tech stack, frontend and hosting

## Is there a frontend?
**No.** Today PHOENIX is a Python library plus command-line tools (`cvml`, `python -m phoenix.check_cv`,
`python -m phoenix.run_ats`, `python -m phoenix.experiments.battery`). There is no web UI, no HTTP API and no account system.

A web UI is planned as the last phase (F) and only if the CLI proves useful. It would be an editor for CVML with live
diagnostics, a view switcher showing the tailored result and decision log, and the job-coverage report. Until it exists,
nothing in this document describes running software.

## Stack in use today
| Layer | Technology | Notes |
|---|---|---|
| Language | Python (tested on 3.13; declared ≥ 3.10) | Other versions are untested |
| Grammar / parser | ANTLR4 4.13.2 (`antlr4-python3-runtime` pinned) | Java is needed **only** to regenerate the parser; generated code is committed |
| Data models | Pydantic v2 | Profile, claims, experiment records |
| PDF reading | PyMuPDF, pypdf, pdfminer.six | Three independent extractors, compared |
| PDF writing | ReportLab | Deterministic, byte-identical output |
| DOCX writing | python-docx | Real heading/list styles |
| DOCX→PDF (optional) | LibreOffice (`soffice`) | Only for the `docx>pdf` representation in the lab; tests and experiments skip it if absent. Not a runtime dependency of `cvml build` |
| Storage | SQLite file (`experiments/results.sqlite`, gitignored) | Lab experiments only; synthetic data |
| Tests | pytest, jsonschema | 180+ tests incl. replay of frozen repro and Phase E cases; JSON Resume output is validated against the official schema |
| Packaging | `pyproject.toml`, setuptools; console script `cvml` | |

## Planned, not built
| Layer | Technology | Phase |
|---|---|---|
| HTTP API | FastAPI | F |
| Web UI | Next.js | F |
| Container image | Docker | with the API |

There is no Dockerfile, CI config or deployment manifest in the repository yet.

## How hosting would work
The right answer depends on one fact: **a CV is personal data**. That favours *local-first*.

### Option 1 — local only (what exists)
`pip install`, run the CLI on your machine. Nothing is uploaded, nothing is stored remotely. This is the default and
the recommended way to use real CV data.

### Option 2 — self-hosted API + UI (future)
```
 browser ──HTTPS──► Next.js UI ──► FastAPI (container) ──► parser / tailor / lab (in-process, stateless)
```
- The Python core stays one process; no microservices are needed for this workload.
- The API holds **no state about users**: parse → tailor → respond. No database is required for CVML itself.
- The UI can be served as static files or from a Node host; the API from any container host. Pick a provider on
  data-location and cost grounds; nothing in the design ties it to one.
- A hosted deployment should: keep uploads in memory only (or delete them immediately), never log document contents,
  rate-limit, serve only over HTTPS, and tell users what is retained (ideally nothing).
- Check the data-protection rules that apply to your users (for example Sri Lanka's Personal Data Protection Act, or
  the GDPR for EU residents) before accepting other people's CVs. This is a pointer, not legal advice.

### Option 3 — in the browser (idea, untested)
CVML parsing and tailoring are pure Python plus Pydantic, so a WebAssembly Python runtime might run them client-side,
keeping data on the user's device. The PDF libraries are the unknown and may not run there. Not attempted.

### The lab is not a hosted feature
The experiment runner writes to a local SQLite file and uses only synthetic documents. Do not expose it publicly, and do
not add adapters for real systems: `phoenix.external` refuses to contact any target without a written authorisation
record in `authorisations/` and refuses any PDF not marked as synthetic.

## CI (suggested, not present)
A minimal pipeline: install with `pip install -e ".[dev]"`, run `python -m pytest -q`, and run
`python -m phoenix.experiments.battery` then fail if `git diff --exit-code docs/RESULTS.md datasets/` is non-empty
(see [REPRODUCING.md](REPRODUCING.md)). Encoding tests need DejaVu Sans installed or they skip.
