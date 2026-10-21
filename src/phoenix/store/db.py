"""SQLite experiment store. Pydantic models are the source of truth; rows keep the full JSON."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .models import ExperimentResult

SCHEMA = """
CREATE TABLE IF NOT EXISTS experiments (
  experiment_id TEXT PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP,
  family TEXT, changed_field TEXT, changed_to TEXT, extractor TEXT, normalise INTEGER,
  baseline_id TEXT, variant_id TEXT, score_delta REAL, runs INTEGER, reproducible INTEGER, payload TEXT
);
CREATE TABLE IF NOT EXISTS failures (
  experiment_id TEXT, failure_class TEXT, stage TEXT, severity TEXT, explanation TEXT
);
"""


class ExperimentStore:
    def __init__(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path))
        self.db.executescript(SCHEMA)

    def reset(self) -> None:
        self.db.executescript("DELETE FROM experiments; DELETE FROM failures;")

    def save(self, r: ExperimentResult) -> None:
        rec = r.record
        self.db.execute(
            "INSERT OR REPLACE INTO experiments (experiment_id,family,changed_field,changed_to,extractor,normalise,"
            "baseline_id,variant_id,score_delta,runs,reproducible,payload) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (rec.experiment_id, r.family, r.changed_field, r.changed_to, r.extractor, int(r.normalise),
             rec.document.baseline_id, rec.document.variant_id, r.score_delta, rec.reproducibility.runs,
             int(rec.reproducibility.consistent_result), r.model_dump_json()),
        )
        self.db.execute("DELETE FROM failures WHERE experiment_id=?", (rec.experiment_id,))
        for f in r.failures:
            self.db.execute("INSERT INTO failures VALUES (?,?,?,?,?)",
                            (rec.experiment_id, f.failure_class, f.stage, f.severity, f.explanation))
        self.db.commit()

    def all(self) -> list[ExperimentResult]:
        rows = self.db.execute("SELECT payload FROM experiments ORDER BY experiment_id").fetchall()
        return [ExperimentResult.model_validate_json(p) for (p,) in rows]

    def failure_counts(self) -> dict[str, int]:
        return dict(self.db.execute("SELECT failure_class, COUNT(*) FROM failures GROUP BY 1").fetchall())
