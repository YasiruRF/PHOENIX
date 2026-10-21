# Plan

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
