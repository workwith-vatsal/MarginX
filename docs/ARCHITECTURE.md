# Technical architecture

## Deployment and boundaries

Use a single FastAPI process with feature modules and one local PostgreSQL database. This keeps imports transactional and lets API responses, reports and simulations share one financial model. A long report may occupy a worker. Measure request times before adding a queue. Bind locally while authentication is deferred.

| Path | Responsibility |
| --- | --- |
| frontend/src/api | Fetch JSON and files, cancel stale requests, normalize API errors |
| frontend/src/components | Shared filters, accessible KPI cards, tables and charts |
| frontend/src/features | React Router screens for overview, leakage, sales, products, customers, regions, simulation, reports, datasets and settings |
| frontend/tests | Vitest and React Testing Library integration checks |
| backend/app/main.py | FastAPI composition and process health |
| backend/app/api | Versioned HTTP routes, Pydantic contracts and request validation |
| backend/app/db | SQLAlchemy models, session scope and SQL projections |
| backend/migrations | Alembic schema revisions |
| backend/app/datasets | Seeded generator, file mapping, validation and atomic loads |
| backend/app/analytics | Decimal calculations and simulations, pandas cohorts and NumPy buyer counts |
| backend/app/reporting | Management PDF, CSV, XLSX and Power BI ZIP using shared query results |
| backend/tests | Unit, PostgreSQL integration and API tests |
| data | Ignored local samples and exports |
| powerbi | DAX measures packaged with the [Desktop guide](POWER_BI_GUIDE.md) |
| docs | Design decisions and operating guides |

The React client uses JavaScript, Vite, Tailwind, Lucide and Recharts. Vite proxies API requests to FastAPI. The server computes financial results. React formats amounts in INR and derives change badges from adjacent observed months.

## Data flow

1. Generate or preview a CSV/XLSX file. Enforce byte, expanded workbook, row and column limits. Check content and extension, reject macros and formulas, and never evaluate uploaded code.
2. Map columns to typed staging records. Cell errors identify the row and field. Structural validation stops on the first blocking issue. Commit validated records together.
3. Build order and line projections in SQL. Reconcile their totals against independent decimal arithmetic before making an uploaded dataset available. Each analytical request reads a snapshot into memory before applying filters. Pagination limits response size. It does not reduce the initial snapshot read.
4. Require a dataset ID for analytical requests. Validate inclusive local order dates, region, status and product filters once. Apply product filters to allocated lines and count distinct matching orders. Return currency, scope, provenance, definition version and denominator counts with results. Paginate details with a stable ID tie breaker.
5. Send the same filtered baseline to reports and simulations. Label synthetic data and estimates in every output. Simulations never mutate transactions. Escape spreadsheet formula prefixes in exported text fields.

[Routes under /api/v1](API.md) cover datasets, overview, products, customers, regions, leakage, scenarios and reports. The API returns 422 for validation errors, 404 for unknown resources and 409 for duplicate imports. The middleware logs request ID, method and status. The browser caches up to 48 analytical responses and clears them on refresh.
