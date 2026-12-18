import re
import secrets
import time
from types import SimpleNamespace

import pyotp
import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app import admin
from app.hosted import create_app
from app.start_hosted import prepare_database


def test_requires_secret_and_tls(monkeypatch):
    monkeypatch.delenv("MARGINX_PASSWORD", raising=False)
    with pytest.raises(RuntimeError, match="MARGINX_PASSWORD"):
        create_app()
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/example")
    with pytest.raises(RuntimeError, match="sslmode"):
        prepare_database()


ORIGIN = {"Origin": "https://example.org"}


def enroll(client, password, recovery=""):
    result = client.post("/auth/login", data=dict(password=password, code=recovery), headers=ORIGIN)
    assert result.status_code == 200 and "data:image/png" in result.text
    secret = re.search(r"<code>(.*?)</code>", result.text)[1]
    setup = re.search(r'name="setup" value="(.*?)"', result.text)[1]
    backup = re.search(r"<pre>(.*?)<br>", result.text)[1]
    assert client.get("/").status_code == 401
    form = dict(setup=setup, code=pyotp.TOTP(secret).now())
    response = client.post("/auth/login", data=form, headers=ORIGIN, follow_redirects=False)
    assert response.status_code == 303
    assert all(key in response.headers["set-cookie"].lower() for key in ("secure","httponly","samesite=strict"))
    return secret, backup, form["code"]


def test_hosted_access(tmp_path, monkeypatch, database):
    with database.begin() as conn:
        conn.execute(sa.text(admin.DDL))
    monkeypatch.setattr(admin, "database", lambda: database)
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
        assert client.get("/", auth=("marginx", password)).status_code == 401
        assert client.post("/auth/login", data=dict(password=password)).status_code == 403
        secret, backup, used = enroll(client, password)
        with database.connect() as conn:
            row = conn.execute(sa.text("SELECT * FROM marginx_admin")).first()
            assert secret.encode() not in bytes(row.seed) and backup not in row.recovery
        assert client.get("/products").text == "dashboard"
        assert client.get("/assets/app.js").text == "demo"
        assert client.get("/api/v1/datasets/schema").status_code == 200
        assert client.get("/api/v1/missing").status_code == 404
        assert client.post("/api/v1/datasets").status_code == 403
        assert client.delete("/unknown", headers={"Origin": "https://other.org"}).status_code == 403
        assert client.post("/unknown", headers={"Origin": "https://example.org"}).status_code == 404
        assert "no-store" in client.get("/").headers["cache-control"]
        client.post("/auth/logout", headers=ORIGIN)
        assert client.get("/").status_code == 401
    with TestClient(create_app(tmp_path), base_url="https://example.org") as client:
        def login(code):
            return client.post("/auth/login", data=dict(password=password,code=code), headers=ORIGIN)
        for invalid in ("", "wrong", used):
            assert login(invalid).status_code == 401
        assert login(pyotp.TOTP(secret).at(time.time()+30)).text == "dashboard"
        client.post("/auth/logout", headers=ORIGIN)
        enroll(client, password, backup)
        assert login(backup).status_code == 401
        with monkeypatch.context() as patch:
            from types import SimpleNamespace
            patch.setattr(admin, "time", SimpleNamespace(monotonic=lambda: time.monotonic()+admin.TTL+1))
            assert client.get("/products").status_code == 401


@pytest.fixture
def enrolled(tmp_path, monkeypatch, database):
    # The session fixture supplies a disposable, randomly named PostgreSQL schema.
    with database.begin() as conn:
        conn.execute(sa.text(admin.DDL))
        conn.execute(sa.text("DELETE FROM marginx_admin"))
    monkeypatch.setattr(admin, "database", lambda: database)
    password = secrets.token_hex(24)
    monkeypatch.setenv("MARGINX_PASSWORD", password)
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("dashboard")
    clock = SimpleNamespace(now=time.time())
    monkeypatch.setattr(admin, "time", SimpleNamespace(
        time=lambda: clock.now, monotonic=lambda: clock.now,
    ))
    with TestClient(create_app(tmp_path), base_url="https://example.org") as client:
        seed, original, used = enroll(client, password)

        def next_code():
            clock.now += 30
            return pyotp.TOTP(seed).at(clock.now)

        yield SimpleNamespace(client=client, password=password, next_code=next_code,
                              old=original, used=used, clock=clock, seed=seed)
    with database.begin() as conn:
        conn.execute(sa.text("DELETE FROM marginx_admin"))


def recovery(a, action="prepare", **fields):
    return a.client.post("/auth/recovery/" + action, headers=ORIGIN, data=fields)


def preview(a):
    result = recovery(a, password=a.password, code=a.next_code())
    assert result.status_code == 200 and "no-store" in result.headers["cache-control"]
    data = result.json()
    assert len(set(data["codes"])) == 5 and 0 < data["seconds"] <= 300
    return data


def test_replace_recovery_codes(enrolled, database, caplog):
    a = enrolled
    # A pending re-enrollment using an old code must not survive rotation.
    started = a.client.post("/auth/login", headers=ORIGIN, data=dict(password=a.password, code=a.old))
    setup = re.search(r'name="setup" value="(.*?)"', started.text)[1]
    pending_seed = re.search(r"<code>(.*?)</code>", started.text)[1]
    with database.connect() as conn:
        before = conn.execute(sa.text("SELECT seed,recovery FROM marginx_admin")).one()
    data = preview(a)
    with database.connect() as conn:
        assert conn.execute(sa.text("SELECT seed,recovery FROM marginx_admin")).one() == before
    assert recovery(a, "confirm", nonce="wrong").status_code == 409
    assert recovery(a, "confirm", nonce=data["nonce"]).status_code == 204
    assert recovery(a, "confirm", nonce=data["nonce"]).status_code == 409
    with database.connect() as conn:
        after = conn.execute(sa.text("SELECT seed,recovery FROM marginx_admin")).one()
    assert before.seed == after.seed
    assert after.recovery == list(map(admin.digest, data["codes"]))
    assert not set(before.recovery).intersection(after.recovery)
    assert a.client.get("/settings").text == "dashboard"
    a.client.post("/auth/logout", headers=ORIGIN)
    assert a.client.post("/auth/login", headers=ORIGIN, data=dict(
        setup=setup, code=pyotp.TOTP(pending_seed).at(a.clock.now))).status_code == 401
    assert a.client.post("/auth/login", headers=ORIGIN, data=dict(
        password=a.password, code=a.old)).status_code == 401
    fresh = a.next_code()
    assert a.client.post("/auth/login", headers=ORIGIN, data=dict(
        password=a.password, code=fresh)).text == "dashboard"
    a.client.post("/auth/logout", headers=ORIGIN)
    # Completing the usual lost-device recovery consumes the new set.
    a.clock.now = time.time()
    enroll(a.client, a.password, data["codes"][0])
    assert a.client.post("/auth/login", headers=ORIGIN, data=dict(
        password=a.password, code=data["codes"][0])).status_code == 401
    for secret in [a.password, a.seed, data["nonce"], *data["codes"]]:
        assert secret not in caplog.text


def test_cancel_expire_and_supersede(enrolled, database):
    a = enrolled
    first = preview(a)
    second = preview(a)
    assert recovery(a, "confirm", nonce=first["nonce"]).status_code == 409
    assert recovery(a, "cancel", nonce=second["nonce"]).status_code == 204
    assert recovery(a, "confirm", nonce=second["nonce"]).status_code == 409
    third = preview(a)
    a.clock.now += 301
    assert recovery(a, "confirm", nonce=third["nonce"]).status_code == 409
    with database.connect() as conn:
        assert admin.digest(a.old) in conn.scalar(sa.text("SELECT recovery FROM marginx_admin"))
    a.client.post("/auth/logout", headers=ORIGIN)
    a.clock.now = time.time()
    enroll(a.client, a.password, a.old)


def test_replacement_requires_fresh_authentication(enrolled):
    a = enrolled
    path = "/auth/recovery/prepare"
    assert a.client.post(path, data=dict(password=a.password, code=a.used)).status_code == 403
    assert a.client.post(path, headers=ORIGIN, json={}).status_code == 415
    assert recovery(a, password="x"*4100, code="").status_code == 413
    for code in [a.used, a.old, "", "12345"]:
        assert recovery(a, password=a.password, code=code).status_code == 403
    fresh = a.next_code()
    assert recovery(a, password="incorrect", code=fresh).status_code == 403
    assert recovery(a, password=a.password, code=fresh).status_code == 200
    assert recovery(a, password=a.password, code=fresh).status_code == 403
    a.client.post("/auth/logout", headers=ORIGIN)
    for action in ["prepare", "confirm", "cancel"]:
        assert recovery(a, action, password=a.password, code=a.next_code()).status_code == 401


def test_replacement_session_binding(enrolled):
    a = enrolled
    data = preview(a)
    original = a.client.cookies.get(admin.COOKIE)
    assert a.client.post("/auth/login", headers=ORIGIN, data=dict(
        password=a.password, code=a.next_code())).text == "dashboard"
    assert recovery(a, "confirm", nonce=data["nonce"]).status_code == 409
    other = preview(a)
    other_session = a.client.cookies.get(admin.COOKIE)
    a.client.cookies.clear()
    a.client.cookies.set(admin.COOKIE, original)
    assert recovery(a, "confirm", nonce=data["nonce"]).status_code == 204
    a.client.cookies.set(admin.COOKIE, other_session)
    assert recovery(a, "confirm", nonce=other["nonce"]).status_code == 409
    expiring = preview(a)
    a.clock.now += admin.TTL + 1
    assert recovery(a, "confirm", nonce=expiring["nonce"]).status_code == 401


def test_replacement_database_failure(enrolled, database, monkeypatch):
    data = preview(enrolled)

    def unavailable(pending):
        raise sa.exc.SQLAlchemyError("private database details")

    monkeypatch.setattr(admin.Admin, "commit_replacement", staticmethod(unavailable))
    response = recovery(enrolled, "confirm", nonce=data["nonce"])
    assert response.status_code == 503 and not response.content
    with database.connect() as conn:
        assert admin.digest(enrolled.old) in conn.scalar(sa.text("SELECT recovery FROM marginx_admin"))


def test_replacement_failure_budget(enrolled):
    for _ in range(9):  # First-time enrollment used one slot.
        assert recovery(enrolled, password="invalid").status_code == 403
    result = recovery(enrolled, password=enrolled.password, code=enrolled.next_code())
    assert result.status_code == 429 and "retry-after" in result.headers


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
        assert hosted.post("/auth/login", headers=ORIGIN, data={"password": "fixture"}).status_code == 401
    limited = hosted.post("/auth/login", headers=ORIGIN, data={"password": "fixture"})
    assert limited.status_code == 429 and limited.headers["retry-after"] == "60"
    assert hosted.get("/demo/").status_code == 200
    clock.monotonic = lambda: 160
    assert hosted.post("/auth/login", headers=ORIGIN, data={"password": "fixture"}).status_code == 401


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
