# Data Model

Experiments are reproducible and auditable. Storage: SQLite; documents stored by content hash.

```json
{
  "experiment_id": "PHX-0001",
  "target": { "system": "reference_parser", "version": "recorded-at-test-time" },
  "document": { "baseline_id": "CV-001", "variant_id": "CV-001-A", "content_equivalent": true },
  "observations": {
    "text_extraction_consistent": true,
    "fields_extracted": ["education", "experience", "skills", "projects"],
    "evaluation_changed": false
  },
  "reproducibility": { "runs": 3, "consistent_result": true }
}
```

Values are illustrative; real values must come from executed experiments.

## Tables (planned)

`targets`, `documents` (sha256, path, baseline_id, variable_changed), `runs` (experiment, run_no,
tool versions, timestamp), `extractions` (per parser, raw text, fields), `evaluations`,
`failures` (class, severity, repro_count), `reports`.

Pydantic models are the source of truth; SQL schema is derived from them.
