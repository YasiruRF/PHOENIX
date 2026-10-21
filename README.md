# PHOENIX — ATS Reverse Engineering & Document-Level Adversarial Research

PHOENIX is a research framework for studying how Applicant Tracking Systems (ATS)
parse, classify, and evaluate candidate documents, and for finding **reproducible**
failure modes in that pipeline using controlled, synthetic test documents.

> Status: milestones 1-4 complete; milestone 5 framework built but no external system tested; release package prepared. See [docs/plan.md](docs/plan.md) and [docs/RESULTS.md](docs/RESULTS.md).

## Goals

- Detect discrepancies between what a human sees in a PDF and what parsers extract.
- Measure evaluation sensitivity to meaning-preserving changes (formatting, order, wording, encoding).
- Separate **parsing** errors from **classification** errors from **evaluation** errors.
- Produce a repeatable test case for every confirmed failure.

## Non-goals

- Manipulating real employers' screening systems or real applications.
- Embedding executable/active content in CVs submitted to production systems.
- Claiming knowledge of a proprietary ranking algorithm from a single score.

See [docs/scope-and-ethics.md](docs/scope-and-ethics.md) — these boundaries are binding.

## Documentation

| Doc | Purpose |
| --- | --- |
| [docs/architecture.md](docs/architecture.md) | Components and data flow |
| [docs/methodology.md](docs/methodology.md) | Experimental pipeline and test families |
| [docs/data-model.md](docs/data-model.md) | Experiment record schema and storage |
| [docs/plan.md](docs/plan.md) | Milestones, status, exit criteria |
| [docs/RESULTS.md](docs/RESULTS.md) | Generated experiment results |
| [docs/REPRODUCING.md](docs/REPRODUCING.md) | How to reproduce everything |
| [docs/scope-and-ethics.md](docs/scope-and-ethics.md) | Scope, authorisation, data handling |
| [docs/adr/](docs/adr/) | Architecture decision records |

## Planned stack

Python · PyMuPDF / pypdf · ReportLab · Pydantic · SQLite · pandas / scikit-learn · FastAPI · Next.js · pytest.
A modular monolith with a local database; no microservices for the prototype.

## Quickstart

```bash
pip install -e ".[dev]"
pytest -q

python -m phoenix.check_cv path/to/your_cv.pdf --keywords "Python,Kubernetes,Terraform"
```

`check_cv` reports (a) whether the PDF's structure will parse reliably across independent
extractors, with specific blockers/warnings (image-only pages, symbol fonts, form fields,
reading-order disagreement), and (b) truthful keyword coverage against a job posting's terms,
checked only against text actually present in your CV. It never injects, hides, or fabricates
keywords — see [docs/scope-and-ethics.md](docs/scope-and-ethics.md).

`phoenix.generator` can render one candidate profile as a single-column (recommended) or
two-column (common failure mode) PDF from the same underlying claims, for differential testing.

## Reference ATS (Milestone 2)

```bash
python -m phoenix.run_ats cv.pdf --job examples/jobs/software_engineer.json --all-extractors
```

Prints each stage (parse, classify, evaluate) separately and compares scores across extractors.
Job spec: `{"title": "...", "required": [...], "preferred": [...]}`. Scores reflect keywords
actually present in the CV text; a result is a diagnostic, not a prediction for any real ATS.

## Experiments (Milestones 3-4)

```bash
python -m phoenix.experiments.battery    # runs the battery, rewrites docs/RESULTS.md, datasets/
python -m pytest -q                      # includes replay of frozen repro cases
```

External systems can only be contacted through `phoenix.external`, which requires a written-permission
record in `authorisations/` and refuses non-synthetic documents. See [authorisations/README.md](authorisations/README.md).
