"""Read-only management reporting and Power BI exports."""
from typing import Literal

from fastapi import APIRouter, HTTPException, Response

from app.reporting.model import management
from app.reporting.pdf import management_pdf
from app.reporting.powerbi import package
from app.reporting.tabular import management_csv, workbook
from .analytics import Result, Scope, result

router = APIRouter(prefix="/datasets/{dataset_id}/reports", tags=["Management reports"])
FORMATS = {
    "pdf": ("application/pdf", management_pdf),
    "csv": ("text/csv", management_csv),
    "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", workbook),
    "zip": ("application/zip", package),
}


@router.get("")
def preview(scope: Scope) -> Result:
    """Return the financial and operational sections for this selection."""
    if scope.lines.empty:
        return result(scope, {"baseline": scope.summary()})
    return result(scope, management(scope))


@router.get("/{kind}", response_class=Response)
def download(scope: Scope, kind: Literal["pdf", "csv", "xlsx", "zip"]) -> Response:
    """Download the executive PDF, analytical CSV/XLSX or Power BI CSV package."""
    if scope.lines.empty:
        raise HTTPException(422, "No orders match this selection")
    mime, render = FORMATS[kind]
    payload = render(scope if kind == "zip" else management(scope))
    origin = "Synthetic" if scope.metadata["synthetic"] else "Uploaded"
    title = "PowerBI" if kind == "zip" else "Management"
    filename = f"MarginX-{origin}-{title}-{scope.metadata['digest'][:12]}.{kind}"
    return Response(payload, media_type=mime, headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})
