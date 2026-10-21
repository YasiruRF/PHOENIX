# Scope & Ethics

## In scope
- Reverse engineering from public documentation, authorised test environments, and systems with explicit permission.
- Controlled adversarial experiments on synthetic CVs.
- Parser, extraction, and evaluation-consistency research; publishing reproducible findings.

## Out of scope (hard lines)
- Submitting experimental or manipulated documents to real employers' live systems.
- Executable/active payloads in CVs aimed at production recruitment systems.
- Extrapolating one ATS's behaviour to others without evidence.
- Processing real candidate data (minimise; synthetic by default).

## Authorisation gate
Milestone 5 (external testing) requires written permission per target, recorded in the ATS profile
before any request is made. Coordinated disclosure to vendors for confirmed defects.

## Success is measured by
Reproduced failures and evidence quality — not by whether a document "beats" a system.

## CVML integrity rules
- A claim is `claimed` unless the author marks it `verified` with evidence. No tool upgrades status.
- Tailoring selects and orders; it never adds, rewords or strengthens a claim, and verifies this on every call.
- Job reports separate content you already have from keywords you do not. Keywords absent from your history are reported,
  never inserted.
- Output must contain only text a human reader can see. No hidden or machine-only content. Embedded JSON is allowed only if
  every word in it is also extractable from the page (`MirrorError` otherwise), and carries no status or evidence fields.
- Real CVs are never marked as synthetic, so the external-testing gate can never send one anywhere.

## Optimiser and scoring rules
- The optimiser may vary presentation (style, recognised heading wording, font size above a readable floor) and may *suggest*
  showing existing, true content. It never edits the source, adds content, or rewords claims.
- Suggested keywords must already occur in the author's own text; keywords absent from the history are reported, never inserted.
- Readability is independent of any job, so it cannot be raised with keywords. Match is bounded by a ceiling computed from the
  author's whole history.
- Scores describe the project's reference ATS and stand-in extractors, never a real system.

## Writer and hosting rules
- The writer arranges only what the author supplies. It never invents a fact, number or result, never upgrades a verb, and flags ownership
  verbs that have no scope or evidence.
- A hosted deployment must not store CVs, must not log their content, and should be protected by a token if the URL is public. The hosted app
  contains no adapter for any real hiring system and no path to external testing.

## Import rules
- Imported content is always `claimed`; import never marks anything verified and never invents text. Ambiguous guesses are flagged for the author.
- Uploaded files are processed in memory (and a deleted-immediately temporary file for the PDF scan), never stored or logged, and are parsed only
  within size, page and decompression limits. A public instance can disable import entirely.
- The "before" score of an uploaded file is scored against what the importer understood; it is a comparison aid, not a grade, and says so.
