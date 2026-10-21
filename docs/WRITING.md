# The deterministic writer

You supply the **facts** in labelled slots; CVML assembles the **sentence**, the same way every time. Anything you would
rather word yourself stays plain text. There is no model, no randomness, and nothing is ever added that you did not give.

```cvml-fragment
experience "Riverline Data" {
  role: "Senior Backend Engineer";  start: 2022-03;  end: present;

  claim build(what: "an ingestion pipeline", using: ["Kafka", "Go"], scale: "40M events/day",
              result: "a 60% drop in p99 latency") evidence("https://example.com/postmortem") tagged("backend");
  claim "Wrote this one myself, exactly as I like it.";          // plain text is always allowed
}
```
The first claim becomes (ongoing role, so present tense):
> Build an ingestion pipeline using Kafka and Go, handling 40M events/day, resulting in a 60% drop in p99 latency.

In a finished role it becomes "Built an ingestion pipeline…". `status`, `evidence`, `uses` and `tagged` work exactly as on
plain claims, and the composed sentence is what every later stage (tailoring, rendering, scoring) sees.

## Slots
| Slot | Type | Adds | Example → text |
|---|---|---|---|
| `what` (required) | string | the object | `"an ingestion pipeline"` → `Built an ingestion pipeline` |
| `using` | list | tools | `["Kafka", "Go"]` → ` using Kafka and Go` |
| `for` | string | beneficiary | `"20 teams"` → ` for 20 teams` |
| `with` | string | collaborators | `"a team of 4"` → ` with a team of 4` |
| `scale` | string | size or volume | `"40M events/day"` → `, handling 40M events/day` |
| `result` | string | outcome, as a noun phrase | `"a 60% drop in latency"` → `, resulting in a 60% drop in latency` |
| `tail` | string | **your own words**, appended verbatim | `"built from generated nodes"` → ` built from generated nodes` |
| `tense` | string | `"past"` or `"present"` | overrides the role's tense |

Order is fixed: verb, `what`, `using`, `for`, `with`, `scale`, `result`, `tail`, then a full stop. A slot you leave out
simply drops its clause. A result must be a noun phrase ("a 60% drop…", "zero downtime"), because the writer does not
rephrase it.

## Verbs
Verbs come from a small curated lexicon (`cvml draft --list-verbs`), written as the base form or the past form
(`build` or `built`). Base and past forms are looked up, not guessed; tense follows the role: `end: present` → base form
("Build"), otherwise past ("Built").

- **Verbs are never upgraded.** `contribute` stays `contribute`. The writer will not turn "supported" into "led".
- **Kinds:** creation, improvement, analysis, ownership, contribution, teaching, delivery. The lints use them.
- A verb that is not in the lexicon is error E101 with a "did you mean". Write that claim as plain text.
- Verbs that clash with CVML keywords (`verify`, `present`, `award`) are not included; use plain text.

## Writing lints (warnings; they never change your text)
| Code | Flags |
|---|---|
| W201 | weak openings: "Responsible for", "Worked on", "Helped", "Participated in", "Involved in", "Tasked with"… |
| W202 | two claims in one item opening with the same word |
| W203 | tense that does not match the role: "Built" in an ongoing role, "Build" in a finished one |
| W204 | claims over 40 words |
| W205 | some claims ending with a full stop and others not |
| W210 | **ownership verbs** (led, managed, owned, directed, founded…) with no scope (`with`/`scale`, or a number in plain text) and no evidence |

W210 exists because the verb is the strength of the claim. "Led" with nothing behind it is the kind of claim an interviewer
tests first. Disable lints with `load(text, lint=False)`.

## Tools
```bash
cvml compose me.cvml                     # preview the sentence each structured claim produces, with lints
cvml draft --verb reduce --what "build times" --using "Bazel,CI" --result "a 40% saving"
cvml draft -i                            # prompts for each slot; Enter skips
```
`draft` prints both tenses and the exact CVML line to paste. The web UI has the same form.

## Why it is built this way
- **It cannot invent.** A property test feeds random slots and checks that every word of the output is a word you supplied,
  the verb, or a fixed connector (`using`, `for`, `with`, `handling`, `resulting in`, `and`).
- **Facts become fields.** Numbers sit in `scale`/`result` instead of being buried in prose, so the existing rule that
  numeric claims need evidence (W032) and the lints can reason about them.
- **You stay the author.** Plain text is always accepted, `tail` is verbatim, and every composed claim keeps its slots in the
  JSON export so the sentence can be traced back to what you wrote.

## Limits
- The sentences are plain. That is the price of determinism; use plain text where voice matters.
- English only. One sentence shape. About 80 verbs.
- The writer does not check that a `result` is true or that a verb fits the work; that is yours to judge, and
  `evidence(...)` is how you support it.
