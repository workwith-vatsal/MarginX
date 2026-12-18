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
        for path in ["/", "/products", "/data", "/api/v1/datasets", "/docs", "/openapi.json"]:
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


@pytest.fixture
def hosted(tmp_path, monkeypatch):
    monkeypatch.setenv("MARGINX_PASSWORD", secrets.token_hex(24))
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/app.js").write_text("demo")
    (tmp_path / "index.html").write_text("dashboard")
    with TestClient(create_app(tmp_path), base_url="https://example.org") as client:
        yield client


def test_headers_and_login_window(hosted, monkeypatch):
    from app import hosted as module
    from types import SimpleNamespace
    clock = SimpleNamespace(monotonic=lambda: 100)
    monkeypatch.setattr(module, "time", clock)
    for path in ["/", "/health", "/assets/app.js", "/demo/", "/demo/data"]:
        response = hosted.get(path)
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
        assert "script-src 'self';" in response.headers["content-security-policy"]
        assert "camera=()" in response.headers["permissions-policy"]
        assert response.headers["strict-transport-security"] == "max-age=31536000"
    for _ in range(10):
        assert hosted.get("/", auth=("marginx", "fixture")).status_code == 401
    limited = hosted.get("/", auth=("marginx", "fixture"))
    assert limited.status_code == 429 and limited.headers["retry-after"] == "60"
    assert hosted.get("/demo/").status_code == 200
    clock.monotonic = lambda: 160
    assert hosted.get("/", auth=("marginx", "fixture")).status_code == 401


def test_demo_isolated(hosted, database, sample):
    from app.db.connection import database as get_database
    from app.db.schema_v1 import datasets
    import sqlalchemy as sa

    demo = next(r.app for r in hosted.app.routes if r.path == "/demo" and hasattr(r.app, "dependency_overrides"))
    demo.dependency_overrides[get_database] = lambda: database
    assert hosted.get("/demo").text == "dashboard"
    assert hosted.get("/demo/products").text == "dashboard"
    assert hosted.get("/demo/data").status_code == 404
    assert hosted.get("/demo/docs").status_code == 404
    root = "/demo/api/v1/datasets"
    uid = sample.metadata["dataset_id"]
    with database.connect() as conn:
        other = conn.scalar(sa.select(datasets.c.dataset_id).where(datasets.c.dataset_id != uid))
    assert other is not None
    response = hosted.get(root).json()
    assert response["total"] == 1 and response["items"][0]["dataset_id"] == str(uid)
    for suffix in ["", "/overview", "/reports", "/tables/products", "/scenarios"]:
        assert hosted.get(f"{root}/{other}{suffix}").status_code == 404
    base = f"{root}/{uid}"
    assert hosted.get(base).json()["synthetic"]
    assert hosted.get(base + "/overview").json()["data"]["net"] == "19874152.00"
    assert hosted.get(base + "/tables/products").json()["total"] == 10
    assert hosted.get(base + "/tables/orders").status_code == 422
    assert hosted.get("/demo/api/v1/imports").status_code == 404
    headers = {"Origin": "https://example.org"}
    assert hosted.post(root, headers=headers, json={}).status_code == 405
    assert hosted.delete(base, headers=headers).status_code == 405
    assert hosted.post(base + "/scenarios", json={}).status_code == 403
    assert hosted.post(base + "/scenarios", headers=headers, content=b"x"*16385).status_code == 413
    plan = hosted.post(base + "/scenarios", headers=headers,
                       json={"scenarios": [{"name": "Freight", "shipping": 80}]})
    assert float(plan.json()["data"]["estimates"][0]["delta"]) == 167048
    assert hosted.get(base + "/overview?method=cod").json()["data"]["orders"] == 5347
    assert hosted.get(base + "/overview").json()["data"]["orders"] == 12000
    assert hosted.get(base + "/reports/csv").content.startswith(b"\xef\xbb\xbfsection")
    assert hosted.get(f"{root}/{other}/overview").status_code == 404
