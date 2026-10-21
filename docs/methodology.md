# Methodology

## Pipeline (every investigation)

1. Select an ATS or reference parser (authorised only).
2. Establish baseline behaviour.
3. Create a controlled test document.
4. Process it through the authorised system.
5. Capture extracted fields and evaluation results.
6. Compare with baseline.
7. Repeat (minimum 3 runs; more where results are non-deterministic).
8. Classify the failure and measure impact.
9. Produce a reproducible report.

## Rules

- **One variable at a time** against a preserved baseline.
- **Synthetic data only** by default; no real candidate information.
- **Stage separation:** a claim about evaluation requires first showing parsing and classification were correct (or equal) across variants.
- **No overclaiming:** a result applies to the tested system and version only.
- **Store everything:** originals, hashes, extraction outputs, software versions, system responses.

## Test families

| Family | Variables | Objective |
| --- | --- | --- |
| Formatting | columns, headings, placement | extraction reliability |
| Semantic | equivalent wordings of same experience | wording sensitivity |
| Information order | section order/placement | loss or misclassification |
| Encoding | Unicode, font representation | extraction inconsistencies |
| Content-preservation | structure changes, same meaning | does format alter results |

## Worked decision example

Two synthetic CVs, same experience, different project-heading format, different scores. Determine:
1. Were both parsed correctly?
2. Does extracted information differ?
3. Does evaluation differ despite equivalent information?
4. Does it reproduce?
5. Defect or expected limitation?

Only then is a reliability claim supported.

## Failure classification

`PARSE_OMISSION`, `PARSE_REORDER`, `PARSE_CORRUPTION`, `CLASSIFY_MISLABEL`, `EVAL_INCONSISTENT`, `NONDETERMINISTIC`, `EXPECTED_LIMITATION`.
Severity is rated by impact on a candidate's outcome, with confidence by number of reproductions.
