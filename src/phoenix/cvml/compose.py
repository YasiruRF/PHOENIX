"""Deterministic claim composer.

    build(what: "an ingestion pipeline", using: ["Kafka", "Go"], scale: "40M events/day",
          result: "a 60% drop in p99 latency")
    -> "Built an ingestion pipeline using Kafka and Go, handling 40M events/day, resulting in a 60% drop in p99 latency."

Rules this module keeps:
  * Same input, same output. No randomness, no model, no hidden state.
  * It arranges what the author supplied and nothing else: a missing slot drops its clause, it never invents one.
  * Verbs come from a small curated lexicon (base and past forms are looked up, never guessed), and a verb is never
    "upgraded": `contribute` stays `contribute`. Verbs carry a kind so lints can flag claims whose strength is
    unsupported (e.g. an ownership verb with no scope).
  * Tense follows the role: present roles use the base form ("Build"), finished ones the past form ("Built").
"""
from __future__ import annotations

import difflib
from dataclasses import dataclass
from typing import Literal

Tense = Literal["past", "present"]


@dataclass(frozen=True)
class Verb:
    lemma: str
    past: str
    kind: str  # creation | improvement | analysis | ownership | contribution | teaching | delivery


# (lemma, past, kind). Both forms are accepted in source; the lemma is canonical.
_ROWS = [
    # creation
    ("build", "built", "creation"), ("design", "designed", "creation"), ("develop", "developed", "creation"),
    ("implement", "implemented", "creation"), ("create", "created", "creation"), ("write", "wrote", "creation"),
    ("engineer", "engineered", "creation"), ("architect", "architected", "creation"),
    ("prototype", "prototyped", "creation"), ("program", "programmed", "creation"),
    ("automate", "automated", "creation"), ("integrate", "integrated", "creation"), ("deploy", "deployed", "creation"),
    ("release", "released", "creation"), ("launch", "launched", "creation"), ("migrate", "migrated", "creation"),
    ("refactor", "refactored", "creation"), ("configure", "configured", "creation"),
    ("assemble", "assembled", "creation"), ("fabricate", "fabricated", "creation"), ("model", "modelled", "creation"),
    # improvement
    ("improve", "improved", "improvement"), ("optimize", "optimized", "improvement"),
    ("optimise", "optimised", "improvement"), ("reduce", "reduced", "improvement"),
    ("increase", "increased", "improvement"), ("accelerate", "accelerated", "improvement"),
    ("streamline", "streamlined", "improvement"), ("simplify", "simplified", "improvement"),
    ("scale", "scaled", "improvement"), ("replace", "replaced", "improvement"), ("fix", "fixed", "improvement"),
    ("resolve", "resolved", "improvement"), ("debug", "debugged", "improvement"),
    ("upgrade", "upgraded", "improvement"), ("standardize", "standardized", "improvement"),
    ("standardise", "standardised", "improvement"),
    # analysis
    ("analyze", "analyzed", "analysis"), ("analyse", "analysed", "analysis"),
    ("investigate", "investigated", "analysis"), ("evaluate", "evaluated", "analysis"), ("test", "tested", "analysis"),
    ("validate", "validated", "analysis"), ("measure", "measured", "analysis"), ("simulate", "simulated", "analysis"),
    ("research", "researched", "analysis"), ("benchmark", "benchmarked", "analysis"),
    ("profile", "profiled", "analysis"), ("audit", "audited", "analysis"), ("diagnose", "diagnosed", "analysis"),
    # ownership (strong claims: lints expect scope or evidence)
    ("lead", "led", "ownership"), ("manage", "managed", "ownership"), ("own", "owned", "ownership"),
    ("direct", "directed", "ownership"), ("coordinate", "coordinated", "ownership"),
    ("supervise", "supervised", "ownership"), ("organize", "organized", "ownership"),
    ("organise", "organised", "ownership"), ("found", "founded", "ownership"), ("chair", "chaired", "ownership"),
    ("spearhead", "spearheaded", "ownership"),
    # contribution
    ("contribute", "contributed", "contribution"), ("support", "supported", "contribution"),
    ("assist", "assisted", "contribution"), ("collaborate", "collaborated", "contribution"),
    ("maintain", "maintained", "contribution"), ("review", "reviewed", "contribution"),
    ("document", "documented", "contribution"),
    # teaching
    ("teach", "taught", "teaching"), ("mentor", "mentored", "teaching"), ("train", "trained", "teaching"),
    ("coach", "coached", "teaching"), ("tutor", "tutored", "teaching"),
    # delivery
    ("deliver", "delivered", "delivery"), ("ship", "shipped", "delivery"), ("publish", "published", "delivery"),
    ("win", "won", "delivery"), ("achieve", "achieved", "delivery"), ("compete", "competed", "delivery"),
    ("represent", "represented", "delivery"),
]

LEXICON: dict[str, Verb] = {}
for _lemma, _past, _kind in _ROWS:
    _v = Verb(_lemma, _past, _kind)
    LEXICON[_lemma] = _v
    LEXICON.setdefault(_past, _v)

# CVML keywords cannot be used as verbs in source (the lexer reads them as keywords), so such verbs are simply absent
# ("verify", "present", "award"); write those claims as plain text. A verb is never silently swapped for another.
_KEYWORDS = {"cvml", "person", "education", "experience", "project", "skills", "award", "view", "claim", "claimed",
             "verified", "evidence", "uses", "tagged", "present"}
assert not (set(LEXICON) & _KEYWORDS), set(LEXICON) & _KEYWORDS

# slot -> (type, required)
SLOTS: dict[str, tuple[str, bool]] = {
    "what": ("string", True),      # the object: "an ingestion pipeline"
    "using": ("list", False),      # tools: ["Kafka", "Go"]            -> "using Kafka and Go"
    "for": ("string", False),      # beneficiary                         -> "for 20 teams"
    "with": ("string", False),     # collaborators / team                -> "with a team of 4"
    "scale": ("string", False),    # size or volume                      -> ", handling 40M events/day"
    "result": ("string", False),   # outcome as a noun phrase            -> ", resulting in a 60% drop in latency"
    "tail": ("string", False),     # your own words, appended verbatim
    "tense": ("string", False),    # "past" | "present": overrides the role's tense
}
TENSES = ("past", "present")


class ComposeError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def lookup_verb(name: str) -> Verb:
    v = LEXICON.get(name.lower())
    if v is None:
        close = difflib.get_close_matches(name.lower(), LEXICON, n=3)
        hint = f" Did you mean {', '.join(close)}?" if close else ""
        raise ComposeError("E101", f"verb {name!r} is not in the lexicon.{hint} (Write the claim as plain text to use any wording.)")
    return v


def join_list(items: list[str]) -> str:
    items = [i for i in (x.strip() for x in items) if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _s(slots: dict, key: str) -> str:
    v = slots.get(key)
    return v.strip() if isinstance(v, str) else ""


def compose(verb: str, slots: dict, default_tense: Tense = "past") -> str:
    """Assemble one sentence. `slots` is already validated (see semantic analysis); raises ComposeError otherwise."""
    v = lookup_verb(verb)
    what = _s(slots, "what")
    if not what:
        raise ComposeError("E102", "a structured claim needs a non-empty `what` slot")
    tense = _s(slots, "tense") or default_tense
    if tense not in TENSES:
        raise ComposeError("E105", f"`tense` must be one of {list(TENSES)}, got {tense!r}")
    word = v.past if tense == "past" else v.lemma
    text = f"{word[0].upper()}{word[1:]} {what}"
    using = join_list(slots.get("using") or [])
    if using:
        text += f" using {using}"
    if _s(slots, "for"):
        text += f" for {_s(slots, 'for')}"
    if _s(slots, "with"):
        text += f" with {_s(slots, 'with')}"
    if _s(slots, "scale"):
        text += f", handling {_s(slots, 'scale')}"
    if _s(slots, "result"):
        text += f", resulting in {_s(slots, 'result')}"
    text = text.rstrip(" .,;")
    tail = _s(slots, "tail")
    if tail:
        text += tail if tail[0] in ",;:." else f" {tail}"
    return text if text.endswith((".", "!", "?")) else text + "."


def to_cvml(verb: str, slots: dict) -> str:
    """The CVML source line for a structured claim (strings are JSON-escaped, which CVML string syntax accepts)."""
    import json
    parts = []
    for name in SLOTS:
        if name in slots and slots[name] not in ("", [], None):
            val = slots[name]
            parts.append(f"{name}: " + (json.dumps(val, ensure_ascii=False)))
    return f"claim {lookup_verb(verb).lemma}({', '.join(parts)});"
