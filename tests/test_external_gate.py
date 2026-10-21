import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from phoenix.external.authorisation import NotAuthorised, load_authorisations, require_authorisation
from phoenix.external.runner import ExternalAdapter, NotSynthetic, run_external
from phoenix.generator.profile import SAMPLE_PROFILE
from phoenix.generator.render import render
from phoenix.intel.profile import load_profile


class Fake(ExternalAdapter):
    name = "vendor-sandbox"

    def __init__(self) -> None:
        self.sent: list[str] = []

    def submit(self, pdf_path: str) -> dict:
        self.sent.append(pdf_path)
        return {"ok": True}


def write_auth(d: Path, **over) -> None:
    rec = {"target": "vendor-sandbox", "granted_by": "Test Owner", "evidence": "ticket-1", "scope": "sandbox",
           "granted_on": str(date.today() - timedelta(days=1)), "expires_on": str(date.today() + timedelta(days=30)),
           "max_submissions": 2}
    rec.update(over)
    (d / "vendor-sandbox.json").write_text(json.dumps(rec))


def test_shipped_authorisations_are_empty() -> None:
    """No permission has been granted for any real system."""
    assert load_authorisations() == []


def test_no_record_means_no_contact(tmp_path: Path) -> None:
    adapter = Fake()
    with pytest.raises(NotAuthorised):
        run_external(adapter, [render(SAMPLE_PROFILE, str(tmp_path / "a.pdf"))], tmp_path)
    assert adapter.sent == []


def test_expired_record_rejected(tmp_path: Path) -> None:
    write_auth(tmp_path, expires_on=str(date.today() - timedelta(days=1)))
    with pytest.raises(NotAuthorised):
        require_authorisation("vendor-sandbox", tmp_path)


def test_authorised_synthetic_submission_allowed(tmp_path: Path) -> None:
    write_auth(tmp_path)
    adapter = Fake()
    out = run_external(adapter, [render(SAMPLE_PROFILE, str(tmp_path / "a.pdf"))], tmp_path)
    assert out[0]["response"] == {"ok": True}


def test_non_synthetic_pdf_refused_before_anything_is_sent(tmp_path: Path) -> None:
    from reportlab.pdfgen import canvas
    write_auth(tmp_path)
    real = tmp_path / "real_cv.pdf"
    c = canvas.Canvas(str(real)); c.drawString(72, 700, "A real person's CV"); c.save()
    good = render(SAMPLE_PROFILE, str(tmp_path / "good.pdf"))
    adapter = Fake()
    with pytest.raises(NotSynthetic):
        run_external(adapter, [good, str(real)], tmp_path)
    assert adapter.sent == []


def test_submission_cap_enforced(tmp_path: Path) -> None:
    write_auth(tmp_path, max_submissions=1)
    docs = [render(SAMPLE_PROFILE, str(tmp_path / f"{i}.pdf")) for i in range(2)]
    with pytest.raises(ValueError):
        run_external(Fake(), docs, tmp_path)


def test_reference_profile_does_not_overclaim() -> None:
    p = load_profile("reference_ats")
    real = [c for c in p.claims if "Real ATS" in c.statement]
    assert real and real[0].status == "unknown"
