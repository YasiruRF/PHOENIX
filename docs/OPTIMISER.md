# The optimiser: iterative testing against the lab

```bash
cvml optimise me.cvml --view backend --job job.json --max-pages 2 [--target 99] [--budget 60] [--mode climb|grid] [--out DIR]
```

It repeatedly builds your CV, reads it back with the lab's extractors, scores it ([SCORING.md](SCORING.md)), and tries
variants until it reaches a high score or can go no further. It does two separate jobs.

## 1. Presentation search (readability)
Searches only these dimensions: **style** (`classic`, `harvard`, `compact`, `modern`), **heading wording** (`standard`,
`short`, `alias`: only vocabularies the reference ATS recognises) and **font size** (never below 8.2 pt, never past your
page budget). The objective is *readability*, which ignores the job.

- `climb` (default): coordinate search from the defaults: try each alternative per dimension, keep what is clearly better,
  repeat until no change helps.
- `grid`: evaluate every combination (up to `--budget`) and show the whole spread.
- **Comparison rule:** a variant that fits the page budget beats one that doesn't; then clearly higher readability
  (> 0.05 points); when readability is effectively tied, the **larger font** wins, then **fewer departures from the defaults**.
- **Stops** when the target is met, when nothing improves ("converged"), or when the budget is spent, and says which.

Typical outcome: clean documents already score ~99.7 under every variant, so the honest report is *"the default was
already at the best this search can find; remaining headroom is not a presentation problem"*, or, if the default did not
fit your page budget, *"every feasible presentation reads equally well; the change from the defaults is only what the page
budget requires."* On the author's real (private) robotics CV the only change found was a 0.4 pt reduction needed to fit two pages.

## 2. Content selection (match): suggestions only
Given a job, it greedily simulates showing **one more of your existing, currently hidden items** (a claim or a skills block):
it picks the one with the largest job-coverage gain, re-renders, checks the page budget, and repeats until the content
target is met, nothing raises coverage, or the addition budget is spent. Output from the synthetic example
(`examples/cvml/jordan_views.cvml`, `backend` view, an infrastructure-flavoured job):

```
CONTENT SELECTION (suggestions only; your source is never edited)
  job coverage now 50%; ceiling from your whole history 100%
  1. show skills block 'Infrastructure'
       brings in ['Kubernetes', 'AWS']; coverage -> 100%; 1 page(s)
  stopped: target 95% reached
```
You decide whether each belongs, then add the view's tag to that item in your CVML file.

## Guardrails (enforced, and tested)
| Guarantee | How |
|---|---|
| Never edits your source file | works on in-memory copies; a test asserts the profile is byte-identical afterwards |
| Never adds, rewords or invents content | candidates are existing claims/skill blocks; `verify_tailoring` gates every simulated profile |
| Never adds a keyword you don't have | every suggested keyword is checked to occur in your own text; keywords absent from your history are reported as **absent** instead |
| Readability can't be gamed with keywords | readability ignores the job |
| Never shrinks text to unreadable | font floor 8.2 pt; page-budget overflow marks a variant infeasible |
| Doesn't loop forever | stops on target, convergence or budget |
| Search space excludes risky layouts | no multi-column styles, no hidden text, no invented heading vocabularies |

Why this is not "brute-forcing a score": the only thing it can raise is how faithfully machines read *your* document and how
much of your *true* history is shown. The ceiling is set by your history, and the tool tells you where that ceiling is.

## Limits
- Both scores come from the lab's reference ATS and stand-in extractors, not any real system.
- Content selection is greedy (largest gain first), not globally optimal, and counts only keyword coverage, not whether
  the added item is the best thing to show a human reader.
- It optimises one representation at a time (PDF).
