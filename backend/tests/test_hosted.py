import secrets

import pytest
from fastapi.testclient import TestClient

from app.hosted import create_app
from app.start_hosted import prepare_database


def test_requires_secret_and_tls(monkeypatch):
    monkeypatch.delenv("MARGINX_PASSWORD", raising=False)
    with pytest.raises(RuntimeError, match="MARGINX_PASSWORD"):
        create_app()
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/example")
    with pytest.raises(RuntimeError, match="sslmode"):
        prepare_database()


def test_hosted_access(tmp_path, monkeypatch):
    password = secrets.token_hex(24)
    monkeypatch.setenv("MARGINX_PASSWORD", password)
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/app.js").write_text("demo")
    (tmp_path / "index.html").write_text("dashboard")
    with TestClient(create_app(tmp_path), base_url="https://example.org") as client:
        assert client.get("/health").json() == {"status": "ok"}
        for path in ["/", "/products", "/assets/app.js", "/api/v1/datasets", "/docs", "/openapi.json"]:
            assert client.get(path).status_code == 401
        assert client.get("/", auth=("marginx", "invalid")).status_code == 401
        client.auth = ("marginx", password)
        assert client.get("/products").text == "dashboard"
        assert client.get("/assets/app.js").text == "demo"
        assert client.get("/api/v1/datasets/schema").status_code == 200
        assert client.get("/api/v1/missing").status_code == 404
        assert client.post("/api/v1/datasets").status_code == 403
        assert client.delete("/unknown", headers={"Origin": "https://other.org"}).status_code == 403
        assert client.post("/unknown", headers={"Origin": "https://example.org"}).status_code == 404
        assert "no-store" in client.get("/").headers["cache-control"]
