import logging
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import NoResultFound, SQLAlchemyError

from app.api import analytics, datasets, reports
from app.datasets.files import MAX_BYTES

app = FastAPI(title="MarginX", version="0.3.0")
app.include_router(datasets.router, prefix="/api/v1")
app.include_router(analytics.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")


@app.middleware("http")
async def request_limits(request: Request, call_next):
    request_id = uuid4().hex
    response = None
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdecimal() or len(length) > 12 or "transfer-encoding" in request.headers:
            response = JSONResponse({"detail": "Content-Length required"}, status_code=411)
        elif int(length) > MAX_BYTES + 65536:
            response = JSONResponse({"detail": "Upload too large"}, status_code=413)
    if response is None:
        response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    logging.getLogger("marginx").info("%s %s %s", request_id, request.method, response.status_code)
    return response


@app.exception_handler(NoResultFound)
async def missing_dataset(request, exc):
    return JSONResponse({"detail": "Dataset not found"}, status_code=404)


@app.exception_handler(SQLAlchemyError)
async def unavailable(request, exc):
    return JSONResponse({"detail": "Database operation failed"}, status_code=503)


class Health(BaseModel):
    status: str


@app.get("/health")
def health() -> Health:
    """Check process liveness independently of database availability."""
    return Health(status="ok")
