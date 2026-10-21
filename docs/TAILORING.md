# Tailoring

Tailoring turns one CVML source into the version a particular audience should see. It is deliberately the *least*
clever part of the system: it **selects and orders** what you wrote, and it proves it did nothing else.

## Concepts
- **View** — a named audience with its own `tags`, and optionally its own `headline`, `summary`, `sections` and `order`.
- **Tag** — a label you attach to an experience, project, award, skills block or individual claim.
- **Rule** — untagged content is shown in every view; tagged content is shown only where a view shares at least one tag.

## What `tailor(profile, view)` does, in order
1. Keep each experience/project/award/skills block whose tags apply to the view.
2. Inside kept blocks, keep each claim whose tags apply. A block that **had** claims but has none left is dropped
   (logged as "every claim is tagged for other views").
3. Replace the person's `headline` and/or `summary` with the view's text, **verbatim**, if the view defines them.
4. Move items named in the view's `order` to the front; everything else keeps source order.
5. Run `verify_tailoring`, then return the result with a decision log.

## Guarantees
`verify_tailoring` runs on every call and raises if any of these fail:
1. Every claim in the output exists in the source with identical text, status and evidence.
2. Every experience, project and award in the output matches a source item in all fields except its (filtered) claims.
3. Skills groups appear whole and unmodified.
4. The only text that differs from the source is the headline/summary taken from the view.

Consequently tailoring cannot add a claim, reword one, strengthen one, or promote `claimed` to `verified`.
The test suite also tampers with outputs to confirm the verifier catches changes.

Not guaranteed: that the result is *good*. Choosing tags well is your job; the tool only makes the consequences visible.

## The decision log
`cvml tailor --explain` prints one line per decision:
```
omit     experience 'Riverline Data' claim 'Introduced Terraform-managed infra…' -- tagged ['platform'], view tags are ['backend']
include  skills 'Data' -- untagged: shown in every view
override person.summary -- verbatim from view 'backend'
reorder  awards -- view 'software' order puts ['Ocean Hackathon', 'SLIIT', 'APIIT'] first
```

## Job coverage report
`--job job.json` (`{"title": ..., "required": [...], "preferred": [...]}`) adds:

| Section | Meaning | What to do |
|---|---|---|
| covered | job keywords present in this view's content (claims, stacks, skills, summary) | nothing |
| available but omitted | keywords found in **your own** content that this view hides, with where it lives | decide whether to add a matching tag |
| not in your history | keywords found nowhere in your source | do **not** add unless true and evidenced |

Keyword matching is whole-word and case-insensitive (`Go` does not match `Google`). The report never edits anything.

## Designing tags: worked pattern
Real example from the author's two CVs (robotics and software), merged into one source:
- Most projects belong to one audience → tag the project.
- Same employer, different emphasis and tech stack → two `experience` blocks, each tagged for one audience.
- Same item, different wording per audience (an award) → **one** block, individual claims tagged.
- Content in both CVs, word for word (education, leadership roles, one award) → leave untagged.
- Each CV orders its awards differently → use the view's `order`.

Result: each view reproduced its original hand-written CV field for field (same items, claims, stacks, dates,
ordering). The merge also surfaced two analyser bugs, now fixed and covered by tests.

## Limits and future work
- Tailoring picks content; it does not lay it out. Rendering is phase D.
- No automatic tag suggestions. A model-assisted suggester is possible later, but would only *propose* tags that you
  accept, and `verify_tailoring` would still gate the output.
- Duplicate wording across audiences is allowed when the audiences can never overlap (E020 is scope-aware).
