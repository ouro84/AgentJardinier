"""UI static export serving (M3, #15): the GET catch-all over STATIC_DIR.

Zero network. The export is faked with a minimal tree - the contract under
test is the resolver (exact files, fixed-route .html, containment) and the
routing order (API routes first, POST /mcp untouched), not Next.js itself.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agentjardinier.app import create_app
from agentjardinier.runtime import RuntimeStatus
from agentjardinier.settings import load_settings


@pytest.fixture
def export_dir(tmp_path):
    """A fake Next.js static export: one asset, two fixed-route pages."""
    out = tmp_path / "out"
    (out / "_next" / "static").mkdir(parents=True)
    (out / "_next" / "static" / "chunk.js").write_text("console.log(1)")
    (out / "index.html").write_text("<html>inventaire</html>")
    (out / "plante.html").write_text("<html>fiche</html>")
    for page in ("journal", "boucle", "nouvelle", "modifier", "connexion", "inventaire"):
        (out / f"{page}.html").write_text(f"<html>{page}</html>")
    # Next.js RSC payload, fetched by the client router on navigation.
    (out / "connexion.txt").write_text("rsc connexion")
    (out / "404.html").write_text("<html>page introuvable</html>")
    return out


@pytest.fixture
def static_client(clean_env, export_dir):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    clean_env.setenv("STATIC_DIR", str(export_dir))
    settings = load_settings(env_file=None)
    app = create_app(settings, RuntimeStatus())
    return TestClient(app)


def test_root_serves_index(static_client):
    response = static_client.get("/")
    assert response.status_code == 200
    assert "inventaire" in response.text
    assert response.headers["content-type"].startswith("text/html")


def test_fixed_route_resolves_page_html(static_client):
    # The M3 routing decision: fixed pages + query param, so the export has
    # one plante.html and any deep link resolves without a server fallback.
    response = static_client.get("/plante")
    assert response.status_code == 200
    assert "fiche" in response.text


def test_assets_resolve_as_exact_files(static_client):
    response = static_client.get("/_next/static/chunk.js")
    assert response.status_code == 200
    assert "javascript" in response.headers["content-type"]


def test_unknown_path_is_404(static_client):
    assert static_client.get("/aucune-page").status_code == 404


@pytest.mark.parametrize(
    "attempt", ["..%2F..%2F.env", "a/b/../../env", "../pyproject.toml"]
)
def test_traversal_is_rejected(static_client, attempt):
    assert static_client.get(f"/{attempt}").status_code == 404


def test_api_routes_match_before_catch_all(static_client):
    response = static_client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_page_paths_never_collide_with_api_routes(static_client):
    # Regression (M3 session): a UI page path (/journal) that an API route
    # would shadow answers 401 JSON instead of the page HTML. The API read
    # lives at /solicitations; every fixed page path resolves to its .html.
    for page in ("journal", "boucle", "plante", "nouvelle", "modifier", "connexion"):
        response = static_client.get(f"/{page}")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/html")


def test_post_mcp_still_reaches_transport(static_client):
    # 401 (not 404/405): the request reached the bearer-protected MCP
    # transport, proving the GET-only catch-all did not swallow it.
    response = static_client.post("/mcp", json={"x": 1})
    assert response.status_code == 401


def test_no_static_dir_serves_no_ui(clean_env, tmp_path):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    settings = load_settings(env_file=None)
    assert settings.static_dir is None
    app = create_app(settings, RuntimeStatus())
    http = TestClient(app)
    # Without STATIC_DIR nothing is served at "/": the request falls
    # through to the MCP mount, whose bearer answers 401 (pre-M3 behavior).
    assert http.get("/").status_code == 401


def test_static_dir_missing_on_disk_is_ignored(clean_env, tmp_path):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    clean_env.setenv("STATIC_DIR", str(tmp_path / "absent"))
    settings = load_settings(env_file=None)
    app = create_app(settings, RuntimeStatus())
    assert TestClient(app).get("/").status_code == 401


def test_dev_origin_enables_cors(clean_env, export_dir):
    clean_env.setenv("HA_BASE_URL", "http://192.0.2.10:8123")
    clean_env.setenv("HA_TOKEN", "ha-token-value")
    clean_env.setenv("API_BEARER_TOKEN", "api-token-value")
    clean_env.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    clean_env.setenv("ZAI_API_KEY", "test-zai-key")
    clean_env.setenv("GOOGLE_API_KEY", "test-google-key")
    clean_env.setenv("STATIC_DIR", str(export_dir))
    clean_env.setenv("UI_DEV_ORIGIN", "http://localhost:3000")
    settings = load_settings(env_file=None)
    http = TestClient(create_app(settings, RuntimeStatus()))
    response = http.get(
        "/health", headers={"Origin": "http://localhost:3000"}
    )
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    other = http.get("/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in other.headers


def test_no_dev_origin_no_cors(static_client):
    response = static_client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert "access-control-allow-origin" not in response.headers


# Cache policy (bug 2026-11-28: after the DA v3 deploy the PIN screen and the
# home kept the old design - the HTML and RSC payloads carried no
# Cache-Control, so browsers cached them heuristically and kept the old build).


@pytest.mark.parametrize("path", ["/", "/connexion", "/inventaire", "/plante"])
def test_pages_must_revalidate(static_client, path):
    response = static_client.get(path)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"


def test_rsc_payloads_must_revalidate(static_client):
    response = static_client.get("/connexion.txt")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"


def test_hashed_build_assets_are_immutable(static_client):
    response = static_client.get("/_next/static/chunk.js")
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"


@pytest.mark.parametrize("path", ["/", "/inventaire", "/connexion.txt"])
def test_head_reaches_the_export_not_the_mcp_mount(static_client, path):
    # Next.js prefetches with HEAD; GET-only routing sent it to the bearer-
    # guarded MCP mount (401 on every nav link).
    response = static_client.head(path)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"


def test_unknown_page_serves_the_export_404(static_client):
    response = static_client.get("/aucune-page")
    assert response.status_code == 404
    assert "page introuvable" in response.text
    assert response.headers["cache-control"] == "no-cache"
