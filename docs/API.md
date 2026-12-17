# MarginX local API · v1

Run these commands in PowerShell from backend after the [initial setup](../README.md). The database must be migrated to revision 002 and contain an accepted snapshot.

```powershell
$python = "../.venv/Scripts/python.exe"
& $python local_db.py
. ./env.ps1
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [interactive documentation](http://127.0.0.1:8000/docs) or [OpenAPI JSON](http://127.0.0.1:8000/openapi.json). This is a local single-user application. Keep it bound to loopback. No authentication is implemented. GET /health tests process liveness without database access.

## Read a dashboard

In a second PowerShell window, select an accepted dataset by UUID. The example selects the most recently created dataset.

```powershell
$api = "http://127.0.0.1:8000/api/v1"
$catalog = Invoke-RestMethod "$api/datasets"
$id = $catalog.items[0].dataset_id
(Invoke-RestMethod "$api/datasets/$id/overview").data
(Invoke-RestMethod "$api/datasets/$id/products?start=2025-10-01&end=2025-12-31&limit=5").data.items
```

Every path below is relative to /api/v1/datasets/{dataset_id}. All analytics requests take GET. The response contains dataset metadata, applied filters, INR currency, metric definition revision and data. Money and ratios are decimal strings so clients can retain exact precision. Rates are percentages. Missing denominators produce null. Counts and IDs are integers. Page objects contain items, total, limit and offset. The default page size is 50, maximum 250. Offset starts at zero.

| Path | Result |
| --- | --- |
| /overview | Financial KPI object with counts and denominators |
| /sales | Chronological page, interval = month or quarter |
| /products | Contribution ranking, level = product or category |
| /regions | Contribution ranking, level = state or city |
| /breakdown/{dimension} | Page by method, promotion, status, reason, segment or buyer_type |
| /customers | Buyer totals, frequency, estimated contribution LTV and paginated customers. lifetime_windows accepts 1–100, default 1 |
| /cohorts | Acquisition month, age in months, cohort size, active buyers and retention |
| /leakage | Baseline, observed expense total, distinct affected order count and ten findings with evidence, possible causes and management actions |
| /scenarios | Baseline, display inputs and enabled controls for this scope |

Filters intersect. Use inclusive start and end dates (YYYY-MM-DD, IST), product_id, category, city, state, status (cancelled, failed, returned, delivered) and method (cod, prepaid). Strings match exactly. Empty results return zero counts and unavailable ratios. See [analytical definitions](ANALYTICS_METHODOLOGY.md) before combining groups.

## Compare policies

POST /api/v1/datasets/{dataset_id}/scenarios accepts the same query filters as GET /overview. Supply JSON with one to four named plans. Names must be distinct after trimming surrounding whitespace and converting to lowercase. This read-only operation returns baseline, inputs, enabled and estimates. The example leaves the first plan unchanged and sets average freight to ₹80 in the second.

```json
{
  "scenarios": [
    {"name": "Unchanged"},
    {"name": "Freight contract", "shipping": 80}
  ]
}
```

Optional discount_rate, return_rate and cod_failure_rate are target percentages from 0 to 100. Shipping is a nonnegative INR amount per dispatched order up to 100,000,000. cost_change and fee_change are relative percentages from −100 to 500. All controls accept two fractional digits. A changed input without sufficient supporting records or an invalid field returns 422. No scenario is saved. See [decision methodology](DECISION_INTELLIGENCE.md) for the interaction between controls.

## Manage datasets

These paths are relative to /api/v1.

| Method and path | Behaviour |
| --- | --- |
| GET /datasets | Newest first, paginated |
| GET /datasets/schema | Table, field and type dictionary |
| GET /datasets/{id} | Provenance, digest, table counts and order date bounds |
| GET /datasets/{id}/tables/{table} | Paginated records in primary key order |
| GET /datasets/{id}/export | Full XLSX, or add ?table=orders for a single named CSV. X-Dataset-Origin indicates synthetic or uploaded |
| POST /datasets/preview | Parse and validate without saving. Inspect valid, errors, duplicate, digest and tables |
| POST /datasets | Revalidate the full submission and commit reconciled data. Returns 201 and dataset_id |
| GET /imports | Paginated accepted, rejected and duplicate attempts. Preview and transport errors do not create audit events |
| DELETE /datasets/{id} | Requires confirm_digest matching the selected dataset. Removes its business records in one transaction and retains the audit entry without the dataset link. Returns 204 |

### Upload format

Use multipart/form-data with repeated files fields. Submit all ten CSVs in one request, or one XLSX with ten named worksheets. Table names are the exact lowercase [data dictionary](DATA_DICTIONARY.md) names, for example order_items.csv or the order_items tab. Use headers even for tables with no records. Preview can inspect a subset and lists missing tables. A single unrelated sales spreadsheet does not contain the event relationships required for acceptance.

Use UTF-8 comma-delimited CSV or plain XLSX. Supply positive integer IDs, decimal amounts without currency symbols or separators (up to two decimal places), and ISO timestamps as text with offsets such as 2025-10-01T09:30:00+05:30. Keep postal codes as text. Accepted dates span 1900–2100 IST. The latest event becomes the uploaded snapshot cutoff. The upload-v1 marker uses seed 0 as a placeholder for the existing required seed column. Uploaded provenance is declared by the user.

Optional mapping is a JSON string whose keys are tables and whose entries map source headers to target fields. Unmapped columns retain their names. Unknown, duplicate or missing fields block import.

```json
{"orders":{"Sale ID":"order_id","Placed":"ordered_at"}}
```

Send the same files and mapping for preview and commit. Commit also requires name (1–100 characters) and synthetic (true or false). In PowerShell 7, preview an exported workbook saved as sample.xlsx with the following command.

```powershell
$form = @{files = Get-Item ./sample.xlsx}
$preview = Invoke-RestMethod "$api/datasets/preview" -Method Post -Form $form
$preview.errors
$preview.tables.orders
```

For each table the preview includes original headers, expected names, five sample rows, missing counts and total row count. Cell errors identify the field and spreadsheet row. Structural and relationship checks stop on the first blocking problem, naming the table, record or order. The full upload is rejected on any error. Accepted uploads must match the SQL overview against the independent reference arithmetic before commit.

### Limits and errors

Use an explicit Content-Length. Files combined may occupy 12 MiB plus 64 KiB for the multipart envelope. The reader limits workbooks to 128 archive entries and 64 MiB expanded content, 150,000 total data rows, 24 columns and 256 characters per cell. Avoid macros, formulas, embedded files, external links and error cells. Text beginning with an Excel formula prefix is rejected. Very large or complex spreadsheets should be converted to the documented CSV format.

A preview normally returns 200 even when valid is false. Commits return 422 for invalid records and 409 for duplicates. Invalid parameters return 422, unknown datasets or tables 404, digest mismatch 409, missing Content-Length 411, oversized payloads 413 and unavailable database 503. Application responses include X-Request-ID for local troubleshooting. No raw upload is retained by the application.

## Management reports

Use GET /api/v1/datasets/{dataset_id}/reports with the same filters as the overview. The JSON data includes the baseline, source, findings, customer summary, segments, product and state results, months and methods. Empty selections return just the baseline in data. Append one suffix to download an attachment.

| Suffix | Contents |
| --- | --- |
| /pdf | Three-page management review with rounded INR and rates |
| /csv | UTF-8 section, record, field, value rows. Group by section and record before pivoting field names. Rates use percentage points. |
| /xlsx | Nine sheets with numeric measures and fractional rates formatted as percentages |
| /zip | Seven Power BI CSV tables, [import guide](POWER_BI_GUIDE.md) and DAX measures |

Downloads return 422 for empty selections or unsupported formats. Files are produced in memory with no-store caching. Filenames include the source and first twelve digest characters. Different filters on the same dataset share a filename. Check the embedded scope and save comparisons under distinct names. Use CSV or XLSX for full labels where PDF space or font coverage is limited.
