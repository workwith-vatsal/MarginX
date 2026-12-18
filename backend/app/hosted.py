"""Private administrator workspace and separate public sample."""
import asyncio
import os
import time
from collections import deque
from math import ceil
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError

from app.admin import Admin, page as login_page
from app.main import app as api
from app.guest import demo_app

RECOVERY_ACTIONS = {
    "/auth/recovery/prepare": "prepare",
    "/auth/recovery/confirm": "confirm",
    "/auth/recovery/cancel": "cancel",
}


class Window:
    """One bounded rolling window per service, updated on the ASGI event loop."""
    def __init__(self, limit):
        self.limit = limit
        self.times = deque(maxlen=limit)

    def retry_after(self):
        now = time.monotonic()
        while self.times and now - self.times[0] >= 60:
            self.times.popleft()
        return ceil(60 - (now - self.times[0])) if len(self.times) == self.limit else 0

    def record(self):
        self.times.append(time.monotonic())


def throttle(seconds):
    return Response("Too many requests. Please retry shortly.", status_code=429,
                    headers={"Retry-After": str(seconds)})


def create_app(dist=None):
    password = os.getenv("MARGINX_PASSWORD", "")
    if len(password) < 24 or not password.isascii() or not password.isprintable():
        raise RuntimeError("Set MARGINX_PASSWORD to a random printable ASCII secret of 24+ characters")
    admin = Admin(password)
    auth_lock = asyncio.Lock()
    dist = dist or Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if not (dist / "index.html").is_file():
        raise RuntimeError("Build the React frontend before starting the hosted app")
    site = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    failures = Window(10)
    queries = Window(180)
    slots = asyncio.Semaphore(2)

    @site.middleware("http")
    async def protect(request: Request, call_next):
        if request.url.path == "/health" and request.method == "GET":
            return Response('{"status":"ok"}', media_type="application/json")
        path = request.url.path
        guest = path == "/demo" or path.startswith("/demo/")
        if request.method not in {"GET", "HEAD"}:
            origin = request.headers.get("origin")
            if origin != "https://" + request.headers.get("host", ""):
                return Response(status_code=403)
        action = RECOVERY_ACTIONS.get(path)
        if (path == "/auth/login" or action) and request.method == "POST":
            fields = await admin.parse_login(request)
            if isinstance(fields, Response):
                return fields
            async with auth_lock:
                if action not in {"confirm", "cancel"} and (delay := failures.retry_after()):
                    return throttle(delay)
                if action:
                    try:
                        response = await admin.replace_codes(request, action, fields)
                    except SQLAlchemyError:
                        return Response(status_code=503)
                    if action == "prepare" and response.status_code == 403:
                        failures.record()
                    return response
                response = await admin.login(fields)
                if response.status_code != 303:
                    failures.record()
                return response
        if path == "/auth/logout" and request.method == "POST":
            async with auth_lock:
                return admin.logout(request)
        if not guest and not path.startswith("/assets/") and not admin.active(request):
            if request.method == "GET" and not path.startswith("/api/"):
                return login_page()
            return Response(status_code=401)
        if guest and path.startswith("/demo/api/"):
            if delay := queries.retry_after():
                return throttle(delay)
            queries.record()
            if request.method == "POST":
                size = request.headers.get("content-length", "")
                if not size.isdigit() or len(size) > 5 or int(size) > 16384 or "transfer-encoding" in request.headers:
                    return Response(status_code=413)
            try:
                await asyncio.wait_for(slots.acquire(), timeout=25)
            except asyncio.TimeoutError:
                return throttle(5)
            try:
                return await call_next(request)
            finally:
                slots.release()
        return await call_next(request)

    @site.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        scripts = "'self'"
        styles = "'self' 'unsafe-inline'"
        # FastAPI's generated documentation loads its UI from jsDelivr.
        if request.url.path in ("/docs", "/docs/oauth2-redirect", "/redoc"):
            scripts += " https://cdn.jsdelivr.net 'unsafe-inline'"
            styles += " https://cdn.jsdelivr.net"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; "
            "form-action 'self'; connect-src 'self'; img-src 'self' data:; font-src 'self'; "
            f"script-src {scripts}; style-src {styles}"
        )
        return response

    site.mount("/assets", StaticFiles(directory=dist / "assets"))

    def dashboard():
        return FileResponse(dist / "index.html")

    demo = demo_app()
    for page in ("", "leakage", "sales", "products", "customers", "regions",
                 "simulator", "reports", "data", "settings"):
        site.add_api_route("/" + page, dashboard, methods=["GET"])
        if page != "data":
            demo.add_api_route("/" + page, dashboard, methods=["GET"])
    site.add_api_route("/demo", lambda: RedirectResponse("/demo/"), methods=["GET"])
    site.mount("/demo", demo)
    site.mount("/", api)
    return site
