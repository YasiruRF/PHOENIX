"""The deployment files must not drift from the code they refer to."""
import re
from pathlib import Path

from fastapi.testclient import TestClient

from phoenix.api.app import create_app
from phoenix.api.settings import Settings

ROOT = Path(__file__).resolve().parents[1]


def test_render_blueprint_matches_the_app() -> None:
    text = (ROOT / "render.yaml").read_text()
    health = re.search(r"healthCheckPath:\s*(\S+)", text).group(1)
    assert TestClient(create_app(Settings())).get(health).status_code == 200
    settings_src = (ROOT / "src/phoenix/api/settings.py").read_text()
    for key in re.findall(r"- key:\s*(\w+)", text):
        assert key in settings_src, f"render.yaml sets {key}, which the app does not read"
    assert "runtime: docker" in text


def test_dockerfile_points_at_a_real_entrypoint_and_port() -> None:
    d = (ROOT / "Dockerfile").read_text()
    assert "phoenix.api.app:app" in d and "${PORT}" in d and "USER phoenix" in d and 'pip install ".[api]"' in d
    assert "fonts-dejavu-core" in d
    from phoenix.api.app import app
    assert app is not None


def test_dockerignore_keeps_private_data_out_of_the_image() -> None:
    ignored = (ROOT / ".dockerignore").read_text().split()
    assert {"private/", "build/", ".git"} <= set(ignored)


def test_packaged_ui_files_are_declared() -> None:
    py = (ROOT / "pyproject.toml").read_text()
    assert '"phoenix.api" = ["static/*"]' in py and "[project.scripts]" in py
    for name in ("index.html", "app.js", "style.css", "example.cvml"):
        assert (ROOT / "src/phoenix/api/static" / name).exists()
