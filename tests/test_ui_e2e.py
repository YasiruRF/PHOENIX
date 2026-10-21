"""Drives the real UI in headless Chromium against a live server, with the production CSP active.
Skipped automatically when Playwright or a Chromium binary is not available."""
import glob
import os
import socket
import threading
import time
from pathlib import Path

import pytest

pytest.importorskip("playwright")
from playwright.sync_api import expect, sync_playwright  # noqa: E402

import uvicorn  # noqa: E402

from phoenix.api.app import create_app  # noqa: E402
from phoenix.api.settings import Settings  # noqa: E402


def _chromium() -> str | None:
    env = os.environ.get("PHOENIX_CHROMIUM")
    if env and Path(env).exists():
        return env
    roots = [os.environ.get("PLAYWRIGHT_BROWSERS_PATH", ""), "/opt/pw-browsers", str(Path.home() / ".cache/ms-playwright")]
    for root in filter(None, roots):
        hits = sorted(glob.glob(f"{root}/chromium-*/chrome-linux*/chrome"))
        if hits:
            return hits[-1]
    return None


CHROMIUM = _chromium()
pytestmark = pytest.mark.skipif(CHROMIUM is None, reason="no Chromium available")


@pytest.fixture(scope="module")
def server():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = uvicorn.Server(uvicorn.Config(create_app(Settings(rate_limit_per_min=0)), port=port, log_level="warning"))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True
    t.join(5)


SEEN = "localStorage.setItem('phoenix-guide-seen', '1')"


def visitor(browser, returning: bool = True, **kw):
    """A fresh browser context. Returning visitors have already dismissed the guide."""
    ctx = browser.new_context(**kw)
    if returning:
        ctx.add_init_script(SEEN)
    return ctx.new_page()


STEP_OF = {"import": "import", "diagnostics": "fix", "write": "fix", "decisions": "tailor", "preview": "tailor", "job": "tailor",
           "score": "test", "optimise": "test", "build": "build"}


def go(pg, tab: str) -> None:
    """Move to a tab the way a user does: pick its step, then the tab."""
    pg.click(f"#step-{STEP_OF[tab]}")
    if tab not in ("import", "build"):               # those steps have a single tab and no tab strip
        pg.click(f"#tab-{tab}")


def test_full_user_journey(server: str) -> None:
    problems: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROMIUM, args=["--no-sandbox"])
        pg = visitor(browser, viewport={"width": 1300, "height": 900})
        pg.on("console", lambda m: problems.append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: problems.append(f"pageerror: {e}"))
        pg.goto(server)
        expect(pg.locator("#status")).to_contain_text("ready")
        expect(pg.locator("#auth")).to_be_hidden()                       # no token field when auth is off

        pg.click("#btn-example")
        expect(pg.locator("#status")).to_have_text("valid")
        expect(pg.locator("#diag-summary")).to_contain_text("7 claims")
        assert pg.eval_on_selector_all("#view option", "els => els.map(e => e.value)") == ["backend", "platform"]

        go(pg, "decisions")
        expect(pg.locator("#decision-list li").first).to_be_visible()

        go(pg, "preview")
        pg.click("#btn-pdf")
        expect(pg.locator("#pdf-note")).to_contain_text("structural check clean")
        assert pg.locator("#pdf-pages img").count() == 1
        expect(pg.locator("#doc-preview")).to_contain_text("Jordan Avery")

        go(pg, "job")
        pg.fill("#job-required", "Kubernetes, Terraform")
        pg.click("#btn-job")
        expect(pg.locator("#job-out")).to_contain_text("Available but hidden")

        go(pg, "score")
        pg.click("#btn-score")
        expect(pg.locator("#score-out")).to_contain_text("READABILITY")

        go(pg, "optimise")
        pg.click("#btn-optimise")
        expect(pg.locator("#opt-out table")).to_be_visible()

        go(pg, "write")
        pg.select_option("#w-verb", "build")
        pg.fill("#w-what", "a service")
        pg.fill("#w-using", "Go")
        pg.click("#btn-draft")
        expect(pg.locator("#draft-out")).to_contain_text("Built a service using Go.")
        pg.eval_on_selector("#source", "ta => { ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length) }")
        pg.click("#draft-out button >> text=Insert")
        expect(pg.locator("#draft-note")).to_contain_text("Click inside an experience")        # outside a block: refused
        pg.eval_on_selector("#source", "ta => { const i = ta.value.indexOf('claim \"Built REST'); ta.focus(); ta.setSelectionRange(i, i) }")
        pg.click("#draft-out button >> text=Insert")
        expect(pg.locator("#draft-note")).to_contain_text("Inserted")
        go(pg, "diagnostics")
        expect(pg.locator("#diag-list")).to_contain_text("structured claim")
        expect(pg.locator("#status")).to_have_text("valid")

        go(pg, "build")
        with pg.expect_download() as dl:
            pg.click("#btn-build")
        assert dl.value.suggested_filename == "cv-backend.zip"

        pg.fill("#source", "person {")
        expect(pg.locator("#status")).to_have_text("has errors")
        expect(pg.locator("#diag-list")).to_contain_text("S001")
        browser.close()
    assert problems == [], problems          # no CSP violations, failed requests or script errors


def test_token_prompt_when_auth_is_required() -> None:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = uvicorn.Server(uvicorn.Config(create_app(Settings(api_token="tok", rate_limit_per_min=0)), port=port,
                                        log_level="warning"))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    while not srv.started:
        time.sleep(0.05)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=CHROMIUM, args=["--no-sandbox"])
            pg = visitor(browser)
            pg.goto(f"http://127.0.0.1:{port}")
            expect(pg.locator("#auth")).to_be_visible()
            pg.click("#btn-example")                                    # example is an API call: needs the token
            expect(pg.locator("#status")).to_contain_text("missing or invalid API token")
            pg.fill("#token", "tok")
            pg.press("#token", "Tab")
            pg.click("#btn-example")
            expect(pg.locator("#status")).to_have_text("valid")
            browser.close()
    finally:
        srv.should_exit = True
        t.join(5)


def test_upload_an_existing_cv_fix_it_and_test_it(server: str) -> None:
    """The whole product flow from a file: import -> review -> tailor -> test -> build."""
    from tests.test_importer import template_cv
    problems: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROMIUM, args=["--no-sandbox"])
        pg = visitor(browser, viewport={"width": 1300, "height": 900})
        pg.on("console", lambda m: problems.append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: problems.append(f"pageerror: {e}"))
        pg.goto(server)
        expect(pg.locator("#status")).to_contain_text("ready")
        expect(pg.locator("#panel-import")).to_be_visible()                       # the flow starts at Import
        expect(pg.locator("#step-import")).to_have_attribute("aria-current", "step")

        pg.set_input_files("#cv-file", {"name": "ada.pdf", "mimeType": "application/pdf", "buffer": template_cv()})
        pg.click("#btn-import")
        expect(pg.locator("#import-out")).to_be_visible()
        expect(pg.locator("#import-compare")).to_contain_text("Your file")
        expect(pg.locator("#import-compare")).to_contain_text("Rebuilt from CVML")
        expect(pg.locator("#import-found")).to_contain_text("4 claims")
        expect(pg.locator("#import-found")).to_contain_text("of the text was placed")

        pg.click("#btn-use-import")
        expect(pg.locator("#status")).to_have_text("valid")
        body = pg.input_value("#source").split("cvml 0.3;", 1)[1]                  # after the explanatory header comment
        assert "Ada Lovelace" in body and "verified" not in body and "evidence(" not in body
        expect(pg.locator("#panel-diagnostics")).to_be_visible()                  # moved on to Fix automatically

        go(pg, "decisions")
        expect(pg.locator("#decision-list li").first).to_be_visible()
        go(pg, "preview")
        pg.click("#btn-pdf")
        expect(pg.locator("#pdf-note")).to_contain_text("Up to date")
        go(pg, "score")
        pg.click("#btn-score")
        expect(pg.locator("#score-out")).to_contain_text("READABILITY")
        go(pg, "build")
        with pg.expect_download() as dl:
            pg.click("#btn-build")
        assert dl.value.suggested_filename == "cv-main.zip"

        # a file the importer must refuse shows a clear message instead of failing silently
        pg.click("#step-import")
        pg.set_input_files("#cv-file", {"name": "bad.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.7 garbage"})
        pg.click("#btn-import")
        expect(pg.locator("#import-status")).to_contain_text("damaged")
        browser.close()
    assert [x for x in problems if "422" not in x] == [], problems       # the refused upload logs one expected 422


# ---- the guide screen
def _open(server: str, returning: bool, **kw):
    p = sync_playwright().start()
    browser = p.chromium.launch(executable_path=CHROMIUM, args=["--no-sandbox"])
    pg = visitor(browser, returning, **kw)
    pg.goto(server)
    expect(pg.locator("#status")).to_contain_text("ready")
    return p, browser, pg


def test_first_visit_shows_the_guide_and_upload_leads_to_import(server: str) -> None:
    p, browser, pg = _open(server, returning=False)
    try:
        expect(pg.locator("#guide")).to_be_visible()
        expect(pg.locator("#guide h2")).to_have_text("Fix your CV, step by step")
        steps = pg.locator("#guide .guide-steps li")
        assert steps.count() == 5
        for word in ("Import", "Fix", "Tailor", "Test", "Build"):
            expect(pg.locator("#guide .guide-steps")).to_contain_text(word)
        expect(pg.locator("#guide")).to_contain_text("not how any real hiring system will rank you")
        pg.click("#guide-upload")
        expect(pg.locator("#guide")).to_be_hidden()
        expect(pg.locator("#step-import")).to_have_attribute("aria-current", "step")
        expect(pg.locator("#step-hint")).to_contain_text("Step 1 of 5")
        expect(pg.locator("#cv-file")).to_be_focused()
    finally:
        browser.close(); p.stop()


def test_guide_example_and_write_paths(server: str) -> None:
    p, browser, pg = _open(server, returning=False)
    try:
        pg.click("#guide-example")
        expect(pg.locator("#status")).to_have_text("valid")
        expect(pg.locator("#step-fix")).to_have_attribute("aria-current", "step")
        assert "Jordan Avery" in pg.input_value("#source")
        pg.click("#btn-guide")
        expect(pg.locator("#guide")).to_be_visible()
        pg.click("#guide-write")
        expect(pg.locator("#guide")).to_be_hidden()
        expect(pg.locator("#source")).to_be_focused()
    finally:
        browser.close(); p.stop()


def test_dont_show_again_is_remembered_and_the_guide_button_reopens_it(server: str) -> None:
    p = sync_playwright().start()
    browser = p.chromium.launch(executable_path=CHROMIUM, args=["--no-sandbox"])
    try:
        ctx = browser.new_context()                       # same context across reloads, so localStorage persists
        pg = ctx.new_page()
        pg.goto(server)
        expect(pg.locator("#guide")).to_be_visible()
        pg.press("body", "Escape")                        # closing without ticking the box does not hide it next time
        expect(pg.locator("#guide")).to_be_hidden()
        pg.reload()
        expect(pg.locator("#guide")).to_be_visible()
        pg.check("#guide-hide")
        pg.press("body", "Escape")
        expect(pg.locator("#guide")).to_be_hidden()
        pg.reload()
        expect(pg.locator("#status")).to_contain_text("ready")
        expect(pg.locator("#guide")).to_be_hidden()      # remembered
        pg.click("#btn-guide")
        expect(pg.locator("#guide")).to_be_visible()      # and always reachable
    finally:
        browser.close(); p.stop()


def test_guide_adapts_when_import_is_disabled() -> None:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = uvicorn.Server(uvicorn.Config(create_app(Settings(enable_import=False, rate_limit_per_min=0)), port=port, log_level="warning"))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    while not srv.started:
        time.sleep(0.05)
    p = browser = None
    try:
        p, browser, pg = _open(f"http://127.0.0.1:{port}", returning=False)
        expect(pg.locator("#guide")).to_be_visible()
        expect(pg.locator("#guide-upload")).to_be_hidden()
        expect(pg.locator("#guide-privacy")).to_contain_text("import is switched off")
        expect(pg.locator("#step-import")).to_be_hidden()
    finally:
        if browser:
            browser.close()
        if p:
            p.stop()
        srv.should_exit = True
        t.join(5)


def test_guide_works_on_a_phone_sized_screen(server: str) -> None:
    p, browser, pg = _open(server, returning=False, viewport={"width": 390, "height": 700})
    try:
        expect(pg.locator("#guide")).to_be_visible()
        assert pg.evaluate("document.getElementById('guide').scrollTop") == 0        # opens at the title, not scrolled to a button
        expect(pg.locator("#guide h2")).to_be_in_viewport()
        box = pg.locator("#guide").bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= 390 + 1          # fits the width, no horizontal overflow
        assert not pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
        pg.click("#guide-upload")                                              # the primary action is reachable by scrolling
        expect(pg.locator("#guide")).to_be_hidden()
    finally:
        browser.close(); p.stop()
