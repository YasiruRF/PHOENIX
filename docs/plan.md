# Plan

## Status

| # | Milestone | Status |
| --- | --- | --- |
| 1 | PDF laboratory | Done (inspector, 3 extractors, generator). PHX-0001 not yet recorded: needs the Milestone 3 runner. |
| 2 | Reference ATS | **Done.** `ReferenceATS` runs parse → classify → evaluate with a trace per stage; ground-truth scoring attributes errors to a stage. |
| 3 | Differential testing | Not started |
| 4 | Failure analysis | Not started |
| 5 | Authorised external testing | Blocked on per-target written permission |
| 6 | Research release | Not started |

### Milestone 2 notes
- Header aliases (e.g. "Professional Summary", "Technical Skills") and structured fields (contact, skills, date ranges).
- Word-boundary keyword matching; required keywords weigh 2, preferred 1.
- `evaluation/ground_truth.py`: parse recall vs classify recall on synthetic CVs.
- Known limits: the classifier is deliberately naive; experience entries are not parsed into title/company; date-range counts differ slightly between extractors (observed on real CVs).
- Fixed a Milestone 1 defect: the two-column generator omitted the summary, so it was not content-equivalent to the single-column one. Long lines are now wrapped.

| # | Milestone | Deliverables | Exit criteria |
| --- | --- | --- | --- |
| 1 | PDF laboratory | repo scaffold, PDF inspector, multi-extractor comparison, ReportLab synthetic CV generator | visible-vs-extracted diff report on generated PDFs; pytest green |
| 2 | Reference ATS | transparent, instrumented screening pipeline (parse → classify → score) | known ground truth; each stage independently observable |
| 3 | Differential testing | perturbation families, baseline/variant runner, SQLite store | automatic comparison of fields and scores, ≥3 runs each |
| 4 | Failure analysis | failure taxonomy, severity, report generator, regression suite | every confirmed failure has a repro case |
| 5 | Authorised external testing | per-target permission records, behaviour profiles | only permitted targets; findings not generalised |
| 6 | Research release | framework, synthetic datasets, repro cases, write-up | reproducible from clean checkout |

## Immediate next steps (Milestone 1)
1. Python project scaffold (`pyproject.toml`, `src/phoenix`, pytest, ruff).
2. Experiment/Document Pydantic models + SQLite store.
3. `pdfinspect`: PyMuPDF + pypdf extractors, normalised comparison.
4. `generator`: single-column baseline CV from a synthetic profile; two-column variant.
5. First experiment PHX-0001: baseline vs two-column across both extractors.

## Risks
- Non-determinism in real ATS → mitigate with repeat runs and recorded versions.
- Extraction vs evaluation conflation → enforced stage separation.
- Scope creep into live-system manipulation → authorisation gate.
