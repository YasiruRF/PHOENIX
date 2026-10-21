# The PHOENIX score

Two numbers, kept apart on purpose.

| | Answers | Depends on | Can be raised by |
|---|---|---|---|
| **Readability** (0–100) | How faithfully do machines recover this document? | the document only | fixing the document (layout, characters, structure) |
| **Match** (0–100 %) | How well does your *true* content cover a particular job? | the job and your history | showing more of your own true content |

They are never combined into one number, because mixing them would let a high match hide an unreadable file, or a clean
file imply a good fit. **Readability never looks at a job**, so it cannot be raised by adding keywords.

```bash
cvml score me.cvml --view backend --job job.json --representations pdf,docx
```

## Readability
Computed from what several extractors return when they read the built file, checked against what the document visibly says.

| Component | Question | Weight |
|---|---|---|
| fidelity | Is every visible line (heading, role, date, bullet, skills line…) recovered intact? | 0.35 |
| structure | Is each section found, and is each line filed under the right one? | 0.25 |
| fields | Are name, email, phone and each listed skill extracted? | 0.15 |
| agreement | Do the independent extractors return near-identical text? (only if more than one) | 0.15 |
| cleanliness | Does structural inspection find nothing (no image-only pages, symbol fonts, form fields…)? PDFs only | 0.10 |

- **Worst extractor decides.** Fidelity, structure and fields take the minimum across extractors: a document is only as
  readable as the least capable parser it must survive. Agreement is the *lowest* pairwise similarity.
- **Components that do not apply are dropped and the weights re-normalised** (for example agreement for a one-extractor
  format, cleanliness for non-PDF). The score card lists the weights actually used.
- **Cleanliness:** 1.0 with no findings, minus 0.25 per warning, 0.0 if any blocker.
- **Units.** Fidelity compares *lines*, whitespace-collapsed and case-folded, not just words: a line broken mid-word or
  with a swapped character counts as not recovered, which is how an exact-match parser would see it.
- **Normalisation.** `--normalise` models an ATS that applies Unicode normalisation (NFKC plus dash folding). The
  document's own lines go through the same transformation before comparison, so an en dash folded to a hyphen is *not*
  penalised. (An early version got this wrong and showed normalisation "lowering" scores; the sanity check caught it and
  a regression test pins it.)

Bands are only a reading aid: ≥ 95 excellent, ≥ 85 good, ≥ 70 fair, otherwise poor.

## Match
Weighted keyword coverage against a job spec (`{"title", "required": [...], "preferred": [...]}`): required keywords weigh 2,
preferred 1, whole-word and case-insensitive. Three figures are reported so you can see *why* it is what it is:

| Figure | Meaning |
|---|---|
| **match** | coverage of what the extractors recovered (worst extractor) |
| **match_ideal** | coverage of the document's own words, i.e. with a perfect parser |
| **ceiling** | coverage of your entire history, whatever this view shows |

Always `match ≤ match_ideal ≤ ceiling`. A gap between **match** and **match_ideal** is a parsing problem; between
**match_ideal** and **ceiling** it is a content-selection choice (the optimiser can suggest what to show); and the distance
from the ceiling to 100 % is a fact about your history. **absent** lists job keywords found nowhere in your history: do not
add them unless they are true and you can evidence them.

## Negative controls
Scores that never move would look the same as a broken scorer, so the tests inject each failure and require the score to see it:
lost lines, ligature characters (and the recovery with normalisation), a bullet filed under the wrong section, unrecognised
headings, missing contact details, a parse loss that separates match from match_ideal, and warnings/blockers in inspection.

## Limits
- The extractors are simple stand-ins (three PDF libraries, python-docx, tag-stripping, plain read) and the classifier and
  scorer are the project's own reference ATS. **No score predicts what any real ATS will do.**
- The weights are judgement calls, written down so you can disagree with them. Changing them changes the numbers, not the truth.
- Clean documents saturate near 100. That is the point: a high readability score certifies a lack of *known* parsing
  problems, not that a hiring system will like the CV.
- Plain-text formats (html, md, txt) score high because they are trivial to extract, not because ATS products prefer them.
