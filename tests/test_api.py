import re
import threading
import time
import zipfile
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phoenix.api import services
from phoenix.api.app import create_app
from phoenix.api.settings import Settings

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "examples" / "cvml" / "jordan_views.cvml").read_text(encoding="utf-8")
JOB = {"title": "j", "required": ["Kubernetes", "Terraform"], "preferred": ["AWS"]}


def client(**kw) -> TestClient:
    return TestClient(create_app(Settings(**kw)))


@pytest.fixture(scope="module")
def c() -> TestClient:
    return client(rate_limit_per_min=0)


# ---- meta
def test_health_config_and_example(c: TestClient) -> None:
    assert c.get("/healthz").json()["status"] == "ok"
    cfg = c.get("/api/config").json()
    assert {"pdf", "docx", "jsonresume"} <= {f["name"] for f in cfg["formats"]} and "build" in cfg["verbs"]
    assert cfg["auth_required"] is False and "pdf" in cfg["representations"]
    assert c.get("/api/example").text == SRC  # the bundled example must not drift from examples/


def test_docs_and_openapi_are_not_exposed(c: TestClient) -> None:
    assert [c.get(p).status_code for p in ("/docs", "/redoc", "/openapi.json")] == [404, 404, 404]


# ---- core endpoints
def test_check(c: TestClient) -> None:
    r = c.post("/api/check", json={"source": SRC}).json()
    assert r["ok"] and r["views"] == ["backend", "platform"] and r["summary"]["claims"] == 7 and r["errors"] == 0
    bad = c.post("/api/check", json={"source": "person {"}).json()
    assert not bad["ok"] and bad["diagnostics"][0]["code"] == "S001" and bad["diagnostics"][0]["line"] == 1


def test_check_reports_composed_claims(c: TestClient) -> None:
    src = 'cvml 0.3;\nperson { name: "A"; email: "a@b.c"; }\nexperience "Co" { role: "r"; start: 2020; end: 2021;\n  claim build(what: "a thing"); }'
    r = c.post("/api/check", json={"source": src}).json()
    assert r["composed"] == [{"item": "experience Co", "line": 4, "verb": "build", "text": "Built a thing."}]


def test_tailor_with_job_report_and_decisions(c: TestClient) -> None:
    r = c.post("/api/tailor", json={"source": SRC, "view": "backend", "job": JOB}).json()
    assert r["counts"]["claims"] == 5 and any(d["action"] == "omit" for d in r["decisions"])
    assert r["document"]["name"] == "Jordan Avery"
    assert "Terraform" in r["job"]["covered"] and any(a["item"].startswith("skills") for a in r["job"]["available"])


def test_user_errors_have_the_right_status(c: TestClient) -> None:
    r = c.post("/api/tailor", json={"source": SRC, "view": "nope"})
    assert r.status_code == 400 and "available" in r.json()["detail"]
    r = c.post("/api/tailor", json={"source": "person {", "view": "x"})
    assert r.status_code == 422 and r.json()["diagnostics"][0]["code"] == "S001"
    assert c.post("/api/check", json={}).status_code == 422                          # schema validation
    assert c.post("/api/build", json={"source": SRC, "view": "backend", "formats": ["rtf"]}).status_code == 400
    assert c.post("/api/build", json={"source": SRC, "view": "backend", "style": "neon"}).status_code == 400


def test_draft(c: TestClient) -> None:
    r = c.post("/api/draft", json={"verb": "reduce", "slots": {"what": "build times", "result": "a 40% saving"}}).json()
    assert r["past"] == "Reduced build times, resulting in a 40% saving." and r["line"].startswith("claim reduce(")
    assert c.post("/api/draft", json={"verb": "fly", "slots": {"what": "x"}}).status_code == 422
    assert c.post("/api/draft", json={"verb": "build", "slots": {}}).status_code == 422


def test_build_returns_a_zip_of_requested_formats(c: TestClient) -> None:
    r = c.post("/api/build", json={"source": SRC, "view": "backend", "formats": ["pdf", "docx", "html", "jsonresume"],
                                   "style": "harvard", "headings": "short"})
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    assert 'filename="cv-backend.zip"' in r.headers["content-disposition"]
    z = zipfile.ZipFile(BytesIO(r.content))
    assert sorted(z.namelist()) == ["cv-backend.docx", "cv-backend.html", "cv-backend.pdf", "cv-backend.resume.json"]
    assert z.read("cv-backend.pdf").startswith(b"%PDF-")


def test_preview_returns_png_pages_and_structural_check(c: TestClient) -> None:
    r = c.post("/api/preview", json={"source": SRC, "view": "backend"}).json()
    assert r["page_count"] == len(r["pages"]) == 1 and r["pages"][0].startswith("data:image/png;base64,")
    assert r["findings"] == [] and r["ok"]


def test_score_and_availability(c: TestClient) -> None:
    r = c.post("/api/score", json={"source": SRC, "view": "backend", "representations": ["pdf", "txt"], "job": JOB}).json()
    assert r["pdf"]["card"]["readability"] > 99 and "READABILITY" in r["txt"]["text"]
    assert r["pdf"]["card"]["match"] <= r["pdf"]["card"]["match_ideal"] <= r["pdf"]["card"]["ceiling"]
    assert c.post("/api/score", json={"source": SRC, "view": "backend", "representations": ["rtf"]}).status_code == 400


def test_optimise_is_budget_capped_and_suggestion_only(c: TestClient) -> None:
    capped = client(rate_limit_per_min=0, max_optimise_budget=3)
    r = capped.post("/api/optimise", json={"source": SRC, "view": "backend", "job": JOB, "budget": 400, "mode": "grid",
                                           "target": 100, "max_pages": 2}).json()
    assert len(r["trials"]) <= 3
    assert r["content"]["additions"] and all(a["keywords"] for a in r["content"]["additions"])
    assert r["best"]["readability"] > 99


# ---- security and limits
def test_security_headers(c: TestClient) -> None:
    for path in ("/", "/healthz", "/api/config"):
        h = c.get(path).headers
        assert "script-src 'self'" in h["content-security-policy"] and "frame-src 'none'" in h["content-security-policy"]
        assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"
        assert h["referrer-policy"] == "no-referrer"
    assert c.get("/api/config").headers["cache-control"] == "no-store"


def test_ui_has_no_inline_script_or_style_and_never_uses_innerhtml(c: TestClient) -> None:
    html = c.get("/").text
    assert not re.search(r"<script(?![^>]*\ssrc=)", html) and "style=" not in html and "onclick=" not in html
    js = c.get("/static/app.js").text
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(|new Function", js)
    assert c.get("/static/style.css").status_code == 200 and c.get("/favicon.ico").status_code == 204


def test_api_token(monkeypatch) -> None:
    c = client(api_token="s3cret", rate_limit_per_min=0)
    assert c.post("/api/check", json={"source": SRC}).status_code == 401
    assert c.post("/api/check", json={"source": SRC}, headers={"X-API-Key": "wrong"}).status_code == 401
    assert c.post("/api/check", json={"source": SRC}, headers={"X-API-Key": "s3cret"}).status_code == 200
    assert c.post("/api/check", json={"source": SRC}, headers={"Authorization": "Bearer s3cret"}).status_code == 200
    # these stay open so the UI can load and ask for the token
    assert c.get("/healthz").status_code == 200 and c.get("/").status_code == 200
    assert c.get("/api/config").json()["auth_required"] is True


def test_size_limits() -> None:
    c = client(max_source_kb=1, rate_limit_per_min=0)
    big = "// " + "x" * 2000 + "\n" + SRC
    assert c.post("/api/check", json={"source": big}).status_code == 413
    assert c.post("/api/check", content="x" * 20000, headers={"content-type": "application/json"}).status_code == 413
    assert c.post("/api/check", json={"source": SRC[:500]}).status_code == 200


def test_rate_limit_counts_heavy_calls_more() -> None:
    c = client(rate_limit_per_min=12)
    assert [c.post("/api/check", json={"source": SRC}).status_code for _ in range(12)] == [200] * 12
    r = c.post("/api/check", json={"source": SRC})
    assert r.status_code == 429 and r.headers["retry-after"] == "60"
    c = client(rate_limit_per_min=12)
    assert c.post("/api/preview", json={"source": SRC, "view": "backend"}).status_code == 200      # costs 5
    assert c.post("/api/preview", json={"source": SRC, "view": "backend"}).status_code == 200      # 10
    assert c.post("/api/preview", json={"source": SRC, "view": "backend"}).status_code == 429      # would be 15


def test_heavy_jobs_are_concurrency_capped(monkeypatch) -> None:
    release, started = threading.Event(), threading.Event()

    def slow(*a, **k):
        started.set()
        release.wait(5)
        return b"zip"

    monkeypatch.setattr(services, "build_zip", slow)
    c = client(max_concurrent=1, rate_limit_per_min=0)
    first = {}
    t = threading.Thread(target=lambda: first.setdefault("r", c.post("/api/build", json={"source": SRC, "view": "backend"})))
    t.start()
    assert started.wait(5)
    busy = c.post("/api/build", json={"source": SRC, "view": "backend"})
    assert busy.status_code == 503 and busy.headers["retry-after"] == "5"
    assert c.post("/api/check", json={"source": SRC}).status_code == 200      # light endpoints are not blocked
    release.set(); t.join(5)
    assert first["r"].status_code == 200
    assert c.post("/api/build", json={"source": SRC, "view": "backend"}).status_code == 200   # slot was released


def test_cors_is_off_unless_configured() -> None:
    off = client(rate_limit_per_min=0)
    assert "access-control-allow-origin" not in off.get("/api/config", headers={"Origin": "https://evil.example"}).headers
    on = client(rate_limit_per_min=0, cors_origins=("https://ok.example",))
    assert on.get("/api/config", headers={"Origin": "https://ok.example"}).headers["access-control-allow-origin"] == "https://ok.example"
    assert "access-control-allow-origin" not in on.get("/api/config", headers={"Origin": "https://evil.example"}).headers


def test_requests_leave_no_files_behind(c: TestClient, tmp_path: Path, monkeypatch) -> None:
    import tempfile
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    c.post("/api/build", json={"source": SRC, "view": "backend", "formats": ["pdf", "docx"]})
    c.post("/api/score", json={"source": SRC, "view": "backend", "representations": ["pdf"]})
    c.post("/api/preview", json={"source": SRC, "view": "backend"})
    assert list(tmp_path.iterdir()) == []


def test_settings_from_env() -> None:
    s = Settings.from_env({"PHOENIX_API_TOKEN": "t", "PHOENIX_MAX_SOURCE_KB": "50", "PHOENIX_MAX_CONCURRENT": "3",
                           "PHOENIX_RATE_LIMIT_PER_MIN": "0", "PHOENIX_CORS_ORIGINS": "https://a.io, https://b.io",
                           "PHOENIX_OPT_MAX_BUDGET": "9"})
    assert (s.api_token, s.max_source_kb, s.max_concurrent, s.rate_limit_per_min, s.max_optimise_budget) == ("t", 50, 3, 0, 9)
    assert s.cors_origins == ("https://a.io", "https://b.io")
    d = Settings.from_env({"PHOENIX_MAX_SOURCE_KB": "garbage"})
    assert d.max_source_kb == 200 and d.api_token is None and d.cors_origins == ()


# ---- import
def _b64(data: bytes) -> str:
    import base64
    return base64.b64encode(data).decode()


def _template_pdf() -> bytes:
    from tests.test_importer import template_cv
    return template_cv()


def test_import_a_pdf_returns_cvml_scan_and_rebuilt_score(c: TestClient) -> None:
    r = c.post("/api/import", json={"filename": "ada.pdf", "data_base64": _b64(_template_pdf())})
    j = r.json()
    assert r.status_code == 200 and j["ok"] and j["kind"] == "pdf"
    assert j["stats"]["claims"] == 4 and j["stats"]["experience"] == 1 and j["coverage"]["ratio"] >= 0.99
    assert 'name: "Ada Lovelace"' in j["cvml"]
    assert j["rebuilt"]["readability"] >= 99 and j["scan"]["readability"]["score"] > 0
    # the returned CVML is valid and can go straight into the other endpoints
    assert c.post("/api/check", json={"source": j["cvml"]}).json()["ok"]
    assert c.post("/api/build", json={"source": j["cvml"], "view": "main", "formats": ["pdf"]}).status_code == 200


def test_import_errors_are_clear(c: TestClient) -> None:
    assert c.post("/api/import", json={"filename": "x", "data_base64": "!!!not base64!!!"}).status_code == 422
    r = c.post("/api/import", json={"filename": "x.pdf", "data_base64": _b64(b"%PDF-1.7 garbage")})
    assert r.status_code == 422 and "damaged" in r.json()["detail"]
    r = c.post("/api/import", json={"filename": "x.txt", "data_base64": _b64(b"")})
    assert r.status_code == 422 and "empty" in r.json()["detail"]
    assert c.post("/api/import", json={"filename": "x"}).status_code == 422      # schema


def test_import_upload_size_limit() -> None:
    c = client(max_upload_mb=1, rate_limit_per_min=0)
    big = _b64(b"a" * (2 * 1024 * 1024))
    r = c.post("/api/import", json={"filename": "big.txt", "data_base64": big})
    assert r.status_code == 413 and "1 MB" in r.json()["detail"]
    ok = c.post("/api/import", json={"filename": "small.txt", "data_base64": _b64(b"Sam Lee\nsam@lee.io\n\nSUMMARY\nHi.\n")})
    assert ok.status_code == 200


def test_import_is_a_heavy_endpoint_and_respects_auth() -> None:
    c = client(rate_limit_per_min=12)
    body = {"filename": "a.txt", "data_base64": _b64(b"Sam Lee\nsam@lee.io\n\nSUMMARY\nHi.\n")}
    assert [c.post("/api/import", json=body).status_code for _ in range(2)] == [200, 200]    # cost 5 each
    assert c.post("/api/import", json=body).status_code == 429
    secured = client(api_token="tok", rate_limit_per_min=0)
    assert secured.post("/api/import", json=body).status_code == 401
    assert secured.post("/api/import", json=body, headers={"X-API-Key": "tok"}).status_code == 200


def test_import_leaves_nothing_on_disk(c: TestClient, tmp_path: Path, monkeypatch) -> None:
    import tempfile
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    c.post("/api/import", json={"filename": "ada.pdf", "data_base64": _b64(_template_pdf())})
    assert list(tmp_path.iterdir()) == []


def test_config_reports_the_upload_limit(c: TestClient) -> None:
    assert c.get("/api/config").json()["max_upload_mb"] == 5
    assert Settings.from_env({"PHOENIX_MAX_UPLOAD_MB": "9"}).max_upload_mb == 9


def test_import_can_be_switched_off() -> None:
    c = client(enable_import=False, rate_limit_per_min=0)
    r = c.post("/api/import", json={"filename": "a.txt", "data_base64": _b64(b"Sam Lee\nsam@lee.io\n")})
    assert r.status_code == 403 and "disabled" in r.json()["detail"]
    assert c.get("/api/config").json()["import_enabled"] is False
    assert c.post("/api/check", json={"source": SRC}).status_code == 200          # everything else still works
    assert Settings.from_env({"PHOENIX_ENABLE_IMPORT": "off"}).enable_import is False
    assert Settings.from_env({}).enable_import is True
