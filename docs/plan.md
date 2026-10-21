# Plan

## Status

| # | Milestone | Status |
| --- | --- | --- |
| 1 | PDF laboratory | **Done.** Inspector, 3 extractors, deterministic generator, synthetic dataset with hashes. |
| 2 | Reference ATS | **Done.** Instrumented parse → classify → evaluate with ground-truth stage attribution. |
| 3 | Differential testing | **Done.** `VariantSpec` (one variable at a time), runner, SQLite store; 72 experiments (12 variants × 3 extractors × normalisation on/off), 3 runs each. |
| 4 | Failure analysis | **Done.** Rule-based failure taxonomy with severity; generated `docs/RESULTS.md`; 24 frozen repro cases replayed by the test suite. |
| 5 | Authorised external testing | **Framework done; no external testing performed.** Authorisation gate, synthetic-only guard and submission cap are implemented and tested. No permission has been granted for any real system, so `authorisations/` is empty and no real-ATS adapter exists. |
| 6 | Research release | **Release package prepared, not published.** Framework, dataset, repro cases, `docs/RESULTS.md`, `docs/REPRODUCING.md`. A licence has not been chosen. |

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

### Milestone 3-4 notes
- Findings so far concern the **reference ATS only**: ligature / decomposed-accent / non-breaking-hyphen text breaks exact
  matching (fixed by NFKC), unrecognised headings zero the classification, and layout/order/bullet/font changes had no effect.
- The battery exposed a reference-parser bug (one-skill-per-line lists were fused); it was fixed and the battery re-run.
- The reading-order detector counts only claims that occur once in the text, to avoid false positives from short skills.
- Not yet covered: multi-profile / multi-job statistics, OCR'd documents, more layouts (tables, sidebars, text boxes).
