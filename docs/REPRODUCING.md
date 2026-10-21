# Reproducing the results

```bash
pip install -e ".[dev]"
python -m pytest -q                         # unit tests + frozen repro cases
python -m phoenix.experiments.battery       # re-runs all experiments
git diff docs/RESULTS.md datasets/          # should be empty on the same environment
```

## Requirements
- Python ≥ 3.10; packages as pinned in `pyproject.toml` (exact versions used are recorded in `docs/RESULTS.md`).
- **DejaVu Sans** (`/usr/share/fonts/truetype/dejavu/`) for the encoding experiments. Without it those experiments
  and their repro cases are skipped, not failed.

## What is deterministic
Generated PDFs are byte-identical across runs (`datasets/synthetic/manifest.json` holds SHA-256 hashes).
Extraction output depends on the extractor versions; a repro-case failure on a different environment most
likely means an extractor changed behaviour, which is itself a finding worth recording.

## Layout
| Path | Contents |
|---|---|
| `src/phoenix/generator/` | profile, variant spec, PDF renderer |
| `src/phoenix/pdfinspect/` | extractors and structural inspection |
| `src/phoenix/evaluation/` | reference ATS, ground-truth scoring |
| `src/phoenix/experiments/` | runner and the standard battery |
| `src/phoenix/analysis/` | failure classification, report generator |
| `src/phoenix/external/` | authorisation gate (no real-system adapters) |
| `datasets/synthetic/` | generated test documents + manifest |
| `datasets/repro/` | one frozen case per confirmed failure / verified fix |
| `profiles/` | ATS behaviour profiles (documented vs verified claims) |
| `authorisations/` | permission records; empty by default |

## Adding an experiment
Add a `(family, baseline, variant)` triple to `standard_battery()` in `generator/variants.py`. The variant must
differ from its baseline in exactly one `VariantSpec` field (enforced). Re-run the battery, review
`docs/RESULTS.md`, and commit the regenerated repro cases.
