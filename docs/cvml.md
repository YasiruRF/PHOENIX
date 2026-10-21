# CVML reference (v0.3)

CVML describes a candidate's history as **claims backed by evidence**, plus **views** that say which content each
audience sees. It is parsed with ANTLR4 ([grammar](../src/phoenix/cvml/grammar/CVML.g4)) and validated by a separate
semantic analyser, so syntax errors and meaning errors are reported separately, as `file:line:col: severity CODE message`.

Older files stay valid in newer versions (0.1 and 0.2 sources load unchanged). A file may start with `cvml 0.3;` (recommended) or omit the header.

## A complete example
```cvml
cvml 0.2;

person {
  name: "Jordan Avery";
  email: "jordan@example.com";
  summary: "Engineer with five years of experience.";
  links: ["github.com/example"];
}

view "backend" {
  tags: ["backend"];
  headline: "Backend Engineer";
  summary: "Backend engineer building distributed data pipelines in Python and Go.";
  sections: ["summary", "skills", "experience", "projects", "education"];
  order: ["Riverline"];
}

skills "Languages" { items: ["Go", "Python"]; tags: ["backend"]; }

experience "Riverline Data" {
  role: "Senior Backend Engineer";
  start: 2022-03;
  end: present;
  stack: ["Go", "Kafka"];
  claim "Cut p99 latency by 60%." verified evidence("https://example.com/postmortem") uses("Go") tagged("backend");
  claim "Designed an ingestion pipeline.";
}

education "Example University" { degree: "B.Sc. Computer Science"; start: 2015; end: 2019; }
```

## Syntax
- **Blocks:** `kind "Title" { field: value; ... claim "..." attrs; }`. The title is a string; `person` has none.
- **Values:** strings `"..."` (escape `\"` `\\` `\n`), dates `YYYY` or `YYYY-MM`, the word `present` (for `end`), and
  lists of strings `["a", "b"]`.
- **Claims:** `claim "text" [attributes];` or the structured form `claim verb(slot: value, ...) [attributes];`
  (see [WRITING.md](WRITING.md)). Attributes: `claimed`|`verified`, `evidence("url", ...)`, `uses("skill", ...)`, `tagged("tag", ...)`,
  in any order.
- **Comments:** `// line` and `/* block */`.

## Blocks and fields
| Block | Title | Required | Optional | Claims? |
|---|---|---|---|---|
| `person` | – | `name`, `email` | `phone`, `location`, `headline`, `summary`, `links` | no |
| `education` | institution | – | `degree`, `start`, `end`, `location`, `notes` | no |
| `experience` | organisation | `role` | `start`, `end`, `location`, `stack`, `kind`, `tags` | yes |
| `project` | name | – | `role`, `start`, `end`, `link`, `stack`, `team`, `group`, `tags` | yes |
| `skills` | category | `items` | `tags` | no |
| `award` | title | – | `issuer`, `date`, `end`, `detail`, `tags` | yes |
| `view` | audience name | `tags` | `headline`, `summary`, `sections`, `order` | no |

Field notes:
- `experience.kind` is `"work"` (default), `"volunteer"` or `"leadership"`. Only two `work` entries are checked for overlap.
- `end: present` is stored as an explicit flag, so "ongoing" and "no end date given" stay distinct in rendering.
- `project.group` is a free-text sub-heading (for example `"Robotics & Embedded"`) that a renderer can use.
- `view.sections` picks and orders CV sections from `summary, education, skills, experience, leadership, projects, awards`.
- `view.order` lists item-name **prefixes** to show first, in that order; everything else keeps source order.

## Claims, status and evidence
A claim is `claimed` unless you write `verified`. `verified` **requires** `evidence(...)`. Evidence on its own does
**not** make a claim verified — verification is a statement you make. No tool in this repository changes a claim's status.

## Audiences: tags and views
Untagged content is shown in every view. Tagged content is shown only in views that share at least one tag.
See [TAILORING.md](TAILORING.md).

## Diagnostics
| Code | Severity | Meaning |
|---|---|---|
| S001 | error | syntax error |
| E001 / E002 | error | no / more than one `person` block |
| E003 | error | unsupported CVML version |
| E010 | error | start after end |
| E011 | error | impossible month |
| E020 | error | duplicate claim text that could appear together in one view |
| E031 | error | `verified` claim without evidence |
| E040 | error | `uses` names a skill not declared in a `skills` block |
| E060 / E061 | error | missing required field / missing block title |
| E070 / E071 / E072 | error | unknown field (typo catcher) / wrong value type / duplicate field |
| E073 | error | value outside its allowed set (`kind`) |
| E080 | error | claims inside a block that cannot hold them |
| E101 | error | structured claim: verb not in the lexicon |
| E102 | error | structured claim: missing or empty `what` slot |
| E103 | error | structured claim: unknown slot name |
| E104 | error | structured claim: slot has the wrong type (string vs list) |
| E105 | error | structured claim: `tense` is not `past` or `present` |
| E106 | error | structured claim: duplicate slot |
| E090 | error | duplicate view name |
| E092 | error | unknown section name in a view |
| W012 | warning | two `work` experiences overlap and can appear together |
| W013 | warning | experience or education entry with no start date |
| W032 | warning | numeric claim without evidence |
| W093 | warning | a view tag matches no tagged content |
| W094 | warning | tagged content no view can show |
| W095 | warning | a view `order` entry matches nothing |
| W201 | warning | weak opening ("Responsible for", "Worked on"…) |
| W202 | warning | opens with the same word as an earlier claim in the same item |
| W203 | warning | verb tense does not match the role (ongoing vs finished) |
| W204 | warning | very long claim (over 40 words) |
| W205 | warning | inconsistent ending punctuation within one item |
| W210 | warning | ownership verb (led, managed, owned…) with no scope or evidence |

Errors prevent a profile from loading; warnings do not.

## Command line
```bash
cvml check    file.cvml                       # validate (exit 1 on errors)
cvml dump     file.cvml                       # validated profile as JSON
cvml views    file.cvml                       # list audiences
cvml tailor   file.cvml --view NAME [--job job.json] [--explain] [--json]
cvml compose  file.cvml                       # the sentence each structured claim produces, plus writing lints
cvml draft    --verb build --what "..." [...]  # build one claim line (add -i to be prompted)
cvml build    file.cvml --view NAME [--out DIR] [--formats pdf,docx,json] [--max-pages N] [--embed-json]
cvml coverage file.cvml cv.pdf                # words in the PDF vs the source, both directions
```
`coverage` is a transcription tripwire (word sets), not proof of equivalence.

## Python API
```python
from phoenix.cvml import load
from phoenix.cvml.tailor import tailor, job_report

profile, diagnostics = load(open("me.cvml", encoding="utf-8").read())   # profile is None if there are errors
result = tailor(profile, "backend")           # result.profile, result.decisions, result.sections
```

## Regenerating the parser
The generated parser is committed; Java is needed only when the grammar changes. See
[DEVELOPMENT.md](DEVELOPMENT.md#changing-the-grammar).

## Known limits
- Rendering ([RENDERING.md](RENDERING.md)) has one visual style and no templates yet. Claim status and evidence appear only in the JSON export, not on the page.
- One profile per file. Alternative wordings of one fact are separate, individually tagged claims; the tool does not
  link them as "the same fact".
- Tags are exact strings; there is no hierarchy or wildcard.
