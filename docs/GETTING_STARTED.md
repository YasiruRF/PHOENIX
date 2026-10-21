# Getting started

This walks you from nothing to a validated, tailored profile in about ten minutes. Everything runs locally.

## 1. Install
```bash
git clone <your repo URL> && cd <repo>
pip install -e ".[dev]"
python -m pytest -q        # optional sanity check
cvml --help
```
Requires Python 3.10+ (developed and tested on 3.13). Java is **not** needed unless you change the grammar.

## 1b. Or start from the CV you already have
```bash
cvml import my_cv.pdf --out private/me.cvml
```
(PDF, Word, text or Markdown.) It writes editable CVML, then reports how much text it placed, what to double-check, what machines make of
your original file, and a **before/after readability score**. Everything imported is marked `claimed`; nothing is verified. Open the file,
fix anything marked `REVIEW`, then continue with step 3 below. In the web UI this is the **Import** step. Details and honest limits:
[IMPORT.md](IMPORT.md).

## 2. Write a CVML file
Create `private/me.cvml` (`private/` is gitignored, so personal data stays out of the repo):

```cvml
cvml 0.2;

person {
  name: "Sam Rivera";
  email: "sam@example.com";
  summary: "Engineer with five years of experience.";
}

view "backend"  { tags: ["backend"];  headline: "Backend Engineer";  summary: "Backend engineer building data pipelines in Go."; }
view "platform" { tags: ["platform"]; headline: "Platform Engineer"; summary: "Platform engineer focused on Kubernetes and Terraform."; }

skills "Languages"      { items: ["Go", "Python"]; tags: ["backend"]; }
skills "Infrastructure" { items: ["Kubernetes", "Terraform"]; tags: ["platform"]; }

experience "Acme Corp" {
  role: "Software Engineer";
  start: 2021-03;
  end: present;
  claim "Built an ingestion service in Go handling 10M events a day." claimed evidence("https://example.com/design-doc") tagged("backend");
  claim "Moved infrastructure to Terraform." tagged("platform");
}
```

Rules of thumb:
- **Untagged content appears in every view.** Tagged content appears only in views that share a tag.
- Every claim is `claimed` unless you mark it `verified` *and* give `evidence(...)`.
- A different wording of the same fact for another audience is a separate claim with its own `tagged(...)`.

### Let the writer assemble a line
Instead of typing a whole bullet, give it the facts ([WRITING.md](WRITING.md)):
```cvml-fragment
claim build(what: "an ingestion pipeline", using: ["Kafka", "Go"], result: "a 60% drop in p99 latency");
```
```bash
cvml draft --verb build --what "an ingestion pipeline" --using "Kafka,Go" --result "a 60% drop in p99 latency"
```
It prints the sentence in both tenses and the line to paste. Plain-text claims remain fine.

## 3. Validate
```bash
cvml check private/me.cvml
```
Output looks like `file:line:col: severity CODE message`. Errors stop you; warnings are prompts to look
(for example, a numeric claim with no evidence). Codes are listed in [cvml.md](cvml.md#diagnostics).

## 4. Tailor
```bash
cvml views  private/me.cvml
cvml tailor private/me.cvml --view platform --explain
```
`--explain` prints every include/omit/override/reorder decision with its reason.

Add a job spec to see how well the view covers a role (`job.json`):
```json
{"title": "Platform Engineer", "required": ["Kubernetes", "Terraform"], "preferred": ["Go"]}
```
```bash
cvml tailor private/me.cvml --view platform --job job.json
```
The report has three parts: keywords **covered** by this view; **available but omitted** (true content in your source
that this view hides — you decide whether to tag it for this view); and **not in your history at all** (do not add these
unless they are true and you can evidence them).

## 5. Build your documents
```bash
cvml build private/me.cvml --view platform --out build --max-pages 2
```
This writes `build/me-platform.pdf`, `.docx` and `.json`, and prints a structural check of the PDF. `--max-pages` shrinks
the font a little (never below 8.2pt) to fit; if it still doesn't fit, it says so and you decide what to cut. Details:
[RENDERING.md](RENDERING.md). The `build/` folder is gitignored.

### More formats and styles
```bash
cvml formats                                         # list formats, styles, heading sets
cvml build private/me.cvml --view platform --formats pdf,docx,html,md,txt,jsonresume --style harvard --headings short
```

## 6. Score and optimise
```bash
cvml score    private/me.cvml --view platform --job job.json --representations pdf,docx
cvml optimise private/me.cvml --view platform --job job.json --max-pages 2
```
`score` prints a **readability** score (how faithfully parsers recover your document) and a **match** figure with its
ceilings ([SCORING.md](SCORING.md)). `optimise` searches presentation variants and suggests which of your own hidden, true
content would raise job coverage; it never edits your file ([OPTIMISER.md](OPTIMISER.md)).

## 7. Check a PDF you already have
```bash
python -m phoenix.check_cv my_cv.pdf --keywords "Kubernetes,Terraform"
python -m phoenix.run_ats  my_cv.pdf --job job.json --all-extractors
```
These show how three independent parsers read your PDF, and what the reference ATS makes of it. Treat the result as a
diagnostic about *your file's parseability*, not a prediction of any real system's decision.

## 8. Prefer a browser?
```bash
pip install ".[api]"
uvicorn phoenix.api.app:app --port 8000
```
Open http://localhost:8000/. A **guide screen** explains the flow and lets you start by uploading your CV, trying the example, or writing CVML (tick "Don't show this again" to skip it; the **Guide** button in the header reopens it). The page is a five-step flow: **1 Import** (upload your CV), **2 Fix** (diagnostics and the sentence builder),
**3 Tailor** (decisions, preview, job coverage), **4 Test** (score, optimise), **5 Build** (download). No file yet? Click **Load example**. The tabs are: Diagnostics (live as you type), Preview, Decisions, Job, Score,
Optimise, Build (downloads a ZIP) and Write (the sentence builder; its **Insert** button works when your cursor is inside a block).
It runs entirely on your machine. To host it for others, see [DEPLOYMENT.md](DEPLOYMENT.md).

## 9. Transcribing an existing CV
```bash
cvml coverage private/me.cvml my_cv.pdf
```
Lists words in the PDF that are missing from your CVML and vice versa. Differences should be only headings, month names
and line-break artifacts.

## What you can't do yet
Design free-form templates (there are four single-column presets), or learn how a real ATS will treat your CV: scores describe the
project's own reference ATS only. See [plan.md](plan.md).
