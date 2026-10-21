# Architecture

```
                       PHOENIX CORE (research orchestrator)
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
 ATS Intelligence        PDF Structural          Evaluation Lab
 (profiles, workflow,    Analysis (objects,      (baselines, differential
  I/O mapping)            text, fonts, meta)      tests, failure analysis)
        └───────────────────────┼───────────────────────┘
                                ▼
                    Adversarial Testing Engine
          (formatting / semantic / order / encoding variants)
                                ▼
                    Results & Reproduction
          (failure classification, test cases, reports)
                                ▼
                         PDF Research Toolkit
          (generator, structural validator, parser compat, regression suite)
```

The architecture separates *understanding a recruitment system* from *testing
document-processing weaknesses* and *measuring their consequences*.

## Components

### A. ATS Intelligence Engine
Maintains a versioned behaviour profile per system: documented behaviour, supported
formats, observable inputs/outputs, workflow map. Documented behaviour is always
distinguished from experimentally verified behaviour. Sources: public documentation,
authorised test environments, systems with explicit testing permission.

### B. PDF Structural Analysis Engine
Inspects text objects and reading order, fonts/encodings/ToUnicode maps, metadata,
positioning and multi-column layout, embedded images (OCR need), forms, annotations,
attachments. Compares visible content (rendered) with text recovered by independent
extractors. Output: a structural report of human-visible vs. machine-extracted discrepancies;
flags malformed/ambiguous structures that parsers disagree on.

### C. Evaluation Research Engine
Keeps three stages strictly separate, because extraction errors can masquerade as
evaluation errors:

| Stage | Question | Example failure |
| --- | --- | --- |
| Parsing | What was extracted? | A project description is omitted |
| Classification | How was it interpreted? | A demonstrated skill is mis-classified |
| Evaluation | How is suitability assessed? | Equivalent evidence scored inconsistently |

Records outcomes where the ATS (or an authorised harness) exposes them. Never infers a
proprietary algorithm from a low score alone.

### D. Adversarial Testing Engine
Generates controlled variants of synthetic CVs, one variable at a time against a preserved
baseline: formatting, semantic (wording), information-order, encoding, and
content-preservation perturbations. Records whether results change, by how much, and
whether the change reproduces. The goal is finding evaluation failures, not maximising a score.

### E. Controlled PDF Generator
- **Mode 1 – parser compatibility:** valid PDFs with varied layouts/fonts/reading orders; compare extractions across parsers.
- **Mode 2 – adversarial evaluation:** synthetic applications varying in presentation, identical in content.

Output: documents + expected extraction results + experiment metadata.
It does **not** embed executable payloads. Active content, if studied, lives in an isolated
document-security lab and never in submitted CVs.

## Module layout (planned)

```
src/phoenix/
  core/          orchestrator, experiment runner
  intel/         ATS profiles
  pdfinspect/    structural analysis, extractor wrappers
  generator/     synthetic CV + PDF generation
  adversarial/   perturbation families
  evaluation/    stage-separated comparison, reference ATS
  store/         SQLite models, artifact hashing
  api/           FastAPI
web/             Next.js dashboard
tests/
datasets/        synthetic only
experiments/     configs and recorded results
```
