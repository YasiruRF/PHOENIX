# Development guide

## Setup
```bash
pip install -e ".[dev]"
python -m pytest -q
```
Python 3.13 is what the suite has been run on. DejaVu Sans (`/usr/share/fonts/truetype/dejavu/`) is needed for the Unicode
encoding experiments; without it those tests skip.

## Repository layout
```
src/phoenix/
  cvml/            language: grammar, parser, semantic, ir, tailor, bridge, coverage, cli
  cvml/render/     Document model, format registry (engine.py), styles, and the PDF / DOCX / HTML / MD / TXT / JSON /
                   JSON Resume / embed back ends
  cvml/optimise.py iterative presentation search and content-selection suggestions
  cvml/compose.py  deterministic writer: verb lexicon, slot templates; cvml/lint.py writing lints
  importer/        existing CV -> CVML: extract (rows), parse (heuristics), emit (CVML), scan + before/after
  api/             FastAPI app, services (pure functions), settings, static UI (index.html, app.js, style.css)
  scoring/         representations (build + extract) and the score card
  generator/       synthetic profile, VariantSpec, deterministic PDF renderer
  pdfinspect/      extractors, structural inspection
  evaluation/      reference ATS, ground-truth scoring
  experiments/     runner and the standard battery
  analysis/        failure taxonomy, report generator
  external/        authorisation gate (no real-system adapters)
  intel/, store/   ATS behaviour profiles; Pydantic records + SQLite
examples/          synthetic CVML sources and job specs
datasets/          generated synthetic PDFs and frozen repro cases
docs/              documentation (docs/RESULTS.md is generated)
private/           YOUR data; gitignored
tests/
```

## Changing the grammar
1. Edit `src/phoenix/cvml/grammar/CVML.g4`.
2. Download `antlr4-4.13.2-complete.jar` (the version must match the `antlr4-python3-runtime` pin) from Maven Central.
3. `ANTLR_JAR=/path/to/antlr4-4.13.2-complete.jar scripts/gen_cvml_parser.sh`
4. Update `parser.py` (the visitor), then `ir.py`/`semantic.py`, then tests and `docs/cvml.md`.

Prefer a semantic change over a grammar change: new *fields* need only `SPEC` in `semantic.py` and the IR; new
*syntax* (like `view` or `tagged`) needs the grammar.

## Adding a diagnostic
1. Choose a code: `E…` blocks loading, `W…` does not. Codes are stable once released.
2. Implement it in `semantic.py` and document it in the module docstring **and** the table in `docs/cvml.md`.
3. Add a test in `tests/` that asserts the exact code.
4. If it can fire on valid-looking real data, say so in the docs. Real data has already corrected three rules here.

## Adding a lab experiment
Add a `(family, baseline, variant)` triple to `standard_battery()` in `generator/variants.py`. The variant must differ
from the baseline in exactly one `VariantSpec` field (enforced). Then:
```bash
python -m phoenix.experiments.battery
git diff docs/RESULTS.md datasets/
```
Review the generated report before committing the regenerated repro cases.

## Adding a format, style or representation
- **Format:** one function + `register_format(...)` in `render/engine.py` (example in [RENDERING.md](RENDERING.md#adding-a-format)).
- **Style or heading set:** add to `STYLES` / `HEADING_SETS` in `render/styles.py`. Tests automatically cover every entry, and any new
  heading must be added to the reference ATS vocabulary (`SECTION_ALIASES`) or the structure test will fail, which is the point.
- **Representation for the lab:** add it to `REPRESENTATIONS` and implement build + extract in `scoring/representations.py`, then
  re-run `python -m phoenix.experiments.representations` and review `docs/RESULTS_PHASE_E.md` before committing the regenerated cases.

## Working on the importer
Import quality is the part most likely to be wrong on someone else's CV, so changes are judged by evidence, not by eyeballing:
1. Reproduce the problem as a **synthetic** fixture (the `pdf([...])` helper in `tests/test_importer.py` draws text at coordinates; `template_cv()`
   mimics a designed CV). Never commit anyone's real CV.
2. If you have real CVs, compare the import against a hand transcription *field by field* and look at the **failures only** (a summary count once
   hid a regression here). Keep that data in `private/`.
3. Check the round-trip across `STYLES × HEADING_SETS × {pdf, docx, md}` still matches exactly, and the fuzz test still passes.
4. Heuristics interact. Every rule added so far had a counter-example from another layout (for example italic lines are group labels *between*
   entries but tech stacks *under* a title). Add the counter-example as a test when you add a rule.

## Working on the API and UI
```bash
pip install -e ".[dev]"            # includes fastapi, uvicorn, httpx and httpx2 for the tests
pip install -e ".[e2e]"            # optional: Playwright; point PHOENIX_CHROMIUM at a Chromium binary if it is not auto-detected
uvicorn phoenix.api.app:app --reload --port 8000
```
- Add an endpoint: a pure function in `api/services.py`, a request model and route in `api/app.py` (call `sized(body)` first; wrap CPU-heavy work in
  `run_heavy`; add it to the rate limiter's heavy list), a test in `tests/test_api.py`, and a row in `docs/API.md`.
- **The UI must keep the CSP intact:** no inline scripts or styles, no `innerHTML`, no frames. `test_api.py` enforces this and the browser test fails
  on any console error.
- `api/static/example.cvml` must equal `examples/cvml/jordan_views.cvml` (a test checks it): copy after editing the example.

## Conventions
- **Never promote a claim's status.** Any code path that changes `claimed` to `verified` is a bug.
- **No hidden content, ever.** The renderer must only draw text a human can see, and embedded data must mirror the page (enforced by `embed.py`). See `scope-and-ethics.md`.
- **Scores must be able to fail.** Any new scoring component needs a negative-control test that injects the failure it claims to measure.
- **The optimiser only suggests.** It must never edit the source or add content; keep the guardrail tests passing.
- **Doc examples are tested.** A fenced ```` ```cvml ```` block must be a complete valid document (`tests/test_docs.py` parses it); use
  ```` ```cvml-fragment ```` for partial snippets.
- **Real data stays out of the repo.** Use `private/`. Tests and examples use synthetic data.
- **Report limits where they bite.** If a bridge/renderer cannot carry something, say so at runtime, not just in docs.
- Findings about the reference ATS must say so; do not generalise to real products.

## Tests
| File | Covers |
|---|---|
| `tests/test_cvml.py` | parser, semantic rules, bridge, CLI |
| `tests/test_tailor.py` | selection, guarantees, tamper detection, job report, view rules |
| `tests/test_importer.py` | importer: a template-like PDF, round trips across styles/formats, hand-written layouts, dates, hostile files, fuzzing, CLI |
| `tests/test_api.py` | every endpoint, auth, limits, headers, cleanup, concurrency cap, CORS |
| `tests/test_ui_e2e.py` | the real UI in headless Chromium with the production CSP (skips without Playwright/Chromium) |
| `tests/test_deploy_files.py` | `render.yaml`, `Dockerfile`, `.dockerignore` and package data match the code |
| `tests/test_scoring.py` | score card incl. negative controls, aggregation rules, representation extractors |
| `tests/test_engine.py` | format registry, JSON Resume schema validation, styles, heading sets, text formats |
| `tests/test_optimise.py` | comparator, search stop rules, guardrails (source untouched, no invented keywords), CLI |
| `tests/test_phase_e.py` | representation experiment runner and replay of `datasets/phase_e/cases.json` |
| `tests/test_render.py` | document model, PDF/DOCX/JSON output, fit, embedding mirror rule, `cvml build` |
| `tests/test_writing.py` | composer (golden, determinism, no-invented-words property), structured-claim errors, lints, `draft`/`compose` |
| `tests/test_docs.py` | every complete ```cvml example in the docs parses |
| `tests/test_experiments.py` | variants, failure classifier, runner, frozen repro cases |
| `tests/test_reference_ats.py`, `test_generator_and_inspect.py` | the lab's components |
| `tests/test_external_gate.py` | authorisation gate and synthetic-only guard |
