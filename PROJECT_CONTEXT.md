# MarginX project context

## 2026-12-17 · Milestone 0

The original directory contained zero entries including hidden files. Initialized a local Git repository on main. No commit or remote. No database objects, credentials, business records or frontend application were created. No packages were installed.

**Environment** — Windows PowerShell, Python 3.11.9 via python, pip 26.2.1, Node.js 24.13.1, npm 11.8.0, Git 2.55.0.windows.3 and PostgreSQL 17.11 client. The py launcher found no registered interpreter. Use python directly. PostgreSQL tools are under C:\Program Files\PostgreSQL\17\bin and were absent from PATH.

The existing interpreter imported FastAPI, Pydantic, SQLAlchemy, Alembic, pandas, NumPy, psycopg2, pytest, Uvicorn and HTTPX. pip also listed openpyxl and ReportLab. Global npm packages include create-vite. Project frontend dependencies remain uninstalled.

**Files** — README.md, PROJECT_CONTEXT.md, .env.example, .gitignore, docs/{ARCHITECTURE,DATABASE_SCHEMA,BUSINESS_METRICS,ROADMAP}.md, backend/requirements.txt, backend/requirements-dev.txt, backend/app/{__init__,main}.py and backend/tests/test_health.py. Empty module directories listed in the architecture use .gitkeep files, including data and powerbi.

**Verification** — From backend, python -m pytest -q ran one HTTP liveness test using the existing interpreter. One passed, zero failed. Git ignore checks matched .env, data/orders.csv and frontend/node_modules/example. A fresh dependency install, database login, migrations, financial tests and UI tests remain unverified.

**Environment issues** — Sandbox service inspection was denied and the initial localhost probe returned no response. A host check confirmed postgresql-x64-17 running and pg_isready accepting connections at 127.0.0.1 port 5432. Git initialization initially lacked sandbox write access to .git and succeeded on retry with host permission.

**Decision** — Keep a modular FastAPI backend with PostgreSQL and a separate JavaScript client. Use order and line projections with reconciled allocations. See docs/ROADMAP.md for the delivery sequence. Await explicit approval before Milestone 1.

## 2026-12-17 · Milestone 1 completed

**Scope** — Python 3.11 virtual environment, independent local PostgreSQL cluster on 127.0.0.1 port 55432, marginx_dev and marginx_test, SQLAlchemy Core schema, Alembic revision 001, deterministic generator, validation, transactional persistence, CSV sample and reference arithmetic. The pre-existing service on 5432 was left alone. Local owner credentials were generated in the ignored .env. Use README.md for startup.

**Changed files** — README.md, PROJECT_CONTEXT.md, .env.example, backend/requirements.txt, docs/DATABASE_SCHEMA.md and docs/BUSINESS_METRICS.md. Added docs/DATA_DICTIONARY.md, docs/TESTING.md, backend/{local_db.py,env.ps1,alembic.ini}, backend/app/db/schema_v1.py, backend/migrations/{env.py,script.py.mako,versions/001_snapshot.py}, backend/app/datasets/{sample,validate,load,reconcile,verify}.py and backend/tests/{test_database,test_finance,test_snapshot}.py. Generated .venv, .env, data/postgres and data/synthetic-2025 locally. No credentials or generated data were staged.

**Synthetic results** — Seed 42, version 1.0, January–December 2025. SHA-256 dfe8528372be36359da67d11d502426519f28a8383580e698e1c256abee2b014. Verified 6,194 customers, 10 locations, 10 products, 12,000 orders, 15,975 lines, 11,938 payments, 13,750 shipment movements, 10,500 discounts, 1,387 return lines and 1,387 refund lines. These are fictional records. Reference net sales INR 19,874,152.00, COGS INR 13,069,138.25, gross profit INR 6,805,013.75 and contribution INR 4,982,802.66. These totals are acceptance checks for future SQL comparisons.

**Checks executed** — pip check passed. Alembic current returned 001 head and check found no pending changes. Full pytest run passed 30 tests in 7.29 seconds with no failures or skips. One upstream Starlette warning concerns the deprecated AnyIO BlockingPortal alias. The database test used an isolated disposable schema for upgrade, downgrade, re-upgrade, duplicate prevention, transaction rollback and constraint tests. The four-order fixture reconciled to INR 130 contribution. Two full generations matched the pinned digest. app.datasets.verify independently regenerated and matched all business fields in PostgreSQL and all ten CSV files. Git ignored local secrets, database, sample and virtual environment. Nine local documentation links resolved.

**Setup failures resolved** — Sandbox DNS prevented the first pip install. Retried with host access. Windows initdb rejected stdin as a password file. The helper now uses an automatically removed temporary file. No tests failed.

**Limitations and next step** — Current validation is specific to the synthetic contract, with one promotion and one refund per line. The sample uses illustrative tax rates and simplified settlement. It is not a public dataset or a general upload facility. The local cluster is for development only. The only API remains /health. Wait for approval before Milestone 2, then build SQL projections and compare aggregate and filtered totals with the reference calculations.

## 2026-12-17 · Milestone 2 completed

**Implementation** — Applied Alembic revision 002 to marginx_dev after testing the migration in a disposable schema. Added read-only PostgreSQL line_facts and order_facts with dataset-scoped joins, coverage checks and exact allocation by largest remainder. Python Snapshot and Filters provide financial summaries, monthly and quarterly changes, SKU, category, geographic and customer comparisons, promotions, returns, delivery failures, observed cohorts and a contribution LTV assumption.

**Files** — Added backend/migrations/versions/002_facts.py and 002_facts.sql, backend/app/analytics/{engine,metrics,customers,verify}.py, backend/tests/test_analytics.py and docs/ANALYTICS_METHODOLOGY.md. Updated README.md, docs/DATABASE_SCHEMA.md, docs/TESTING.md and PROJECT_CONTEXT.md.

**Reconciliation** — The synthetic 2025 digest remains unchanged. All 16 Milestone 1 reference fields matched exactly across the full sample and the Maharashtra, returned, failed COD and Q4 subsets. Verified every order's core financial values, every line's three cost allocations, every product's order, delivery and return counts, sales and contribution, plus monetary totals across 12 grouping and time breakdowns. Net INR 19,874,152.00 and contribution INR 4,982,802.66 at 25.07% margin. Returned orders 1,348 of 10,590 delivered. Failed COD 822 of 5,135 attempted with INR 149,408 incurred costs. The 5,840 buyers included 3,063 repeat buyers. All are generated examples.

**Tests executed** — Migration test passed before upgrade. Alembic current showed 002 head. pip check, alembic check, app.datasets.verify and app.analytics.verify passed. Both full pytest runs passed 37 tests. Final run took 25.97 seconds with zero failures or skips and one pre-existing Starlette/AnyIO deprecation warning. No test failures during Milestone 2.

**Limitations and next step** — Analysis loads one validated dataset into memory. Benchmark larger datasets before expanding scale. Dates follow order placement in IST. Customer history is limited to the snapshot, LTV is an illustrative fixed-window estimate and promotions show association only. See docs/ANALYTICS_METHODOLOGY.md. No analytics API or uploads implemented. Wait for explicit approval before Milestone 3, then expose the tested services through FastAPI and implement dataset management.

## 2026-12-17 · Milestone 3 completed

**Implementation** — FastAPI 0.3.0 application release on the existing framework, API prefix /api/v1. Added 16 versioned operations for analytics, schema discovery, dataset lifecycle, history and export, plus the existing /health. SQLAlchemy Core connections are created lazily. The API uses revision 002 without a schema change. All analytics share the Milestone 2 engine. Decimal amounts and rates are JSON strings, missing denominators are null, and pages default to 50 items (maximum 250).

**Imports** — Accept ten named CSV tables in one submission or a plain workbook with the same sheets. Preview partial inputs, map source headers, report sample records, missing cells, duplicate IDs and validation errors. Require explicit synthetic provenance for uploads. Normalize typed values, validate relationships, verify SQL totals against independent reference calculations before commit and retain import history after confirmed deletion. Inputs use ISO timestamps with offsets, 1900–2100 IST, with latest event as cutoff. Read docs/API.md for format and limits.

**Files** — Added backend/app/api/{analytics,common,datasets}.py, backend/app/db/connection.py, backend/app/datasets/{exchange,files}.py, backend/tests/{conftest,test_api}.py and docs/API.md. Updated backend/app/main.py, backend/app/analytics/engine.py, backend/app/datasets/{load,validate}.py, backend/requirements.txt, backend/tests/test_analytics.py, README.md, docs/TESTING.md and PROJECT_CONTEXT.md. Added python-multipart, openpyxl and defusedxml in the project virtual environment.

**Verification** — Final python -m pytest -q passed all 62 tests in 53.88 seconds, zero failures or skips. Two Starlette warnings concern the legacy multipart import and AnyIO BlockingPortal alias. The 25 API cases cover the overview, monthly and quarterly sales, product, category, state, city, six breakdowns, customer measures and sample page, all 78 cohort cells, combined filters, validation, duplicate handling, CSV and XLSX round trips, pagination, audit, rollback and deletion in an isolated test schema. Every overview field matched Milestone 2, including 12,000 orders, net INR 19,874,152.00, contribution INR 4,982,802.66 and margin 25.07177493661113188628123605%. Both complete 12,000-order CSV and workbook previews correctly detected duplicates. A temporary local Uvicorn server verified /health, OpenAPI, catalog and overview via HTTP, then stopped. Development still has its original single snapshot. pip check, alembic current (002 head), alembic check, app.datasets.verify and app.analytics.verify passed.

**Resolved issues** — Dependency installation initially hit sandbox DNS failure and succeeded with approved host access. The first API run had 19 passes and one failure because pandas returned a NumPy integer product ID. Normalized grouping labels to Python integers and added a regression check. The first full suite had 56 passes and one failure from a missing Snapshot import after sharing fixtures. Restored the import and added five validation cases before the final successful run.

**Limits and handoff** — Intended for local loopback use without authentication. The API loads an entire validated snapshot for each analytical request. Imports use the current ten-table contract, not arbitrary flat sales data. Full cross-record validation stops on the first blocking inconsistency. Uploads are capped at 12 MiB combined and 150,000 data rows. No frontend work started. Wait for explicit approval before Milestone 4. Next integrate React with the documented routes and verify displayed KPI values against the exact decimal strings.

## 2026-12-17 · Milestone 4 completed

**Implementation** — Local React JavaScript application using Vite, Tailwind CSS, React Router, Recharts, Lucide and locally bundled Inter. Implemented the executive overview, sales, product, regional and customer analyses, data management and settings. Shared date, product, category, geography, status and payment filters feed the existing v1 API. Overview cards show selection totals, plus labelled comparisons of the final two adjacent observed months when available. The client caches recent results in memory, aborts stale requests and stores only the selected dataset ID and currency precision preference in localStorage. Refresh after changes made outside the UI. No API or schema changes.

**Files** — Added frontend/{package.json,package-lock.json,index.html,vite.config.js}, frontend/src/{main.jsx,App.jsx,styles.css,format.js}, frontend/src/api/client.js, frontend/src/components/{Filters,UI}.jsx, frontend/src/features/{Overview,Analysis,Data}.jsx and frontend/tests/{setup.js,ui.test.jsx,live.test.jsx}. Updated README.md, docs/TESTING.md and PROJECT_CONTEXT.md. Dependencies and build outputs are ignored by Git.

**Checks executed** — 62 backend pytest tests passed in 47.53 seconds, zero failed or skipped, with two existing Starlette multipart and AnyIO warnings. Nine isolated frontend tests and one live integration test passed on both runs. The final Vite production build passed, with the largest minified chunk 464.38 kB after splitting React and chart code. Verified 39 rendered KPI comparisons against independent API requests at display precision. All 16 overview values matched for both the full sample and Pulse earbuds, plus seven customer metrics. Full sample net INR 19,874,152.00, contribution INR 4,982,802.66, margin 25.07% and 12,000 orders. Filtered net INR 8,165,732.40, contribution INR 322,794.52, margin 3.95% and 3,356 orders. All figures are synthetic.

**Browser checks** — Reviewed desktop 1440 × 900 and mobile 390 × 844 layouts, applied and cleared a SKU filter, confirmed the regional table, dataset counts and export controls, and restored Overview. Removed an unintended Tailwind ring around the chart and condensed mobile export controls. The local app and API were left running on 127.0.0.1 ports 5173 and 8000 for review.

**Resolved issues and limits** — Sandbox DNS blocked initial npm downloads. Host retries succeeded. The first Vite build failed on an unavailable Inter CSS subpath. Switched to the package entry. The next build warned about one large bundle. Lazy loading the chart module and splitting vendor code resolved the warning. No failed test assertions. Browser upload and destructive deletion were not performed on the development dataset. UI preview/mapping and cancellation were tested with mocks, and the backend suite exercised import and deletion in isolation. Wide tables use horizontal scrolling. The API still loads whole snapshots per analytical request.

**Next step** — Await explicit approval for Milestone 5. Profit Leakage and Decision Simulator remain visibly locked for that milestone. Reports is reserved for Milestone 6. No decision engine, scenario simulation or management report generation was added.

## 2026-12-17 · Milestone 5 completed

**Implementation** — Profit Leakage and Decision Simulator now use the selected dataset and dashboard filters. Ten diagnostics separate five non-overlapping observed cost components from two opportunity estimates and three overlapping contribution comparisons. GET leakage, GET scenarios and read-only POST scenarios share the existing dataset routes. No database migration or snapshot mutation. Six controls support up to four named temporary plans. See docs/DECISION_INTELLIGENCE.md for thresholds and assumptions.

**Files** — Added backend/app/analytics/{leakage,scenarios}.py, backend/tests/test_decisions.py, frontend/src/features/{Leakage,Simulator}.jsx, frontend/src/decisions.css and docs/DECISION_INTELLIGENCE.md. Updated backend/app/analytics/engine.py, backend/app/api/analytics.py, frontend/src/App.jsx, frontend/tests/{ui,live}.test.jsx, README.md, docs/API.md, docs/TESTING.md and PROJECT_CONTEXT.md.

**Reconciliation** — The original 12,000-order synthetic snapshot retained INR 19,874,152.00 net sales and INR 4,982,802.66 contribution. Observed costs flagged across 8,704 distinct orders total INR 519,258.87. Components are unrecovered returned inventory 154,918.25, failed COD 149,408.00, freight excess 142,894.00, fee excess 55,862.62 and fulfilment excess 16,176.00. All five amounts were independently checked against raw records. They are already reflected in contribution. No savings are guaranteed. The unchanged scenario matched baseline exactly. Replacing shipping with INR 80 × 11,496 dispatches gave INR 919,680 freight and INR 5,149,850.66 contribution, up INR 167,048.00 or 3.35%. A separate four-order example checked combined changes across all six inputs.

**Checks executed** — Five targeted decision tests passed. Full backend suite 67 passed, zero failures or skips, two existing Starlette multipart and AnyIO warnings. app.analytics.verify passed. Frontend 10 isolated tests and 2 live integration tests passed after correction. Production build succeeded. Browser checks included a mobile expanded return finding and a desktop two-plan comparison. Local servers remain on ports 5173 and 8000. A comparison was left open for review.

**Resolved issues** — An initial development query encountered ambiguous product_id after adding item cost. The join now includes product_id. The first live frontend run had one pass and one failure because the same gap appeared in both the issue heading and group detail. The test now targets the heading. A browser navigation check timed out during a viewport change and passed once the viewport was stable.

**Limits and next step** — Review thresholds are illustrative. Outcomes use average observed baskets and fixed demand, with no causal or predictive validation. Unsupported changes are disabled for sparse or status-filtered data. Plans are temporary and clear when leaving the screen or applying filters. Wait for explicit approval before Milestone 6, reporting and Power BI preparation. Reports remains locked.

## 2026-12-17 · Milestone 6 · Reporting and Power BI preparation

**Delivered** — Reports is available at /reports. The read-only API previews the selected historical snapshot and generates a three-page management PDF, analytical CSV, nine-sheet Excel workbook and Power BI ZIP. These share the existing revision 002 analytics and filters. The ZIP contains two facts, five dimensions, DAX definitions and a Desktop guide covering relationships, report requirements, refresh and acceptance. The analytical views supply the export tables on demand to avoid storing duplicate financial data. No database migration was required.

**Added files** — backend/app/api/reports.py, backend/app/reporting/{model,pdf,tabular,powerbi}.py, backend/tests/test_reports.py, frontend/src/features/Reports.jsx, frontend/src/reports.css, docs/POWER_BI_GUIDE.md and powerbi/Measures.dax.

**Modified files** — backend/app/main.py, backend/requirements.txt, backend/requirements-dev.txt, backend/local_db.py, frontend/src/App.jsx, frontend/tests/{ui,live}.test.jsx, README.md, docs/{API,DATABASE_SCHEMA,TESTING}.md and PROJECT_CONTEXT.md. Generated samples under ignored data/reports are MarginX-Synthetic-Management-dfe8528372be.{pdf,csv,xlsx} and MarginX-Synthetic-PowerBI-dfe8528372be.zip.

**Results** — The seven targeted report cases passed. The complete backend suite passed 74 tests including those seven, with zero skips and two existing Starlette dependency warnings about python_multipart and AnyIO. Frontend passed 11 isolated and 3 live tests, including KPI parity and a PDF response with a simulated download click. Total 88 passed, zero remaining failures. Production build, pip check and Alembic check passed. Reviewed rendered PDF pages and workbook previews. Downloaded all four samples through Vite on 5173 with FastAPI on 8000.

**Reconciliation** — Full synthetic dataset dfe8528372be with 15,975 lines and 12,000 orders. Net sales INR 19,874,152.00, gross profit INR 6,805,013.75, contribution INR 4,982,802.66, margin 25.07%, AOV INR 1,876.69, return rate 12.73% and COD failure rate 16.01%. The management exports identify INR 519,258.87 already incurred across 8,704 distinct orders. Independent decimal arithmetic on the downloaded Power BI lines reproduced the baseline and matched the CSV for 10 products, 9 states, 12 months and 11 monthly sales growth comparisons. API tests also reconciled filtered facts and the Pulse earbuds PDF at INR 322,794.52 contribution.

**Issues resolved** — During verification an interrupted session left a stale PostgreSQL process file and a Windows log sharing issue. The local startup helper checks pg_ctl status and logs outside the cluster. PostgreSQL recovered and the full suite passed. The initial download script encountered a trailing-slash redirect and succeeded after following it. Render review caught a PDF table header overlap and a workbook heading that disappeared in narrow previews. Both were corrected and checked again.

**Limits and approval** — DAX arithmetic was cross-checked independently. Desktop execution and interactive relationships remain unverified. No PBIX was created or published. Reports exclude temporary scenario estimates. Long PDF labels may be shortened and characters outside Windows-1252 may be replaced. Use the UTF-8 CSV or workbook for source labels. Milestone 7, final QA and portfolio documentation, awaits explicit approval.

## 2026-12-17 · Milestone 7 · Final QA and portfolio documentation

**Status** — Approved and completed for the local synthetic-data portfolio. All seven implementation milestones and the foundation are complete. The app remains on loopback with Vite on 5173, FastAPI on 8000 and PostgreSQL on 55432. The original development dataset was retained. No schema migration, Git commit, external publication or real business data was introduced.

**Created** — backend/verify_demo.py independently recomputes the baseline from raw CSVs and checks live responses through Vite. docs/PORTFOLIO.md contains the business case, five-minute demo, screenshot checklist, interview questions and limitations. docs/product_review.sql ranks products by sales and contribution. The local source package is data/MarginX-Portfolio-M7.zip. It includes setup files, code, tests and documentation. Install dependencies and regenerate the sample following README.md.

**Modified** — backend/app/analytics/scenarios.py, backend/tests/test_decisions.py, backend/tests/test_reports.py, frontend/src/features/Simulator.jsx, frontend/tests/ui.test.jsx, README.md, docs/{API,ARCHITECTURE,DATABASE_SCHEMA,ROADMAP,TESTING}.md and PROJECT_CONTEXT.md.

**Defects and regression** — The initial 74 backend, 11 isolated UI and 3 live tests passed. A new targeted UI test then failed because adding a scenario after renaming the first plan to “ plan 2 ” generated a conflicting Plan 2. A direct model check also accepted two names differing only by surrounding spaces and case. Automatic numbering now picks Plan 3 and API validation rejects ambiguous comparisons with 422. The new UI case and extended API case passed. Added a failed-COD-only export case confirming negative INR 149,408 contribution, 100% COD failure, and unavailable AOV and margin.

**Final checks** — Installed requirements-dev.txt in a fresh Python 3.11 environment and ran npm ci on an isolated frontend copy under ignored data/qa7. Both dependency installs passed. pip check passed in both environments. Alembic reported 002 at head and no pending model changes. app.datasets.verify and app.analytics.verify passed on the original digest dfe8528372be36359da67d11d502426519f28a8383580e698e1c256abee2b014. Pytest in the fresh environment with disposable schemas passed 75 cases, zero skipped, with two upstream Starlette warnings about multipart and AnyIO. In the final frontend tree npm test passed 12, npm run test:live passed 3, and npm run build succeeded. Total 90 distinct automated tests passed with zero unresolved failures. Repeated runs and standalone scripts are excluded from that count.

**Reconciliation** — The independent demo script matched all 30 overview fields on each of four endpoints, verified both leakage totals, unchanged and ₹80 shipping plans, duplicate rejection, CSV totals and headline values in the PDF, workbook and both ZIP facts. Gross sales INR 23,775,069.00 less discounts 2,156,081.45 and refunds 1,744,835.55 produced net sales 19,874,152.00. Net COGS 13,069,138.25 left gross profit 6,805,013.75. Freight 1,086,728.00, fulfilment 302,952.00 and fees 432,531.09 left contribution 4,982,802.66 and margin 25.07%. Returns were 1,348 of 10,590 deliveries and failed COD was 822 of 5,135 attempts. Flagged costs of 519,258.87 across 8,704 orders were already included. No baseline adjustment was needed.

**Walkthrough** — Browser checks confirmed the Reports summary, automatic plan numbering, an unchanged comparison and projected contribution INR 5,149,850.66 at ₹80 freight, up INR 167,048.00 or 3.35%. Returned to the unfiltered Overview. The portfolio query ran on all ten products and verified that Pulse earbuds rank first by sales and eighth by contribution. The documentation check covered 13 Markdown files and 45 relative links.

**Remaining scope** — The clean dependency checks used this Windows host and existing PostgreSQL installation. No production deployment, load test or Power BI Desktop execution was performed. The sample and policy estimates remain illustrative. The requested screenshot checklist is in the portfolio guide. Optional follow-up is Desktop validation and a review of costs and assumptions against licensed real-world data before any business use.

## 2026-12-17 · Approved follow-up · Power BI Desktop

**Delivered** — Created powerbi/MarginX.pbix in Power BI Desktop (Microsoft Store package 2.161.851.0 x64). The file contains Executive overview, Product economics and Regional operations with 40 visual containers including labels and slicers. Its seven embedded tables contain the original unfiltered synthetic India 2025 snapshot, including 15,975 lines and 12,000 orders. The model uses nine active, single-direction many-to-one relationships from fact keys to unique dimension keys, with filtering from dimensions to facts. No external database connection is needed to view it.

**Files** — Added powerbi/{build_desktop.py,query_desktop.ps1,verify_desktop.py,MarginX.pbix}. Updated powerbi/Measures.dax, docs/{POWER_BI_GUIDE,PORTFOLIO,ROADMAP}.md, README.md and PROJECT_CONTEXT.md. Generated project under data/PowerBI/Final, with Desktop query extracts and parity.csv under data/PowerBI/checks. The earlier M7 archive and M6 ZIP predate this follow-up. Rebuilds use the current repository DAX. The standalone PBIX is 1,605,980 bytes with SHA-256 90FAC263E58D5CE246BBB58622BF76B6B25F003B00111006935E1FFA785DB465.

**Issues resolved** — Desktop rejected the first project schema URI and a missing layoutOptimization property. The generator now writes both correctly. An initial banner refresh reported cyclic evaluation. Home → Refresh successfully loaded the embedded tables, including on the final build. The query harness initially parsed a VAR as a measure and tried to enforce inferred constraints on metadata. It now excludes VAR and reads rows directly. Delivered orders and COD attempts now return zero for no matches. Failed COD cost also uses zero when absent. Undefined ratios remain blank. AOV uses double precision for division to avoid truncating the calculation to currency precision.

**Verification** — Ran actual DAX over Desktop ADOMD before saving and again after closing and reopening the saved PBIX in a fresh process without refreshing. Each run matched all 23 stored expressions to source and passed 736 comparisons (23 × overall, 12 months, 10 products and 9 states), eight failed-COD checks and the nine relationship checks. The reference was the independently reconciled management CSV. Totals and counts matched exactly. Absolute tolerances were 1e-12 for fractional rates and 1e-8 INR for AOV. December monthly revenue growth was −38.28%. January and multi-month growth were blank as intended. The file integrity check passed. The report export regression suite passed eight tests with two existing Starlette deprecation warnings. No unresolved check failures.

**Results** — Net sales INR 19,874,152.00, gross profit 6,805,013.75, contribution 4,982,802.66, margin 25.07%, AOV 1,876.69, returns 12.73%, COD failures 16.01% and failed COD cost 149,408.00. Selecting Maharashtra in the reopened report produced net sales INR 4,229,456.15 and contribution 1,124,210.39 across 2,438 orders. Cleared the selection and confirmed full totals returned.

**Limits and approval** — Refresh reloads the same embedded sample. New snapshots require a rebuild or the documented separate CSV workflow. The PBIX remains Git-ignored. No GitHub or Power BI service publication was performed. Wait for explicit approval before GitHub publication.

## 2026-12-17 · Approved GitHub publication

**Repository** — [workwith-vatsal/MarginX](https://github.com/workwith-vatsal/MarginX) is the public source repository. The initial release on main includes the application, migrations, seed generator, tests, analytical SQL, portfolio documentation, Power BI project generator, DAX and verification tools. The README includes the clone command, local setup, the product and freight examples and instructions for rebuilding the Desktop report. This release covers source publication only. The application and Power BI service are not hosted.

**Publication checks** — Reviewed the 99-file initial Git index, including file types, environment templates, dependency sources, credential patterns, personal paths and long values. Reviewed matches were code that generates or passes local connection settings, documentation, integrity hashes and generated sample filenames. No actual credentials or sensitive files were identified. The tracked .env.example has empty values. The commit uses a GitHub no-reply identity. Verified that documentation links point to included files.

**Exclusions** — The populated .env, local PostgreSQL cluster, generated records, exports, archives, PBIX, Power BI workspace, logs, build output and installed dependencies stay local. Added ignore patterns for local configuration, data exports and certificates. The repository contains data/.gitkeep so the database helper has a parent folder on a fresh checkout. The earlier local source archive predates the Power BI follow-up. Use this repository for the current source.

## 2026-12-18 · README screenshots

**Scope** — Captured the running MarginX application and the saved Power BI Desktop report using the unfiltered Synthetic India 2025 sample. Added six screenshots in docs/screenshots and embedded them in README.md with relative paths and descriptive alt text. The overview and product rankings are visible inline. Expandable sections show the failed COD investigation, freight comparison and regional report.

**Evidence** — The app and Power BI executive views both show 12,000 orders, INR 4,982,802.66 contribution and 25.07% margin. The app capture compares projected increases of INR 52,088 and INR 167,048 at INR 90 and INR 80 per dispatch. The three Power BI images contain only the report canvas. The running app and Desktop were returned to their overview pages.

**Publication boundary** — Reviewed the six image areas for personal information, account controls, file paths and unrelated windows. Only the synthetic report views and documentation are included in this update. Full-window working captures, local data, credentials and the Power BI binary remain excluded. No application code or economic assumptions changed.

**Local file check** — The ignored PBIX has a modification time after the captures. Its SHA-256 differs from the earlier Desktop record. The archive passed its integrity check and retains all three page names and 40 visual containers. The cause of the file change was not established. The earlier DAX results apply to the previously verified file. This documentation update did not rerun the model queries.

## 2026-12-18 — PBIX checksum investigation and Desktop verification

**Outcome** — The current local `powerbi/MarginX.pbix` passed the data, DAX and rendering checks below. Verification used a hash-matched copy in `data/PowerBI/audit-20261218/`. The original was left unchanged.

| 17 Dec local save time | Bytes | SHA-256 |
| --- | ---: | --- |
| 22:45:22 | 1,605,980 | `90FAC263E58D5CE246BBB58622BF76B6B25F003B00111006935E1FFA785DB465` |
| 23:00:39 | 1,606,036 | `2F3DDA4B5387A629221E943045880F8B6B1A2472D61136AB104E5CF83C2451A7` |

**Likely cause** — Desktop appears to have saved the collapsed Filters pane after the screenshot session. Removing only that setting in memory reduced the compressed report JSON from 388 to 332 bytes, accounting for the 56-byte increase. All 53 archive entries passed CRC checks. The later timestamps cover 45 report JSON entries and SecurityBindings. DataModel retains its earlier timestamp and 1,567,313-byte size. Its current SHA-256 is `dd95d874a0dd1c14db58d2fefa54f1590c2fa88879d73e1d0f296e1b424cfe12`. No earlier binary or separate model hash was available to prove the precise changes or identify what triggered the save.

**Model and calculations** — All 34,555 rows across seven tables matched the synthetic Power BI export for dataset `dfe8528372be`, including duplicates, after normalizing dates and decimal representations. All nine active one-to-many relationships passed. All 23 expressions matched `Measures.dax`. Against the management export, 736 of 736 comparisons passed across the overall result, 12 months, 10 products and nine states. Eight failed-COD checks passed. All eight verification CSVs matched the previous run byte for byte. Local comparison details are in `data/PowerBI/audit-20261218/data/PowerBI/checks/parity.csv`.

**Dashboard** — Executive overview, Product economics and Regional operations rendered in Desktop without visual errors. Page order, default page and all 40 visual layouts and field bindings matched the generated report. The 11 slicers differed only in schema version and explicit active projection metadata. Verified totals include 12,000 orders, INR 19,874,152.00 net sales, INR 6,805,013.75 gross profit, INR 4,982,802.66 contribution profit, 25.07% contribution margin and INR 149,408.00 failed COD cost.

## 2026-12-18 — Private cloud deployment preparation

The Render Blueprint specifies one free web service with a single-owner login and an external Neon PostgreSQL URL. The hosted entry point serves the React build and API together, checks the origin for writes and leaves only the health check public. The development entry point remains loopback-only by convention and has no login. No cloud credentials belong in this repository.

Local validation passed 77 backend tests and 12 frontend tests. The production React build passed. An authenticated in-process check covered all ten routes, built assets, the synthetic overview and PDF export. Docker was unavailable locally. The cloud build, provider sign-in, database provisioning and live verification remain pending. Free plans have quotas and idle sleep. Continuous availability is not guaranteed.

## 2026-12-18 — Live deployment

Render marked commit `6977b34` live on its Free Docker service at [MarginX](https://marginx-fmc6.onrender.com/). Neon confirmed the Free plan in Singapore. HTTPS certificate validation passed. Anonymous GET requests returned 200 and `{"status":"ok"}` at `/health` and 401 at `/`, `/reports`, `/api/v1/datasets` and `/docs`. Chrome displayed the workspace sign-in prompt. The health endpoint checks process availability only. Live dashboard totals still require signed-in verification.

## 2026-12-18 — Authenticated deployment QA

**Financial reconciliation** — Compared the signed-in site's overview CSVs with independent decimal calculations from the ten source CSVs using `backend/verify_demo.py` and the matching order IDs for each filter. All 30 metrics matched for each of the full year, January and COD orders (90 checks). All 110 product amounts matched the reference FactLine export. Management CSV and Excel each matched 30 annual metrics, allowing 1e-8 for Excel numeric precision after converting percentage cells.

| Selection | Orders | Net sales (INR) | Contribution (INR) | Margin |
| --- | ---: | ---: | ---: | ---: |
| All 2025 | 12,000 | 19,874,152.00 | 4,982,802.66 | 25.07% |
| January | 838 | 1,382,383.30 | 356,943.29 | 25.82% |
| COD | 5,347 | 8,103,352.60 | 1,984,942.10 | 24.50% |

**Feature coverage** — Exercised all ten live pages. Checked date and payment filters, clearing filters, chart controls, six sales groupings, product sorting and categories, state and city tables, customer pagination, segments, buyer types, cohorts and a two-window LTV estimate. Verified settings, rounding, refresh and authenticated API documentation. Data Management checks covered preview pagination, accepted history and the import dialog. Import, duplicate rejection, rollback and deletion were tested against an isolated local database. No hosted records were added or deleted.

**Decisions** — Observed costs totalled INR 519,258.87 across 8,704 distinct orders. Checked the opportunities and margin gap views separately. Shipping at INR 80 and INR 90 for 11,496 dispatches increased modelled contribution by INR 167,048 and INR 52,088 respectively, matching baseline freight less the proposed cost. Removed the extra plan and reset the simulator. Restored the original currency precision and cleared filters.

**Reporting defects** — The original cloud build rendered the UTC cutoff one calendar day early in the PDF and failed to generate the Power BI ZIP. Commit `ba7ed86` converts report metadata to IST and includes the DAX source and setup guide in the Docker image. The PBIX remains excluded.

**Redeployment verified** — Render marked [ba7ed86](https://github.com/workwith-vatsal/MarginX/commit/ba7ed86) live. A fresh signed-in overview matched all 30 annual metrics. Downloaded all four reports again. After normalizing the deployment-specific dataset UUID, the 1,316 management CSV records, values across nine workbook sheets, extracted text on three PDF pages and 34,555 rows across seven Power BI tables matched the baseline. The PDF correctly shows 22 January 2026. The ZIP passed its integrity check and its DAX file and setup guide matched the deployed Git revision byte for byte.

**Local regression results** — 78 backend tests passed, including the new UTC cutoff case. Starlette emitted two dependency deprecation warnings. All 12 frontend unit tests and three frontend integration tests passed. The integration suite used the local API. The signed-in checks above used the hosted website. Large reports and uncached dashboard queries took several seconds on the free instance.

## 2026-12-18 — Security hardening

**Access model** — [Recruiter demo](https://marginx-fmc6.onrender.com/demo/) and [administrator workspace](https://marginx-fmc6.onrender.com/) share the existing Render Free service and Neon Free database. Guest access is public and read-only. The demo uses a separate API router and checks the exact seed-42 digest, generator version and synthetic flag. It permits sample reports and non-persistent scenarios. Imports, raw order tables, deletion and administrative API documentation are outside the demo. Public assets contain the compiled frontend. The administrator retains HTTP Basic authentication over HTTPS. No administrator credentials belong in Git.

**Traffic and browser controls** — Added a shared ten-failure rolling minute for administrator credentials, a separate 180-request rolling minute for the demo API, two concurrent guest computations and a 16 KiB guest scenario body limit. HTTP 429 carries a retry interval. The single-worker counters reset on restart. The shared login cooldown may temporarily affect the owner. Added HSTS, CSP, browser permissions, cross-origin resource and opener policies. The API documentation has a scoped CDN exception. See [access controls and recovery](docs/SECURITY.md).

**Dependency alerts** — Enabled GitHub Dependabot alerts. GitHub reported 43 alerts for the development PDF reader and six upload parser alerts in each of two manifests. Updated pypdf to 7.4.1 and python-multipart to 0.0.36. GitHub subsequently reported 55 fixed and zero open alerts. This is a point-in-time dependency check. No alerts were dismissed.

**Recovery** — The manual PostgreSQL utility uses a hidden connection prompt, a custom-format dump, SHA-256 verification and a transactional restore to a fresh database. A temporary local recovery drill reconciled 12,000 orders, INR 19,874,152.00 net sales and INR 4,982,802.66 contribution. Tests rejected a changed archive and a nonempty target. The hosted database was not copied or restored. Backups require operator action and protected storage.

**Regression tests** — 80 backend tests, 14 frontend tests and three local API integration tests passed. The hosted frontend build and pip dependency check passed. Two Starlette deprecation warnings remain. Login cooldown, sample isolation, filtered results and write restrictions were exercised locally with test data.

**Live verification** — Render marked [07e4987](https://github.com/workwith-vatsal/MarginX/commit/07e4987) live on the existing Free service. A signed-out browser loaded the read-only demo, reports and refreshed overview with no management link. A separate authenticated browser showed Administrator and Data Management. Both displayed 12,000 orders, INR 19,874,152.00 net sales and INR 4,982,802.66 contribution. The public catalog exposed only the approved sample. All 30 reference metrics matched across overview, leakage, scenario baseline, report preview and the management CSV (150 comparisons). The INR 80 shipping scenario reproduced the INR 167,048 uplift.

Anonymous checks returned 200 for the demo and health endpoint, and 401 for the administrator root, dataset catalog and API docs. Verified eight browser protection headers on each of these responses. No live login stress test or destructive data operation was performed. Share the demo URL, never the administrator password.

## 2026-12-18 — Live website link on GitHub

The README and GitHub About website field point to the [live MarginX dashboard](https://marginx-fmc6.onrender.com/). The README identifies the sign-in requirement and links to the [public walkthrough](docs/PORTFOLIO.md) for visitors without credentials. This documentation update leaves the application, authentication settings and hosted data unchanged.

## 2026-12-18 — Administrator authentication and encrypted backups

Replaced hosted Basic authentication with password plus TOTP. Registration requires confirmation before workspace access. The administrator must enroll privately on the live site and save the recovery codes. Hosted startup creates a separate authentication table. The dashboard keeps its existing analytics schema. Sessions expire after eight hours or on restart. Recovery replaces the factor and all codes. See [operations and recovery](docs/SECURITY.md).

Configured a public standard GitHub runner for daily 21:17 UTC encrypted PostgreSQL backups with seven-day retention. The public recipient is an Actions variable. The private age key stays outside the checkout. Production backups require the owner to provision the direct Neon URL as an Actions secret. A rehearsal run is separate from a production backup. No paid plan changes.

Local encrypted recovery drill matched 12,000 orders, INR 19,874,152.00 net sales and INR 4,982,802.66 contribution. Restore rejected a nonempty target and a changed archive. Hosted frontend build passed along with 14 UI tests and three live local API tests.

**Deployment verification** — Render Free reported 8a1ce2c live. All 81 backend tests passed with two framework deprecation warnings. Dependency checks passed. The live sign-in form replaced the HTTP Basic challenge. Anonymous root, catalog and docs returned 401, health and demo returned 200, and eight browser protection headers were verified. All 150 demo comparisons passed and the shipping scenario reproduced INR 167,048 uplift. Authenticator enrollment is an owner-only step and was not performed by automation.

**Production recovery verification** — The owner saved the repository secret. The first backup stopped before upload. After supplying trusted root certificates to the PostgreSQL client in 430a1a8, the [production backup](https://github.com/workwith-vatsal/MarginX/actions/runs/50283934801) succeeded. The encrypted artifact was downloaded and decrypted locally. A disposable database restored the hosted authentication table and reconciled the same 12,000 orders, net sales and contribution. The temporary database was removed and production data was left unchanged. Actions reports the workflow active, with the first successful run manually triggered and seven-day artifact retention confirmed. Monitor scheduled runs and retain a secure offline copy of the private key.
