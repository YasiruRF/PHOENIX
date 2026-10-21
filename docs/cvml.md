# CVML v0.1 reference

CVML describes a candidate's history as claims backed by evidence. It is parsed with ANTLR4
(`src/phoenix/cvml/grammar/CVML.g4`) and validated by a separate semantic analyser, so a syntax error and a
meaning error are reported differently and precisely (`file:line:col: severity CODE message`).

```
cvml 0.1;

person { name: "Jordan Avery"; email: "j@example.com"; summary: "..."; links: ["github.com/x"]; }

skills "Languages" { items: ["Go", "Python"]; }

experience "Riverline Data" {
  role: "Senior Backend Engineer";
  start: 2022-03;  end: present;
  stack: ["Kafka", "Go"];
  claim "Cut p99 latency by 60%." verified evidence("https://example.com/postmortem") uses("Go");
  claim "Designed an ingestion pipeline.";            // status defaults to claimed
}
```

## Blocks and fields
| Block | Title | Required | Optional | Claims |
|---|---|---|---|---|
| `person` | – | name, email | phone, location, headline, summary, links | no |
| `education` | institution | start | degree, end, location, notes | no |
| `experience` | organisation | role, start | end, location, stack | yes |
| `project` | name | – | role, start, end, link, stack, team | yes |
| `skills` | category | items | – | no |
| `award` | title | – | issuer, date, end, detail | yes |

Values: `"string"`, dates `YYYY` or `YYYY-MM`, `present` (for `end`), lists of strings. Comments: `//`, `/* */`.
Claim attributes: `claimed` \| `verified`, `evidence("...", ...)`, `uses("skill", ...)`.

## The one invariant
A claim's status comes only from the source. Nothing in the toolchain promotes `claimed` to `verified`, and
`verified` without evidence is an error. Evidence alone does not make a claim verified.

## Diagnostics
| Code | Severity | Meaning |
|---|---|---|
| S001 | error | syntax error |
| E001 / E002 | error | no / more than one `person` block |
| E003 | error | unsupported CVML version |
| E010 / E011 | error | start after end / impossible month |
| E020 | error | duplicate claim text |
| E031 | error | `verified` claim without evidence |
| E040 | error | `uses` names a skill not declared in a `skills` block |
| E060 / E061 | error | missing required field / missing block title |
| E070 / E071 / E072 | error | unknown field (typo catcher) / wrong value type / duplicate field |
| E080 | error | claims in a block that cannot hold them |
| W012 | warning | overlapping experience periods (concurrent roles are legitimate; treat as a prompt to check) |
| W032 | warning | numeric claim without evidence |

## Tools
```bash
cvml check file.cvml                 # validate
cvml dump file.cvml                  # validated IR as JSON
cvml coverage file.cvml cv.pdf       # words in the PDF missing from the CVML, and the reverse
```
`coverage` is a transcription tripwire (word sets), not proof of equivalence.

## Regenerating the parser
The generated parser is committed; Java is only needed when the grammar changes:
`ANTLR_JAR=/path/to/antlr4-4.13.2-complete.jar scripts/gen_cvml_parser.sh` (jar version must match the
`antlr4-python3-runtime` pin).

## Current limits
- Projects, awards, stacks and per-claim status are parsed and validated but not yet rendered; the
  lab bridge (`bridge.py`) reports what it leaves out. Rendering is Phase D.
- One profile per file. Tailored "views" (different headline, summary and selection per job) are Phase C and
  will be designed from the overlap between two real CVs transcribed in Phase A.
