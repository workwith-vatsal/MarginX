# MarginX test guide

## End-to-end demonstration

Follow the [setup](../README.md) through starting both servers. From the repository root run `.\.venv\Scripts\python.exe backend/verify_demo.py`. It needs the original generated CSV directory and corresponding synthetic snapshot. The script uses httpx through the Vite proxy on 5173 and exits with an error on any mismatch. It reads the files independently of the application modules.

The check covers 30 metrics in each of the overview, report preview, leakage and simulator responses. It checks flagged costs, unchanged and ₹80 freight estimates, duplicate scenario rejection, every CSV baseline field and net sales, gross profit and contribution across PDF, workbook and both Power BI facts. It keeps downloaded bytes in memory. It does not modify the database.

At Milestone 8, expect 87 pytest cases with both database URLs configured, 24 isolated UI cases and three local API integration cases. Run all commands in the README. A skipped database suite is an incomplete run. The manual [walkthrough](PORTFOLIO.md) complements the automated checks.

## Administrator recovery

Run `python -m pytest tests/test_hosted.py -q` from the backend with the dedicated local PostgreSQL test database configured. The suite enrolls disposable administrators. It verifies session ownership, same-origin checks, password and fresh authenticator verification, throttling, cancellation, expiry, competing previews, activation, database failure handling and recovery with the new codes. No real administrator credentials are needed.

Run `npm.cmd test` from the frontend for the hosted Settings flow, error states, preview removal and exclusion of the controls from guest and local views. The UI suite uses simulated responses. The separate live API suite checks the local dashboard calculations. Neither suite rotates production codes.

## React application

The decision tests cover unsupported controls, invalid shipping amounts and duplicate plan names. The second live integration test opens all three leakage views, compares the unchanged sample with ₹80 shipping and checks that Reset clears estimates.

From frontend after npm ci, run npm.cmd test for the isolated Vitest and React Testing Library suite. Run npm.cmd run build to generate the local production assets in frontend/dist. The generated files require an API proxy and browser history fallback. No static host or deployment is required for development.

For npm.cmd run test:live, start the database-backed API at 127.0.0.1 port 8000 and load the original seed 42 sample. The test locates it by digest on the first 250 catalog entries. It renders App with a memory router, performs independent read-only HTTP requests, compares 16 overview values, filters to Pulse earbuds, repeats the 16 checks and verifies seven customer values. Amounts and percentages are compared at displayed precision. Counts are integers. This suite uses jsdom and does not measure chart geometry.

For a browser check, inspect the overview at desktop and phone sizes. Verify the chart axes, cost labels, sidebar or drawer, filter application and reset, and scrollable tables. Confirm that clearing the product selection restores the entire dataset. Use only disposable data for deletion tests.

## Python and PostgreSQL

Run `python -m pytest tests/test_decisions.py -q` with the test database configured for raw expense reconciliation, baseline identity, cost adjustments, a hand-calculated four-order scenario, empty and filtered scopes, and decision API checks. The complete suite includes these tests.

Use the [local setup](../README.md) from PowerShell. Run commands from backend with the virtual environment Python and the two database URLs loaded.

| Command after the Python executable | Coverage |
| --- | --- |
| -m pip check | Installed package compatibility |
| -m pytest -q | Health, independent financial fixture, partial returns, allocation, validation, deterministic full generation, database constraints and rollback |
| -m pytest tests/test_api.py -q | Compare HTTP JSON to the Python engine and exercise multipart import, validation, exports, pagination, history and confirmed deletion |
| -m alembic current | Development schema revision |
| -m alembic check | Compare schema to model |
| -m app.datasets.verify | Compare PostgreSQL and CSV to a new seeded run, then validate and reconcile database rows |
| -m app.analytics.verify | Compare every order, cost allocation and product to the independent snapshot reference, then check grouped and filtered results |

The PostgreSQL test skips when TEST_DATABASE_URL is absent. It requires a different database named marginx_test on 127.0.0.1. It creates a random schema, upgrades, downgrades and re-upgrades there. An injected check constraint rejects a second load after inserts begin. The test verifies that the previous snapshot survives, then removes its own schema. Never point the tests at production.

The full generator test fixes a digest. Review any intentional generator changes, bump the generator version and independently verify the replacement digest before updating the assertion. Use Python 3.11 for identical seeded output. Verification compares typed values for PostgreSQL and exact text fields for CSV.

The analytics and API tests share an isolated session schema with the full synthetic sample and a second overlapping dataset. They check dataset isolation, filtered totals, missing freight, ratios, time comparisons, product rankings, cohorts and empty selections. The API tests override the database dependency with this test engine. They deliberately force a financial mismatch during upload and verify rollback. No development dataset is deleted. Set both database URLs for a complete test run. Alembic check covers table metadata. The migration round trip and analytics tests exercise the views directly.

## Report reconciliation

With both database URLs set, run `& $python -m pytest -q tests/test_reports.py` from backend. The suite reads the response bytes using pypdf, openpyxl, csv and zipfile. It verifies the baseline, grouped totals, filtered exports, fact grains, selected dimension keys, empty selections and invalid formats.

From frontend run `npm.cmd test`, `npm.cmd run test:live` with the seeded API running, and `npm.cmd run build`. The live Reports test compares rendered KPIs to the overview and checks the PDF blob type and filename with a simulated download click.

For manual acceptance open Reports with the full synthetic snapshot. Inspect all PDF pages and the workbook Scope and Findings sheets. Confirm INR 519,258.87 in flagged costs across 8,704 orders and INR 4,982,802.66 contribution. Filter to product 1 and check contribution of INR 322,794.52. Follow the [Desktop acceptance steps](POWER_BI_GUIDE.md) to test DAX inside Power BI. Python checks cover the underlying tables and arithmetic only.
