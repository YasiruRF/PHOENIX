"""Documentation examples must stay valid: every fenced ```cvml block in docs/ and README must load without errors."""
import re
from pathlib import Path

import pytest

from phoenix.cvml import load

ROOT = Path(__file__).resolve().parents[1]
FENCE = re.compile(r"```cvml\n(.*?)```", re.S)
SOURCES = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
EXAMPLES = [(p.name, i, m) for p in SOURCES for i, m in enumerate(FENCE.findall(p.read_text(encoding="utf-8")))]


def test_docs_contain_cvml_examples() -> None:
    assert len(EXAMPLES) >= 2


@pytest.mark.parametrize("name,index,source", EXAMPLES, ids=[f"{n}#{i}" for n, i, _ in EXAMPLES])
def test_cvml_example_is_valid(name: str, index: int, source: str) -> None:
    profile, diags = load(source)
    errors = [d.format(name) for d in diags if d.severity == "error"]
    assert profile is not None and not errors, errors


def test_documented_diagnostic_codes_exist_in_the_analyser() -> None:
    documented = set(re.findall(r"\b([ESW]\d{3})\b", (ROOT / "docs" / "cvml.md").read_text(encoding="utf-8")))
    implemented = set(re.findall(r"\b([ESW]\d{3})\b", (ROOT / "src/phoenix/cvml/semantic.py").read_text()
                                 + (ROOT / "src/phoenix/cvml/parser.py").read_text()))
    assert documented <= implemented | {"S001"}, documented - implemented
    assert implemented - {"S001"} <= documented, f"undocumented codes: {implemented - documented}"
