"""Single-owner HTTPS deployment. Local development uses app.main directly."""
import os
from base64 import b64encode
from pathlib import Path
from secrets import compare_digest

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from app.main import app as api


def create_app(dist=None):
    password = os.getenv("MARGINX_PASSWORD", "")
    if len(password) < 24 or not password.isascii() or not password.isprintable():
        raise RuntimeError("Set MARGINX_PASSWORD to a random printable ASCII secret of 24+ characters")
    expected = b"Basic " + b64encode(f"marginx:{password}".encode())
    dist = dist or Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if not (dist / "index.html").is_file():
        raise RuntimeError("Build the React frontend before starting the hosted app")
    site = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @site.middleware("http")
    async def protect(request: Request, call_next):
        if request.url.path == "/health" and request.method == "GET":
            return Response('{"status":"ok"}', media_type="application/json")
        if not compare_digest(request.headers.get("authorization", "").encode(), expected):
            return Response(status_code=401, headers={
                "WWW-Authenticate": 'Basic realm="MarginX"', "Cache-Control": "no-store"})
        if request.method not in {"GET", "HEAD"}:
            origin = request.headers.get("origin")
            if origin != "https://" + request.headers.get("host", ""):
                return Response(status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    site.mount("/assets", StaticFiles(directory=dist / "assets"))

    def dashboard():
        return FileResponse(dist / "index.html")

    for page in ("", "leakage", "sales", "products", "customers", "regions",
                 "simulator", "reports", "data", "settings"):
        site.add_api_route("/" + page, dashboard, methods=["GET"])
    site.mount("/", api)
    return site
