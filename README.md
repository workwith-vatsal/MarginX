# MarginX | E-commerce profit and decision analysis

**[Explore the read-only MarginX demo](https://marginx-fmc6.onrender.com/demo/)** · [Five-minute walkthrough](docs/PORTFOLIO.md) · [Administrator sign-in](https://marginx-fmc6.onrender.com/)

The public demo uses 12,000 synthetic orders. Explore the charts, compare shipping quotes and download reports without signing in. The free service can take a moment to wake up.

MarginX follows Indian e-commerce orders from list price to contribution profit. It helps a merchandising team identify products that generate sales but leave little profit after returns, freight and payment fees. An operations team can compare policies against the same orders before committing to a trial.

[Cost review](#where-do-costs-add-up) · [Power BI](#power-bi-desktop) · [Run locally](#run-locally) · [Tests](docs/TESTING.md)

The repository includes a reproducible **synthetic** sample generator, PostgreSQL views, a FastAPI backend, a React application and the source for a three-page Power BI report. All examples use 2025 order dates and INR excluding GST. Run locally or [deploy a private workspace](#deploy-a-private-workspace).

![MarginX executive overview showing 12,000 orders, a 25.07% contribution margin, monthly sales and profit, and a breakdown of variable costs.](docs/screenshots/app-overview.jpg)

## Which product deserves the next promotion?

In the **synthetic 2025 sample**, Pulse earbuds led net sales, yet ranked eighth of ten products by contribution. The Canvas backpack contributed almost three times as much on about a quarter of the sales.

| Product | Net sales | Contribution | Margin |
| --- | ---: | ---: | ---: |
| Pulse earbuds | ₹81,65,732.40 | ₹3,22,794.52 | 3.95% |
| Canvas backpack | ₹21,37,571.80 | ₹9,57,615.58 | 44.80% |
| All 12,000 orders | ₹1,98,74,152.00 | ₹49,82,802.66 | 25.07% |

![Power BI Product economics ranks Canvas backpack first for contribution and Pulse earbuds first for net sales.](docs/screenshots/powerbi-products.png)

The [SQL case study](docs/product_review.sql) reproduces the two Power BI rankings. The gap warrants a test of price and supplier terms for earbuds. Historical margins alone cannot predict how buyers will respond.

## Where do costs add up?

MarginX flagged ₹5,19,258.87 across 8,704 orders. Of that, ₹1,49,408 came from 822 failed cash-on-delivery (COD) attempts. These costs already reduce contribution. The review suggests testing address confirmation before dispatch.

<details>
<summary>Inspect the failed COD calculation and affected products and states</summary>

![Profit Leakage shows the flagged costs and expands failed COD deliveries to explain the calculation, possible cause and proposed action.](docs/screenshots/app-leakage.jpg)

</details>

**What would a lower freight rate change?** Across 11,496 dispatches, an all-in rate of ₹80 would reduce freight from ₹10,86,728 to ₹9,19,680. At fixed demand and unchanged delivery outcomes, projected contribution rises by ₹1,67,048 (3.35%). The [scenario model](docs/DECISION_INTELLIGENCE.md) explains which assumptions to test with a carrier pilot.

<details>
<summary>Compare the baseline with ₹90 and ₹80 freight quotes</summary>

![Decision Simulator compares projected contribution gains of ₹52,088 at ₹90 per dispatch and ₹1,67,048 at ₹80 per dispatch.](docs/screenshots/app-simulator.jpg)

</details>

## How it works

1. Generate a seeded dataset or preview a ten-table CSV or Excel import. FastAPI and Pydantic validate inputs. SQLAlchemy loads each accepted snapshot in one PostgreSQL transaction. Alembic manages schema versions.
2. PostgreSQL allocates order costs to lines in paise. Net sales deduct discounts and refunds. Contribution then deducts net inventory cost, shipping, fulfilment and processing fees. Python, pandas and NumPy calculate grouped KPIs, cohorts and comparisons. [Financial definitions](docs/BUSINESS_METRICS.md) explain denominators and zero-sales cases.
3. Explore sales, products, customers and regions in React with JavaScript, Vite, React Router, Tailwind CSS, Recharts and Lucide. Profit Leakage separates incurred costs from estimates. Decision Simulator compares up to four plans under [explicit assumptions](docs/DECISION_INTELLIGENCE.md).

In [Reports](http://127.0.0.1:5173/reports), review the selected snapshot and filters, then download the three-page management PDF, Excel workbook, analytical CSV or Power BI ZIP. Downloads cover observed results and review findings. Temporary simulator plans are excluded. Clear filters before exporting a complete dataset. The [Power BI guide](docs/POWER_BI_GUIDE.md) covers relationships, [DAX measures](powerbi/Measures.dax), report design and reconciliation.

## Deploy a private workspace

The [Render Blueprint](render.yaml) runs React and FastAPI together on a free web service in Singapore. Use a separate [Neon Free](https://neon.com/pricing) PostgreSQL project to avoid the 30-day expiry of Render's free database. [Render Free](https://render.com/docs/free) sleeps after 15 idle minutes. The next request wakes it. Usage limits apply and availability can change.

1. Create a dedicated empty Neon project in Singapore. In **Connect**, turn off connection pooling and copy the PostgreSQL connection string including `sslmode=require`.
2. [Deploy MarginX on Render](https://render.com/deploy?repo=https://github.com/workwith-vatsal/MarginX). Review the single **Free** web service. Paste the connection string directly into Render's secret `DATABASE_URL` field. Keep it out of Git, logs and chat.
3. Initial startup applies Alembic migrations and loads the synthetic sample if the dataset catalog is empty. Open the service's HTTPS URL. Sign in with username `marginx` and the generated `MARGINX_PASSWORD` in the service's Environment settings.
4. Visit `/demo/` without signing in. Confirm 12,000 orders and INR 19,874,152.00 net sales. The guest API serves only the verified sample. The administrator catalog at `/api/v1/datasets` should return 401 without credentials. Deploy future updates manually after review.

Share the demo URL with visitors. The administrator password grants full access, including dataset deletion. Use a private browser window and close it when finished to clear cached HTTP Basic credentials. Rotate the password in Render if shared. See [access controls, backups and recovery](docs/SECURITY.md). The container excludes the local database, uploads and Power BI binary.

## Run locally

The following setup was tested on Windows with PowerShell, Python 3.11, PostgreSQL 17, Node.js 24 and npm. Install Git and those prerequisites first. Leave ports 55432, 8000 and 5173 available. The database helper creates the root `.env` automatically. The [.env.example](.env.example) template is for manually provisioned databases only.

### 1. Clone and install the backend

```powershell
git clone https://github.com/workwith-vatsal/MarginX.git
Set-Location MarginX
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
Set-Location backend
```

### 2. Generate the sample and start the API

On Windows, install PostgreSQL 17 and use the PowerShell commands below from the backend folder after creating the virtual environment above. Set `$env:PG_BIN` if the binaries are outside `C:\Program Files\PostgreSQL\17\bin`. Leave port 55432 available. On first use let local_db.py create the ignored root .env file. It starts a loopback-only development cluster under data/postgres with a random local password. It uses the cluster owner for setup and local testing only.

```powershell
$python = "../.venv/Scripts/python.exe"
& $python local_db.py
. ./env.ps1
& $python -m alembic upgrade head
& $python -m app.datasets.load
& $python -m app.datasets.verify
& $python -m app.analytics.verify
& $python -m pytest -q
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Keep this terminal running. Open the [API documentation](http://127.0.0.1:8000/docs). The [health endpoint](http://127.0.0.1:8000/health) checks the process only. The loader reuses the snapshot by digest and refreshes ten local CSV files in `data/synthetic-2025/<digest>/`. Keep edits elsewhere. The verifier compares all business records with a fresh run and prints reference totals. See the [data dictionary](docs/DATA_DICTIONARY.md) and [test guide](docs/TESTING.md).

Stop the server with Ctrl+C and run `& $python local_db.py stop` when finished. After restarting Windows run the first three lines of the block again and launch Uvicorn. Keep the generated .env paired with its cluster. To use manually provisioned databases instead, skip local_db.py and supply DATABASE_URL and TEST_DATABASE_URL directly.

### 3. Start the frontend

Keep Uvicorn running with database access as described above. In a second PowerShell window at the repository root, use Node.js 24 and npm.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open [MarginX](http://127.0.0.1:5173/). The Vite server proxies API and documentation requests to port 8000. For subsequent starts skip npm ci unless dependencies changed. Stop each server with Ctrl+C. Keep both servers on loopback.

Select a dataset in the sidebar, then choose a date range or open Filters. The dashboard totals cover the selection. The badges compare the last two adjacent observed months, including partial months. Percentage points are labelled pp. Click a chart legend to hide or restore a series. Use Settings to round rupees for display. CSV exports retain source precision. Use the sidebar refresh button after external data changes.

See the [API guide](docs/API.md) for the ten-table upload format, [analytics methodology](docs/ANALYTICS_METHODOLOGY.md) for calculation assumptions and [testing guide](docs/TESTING.md) for live parity checks.

## Verify the demo

Keep both servers running. From a third PowerShell terminal at the repository root, run the independent source-to-export check and frontend tests.

```powershell
.\.venv\Scripts\python.exe backend/verify_demo.py
Set-Location frontend
npm.cmd test
npm.cmd run test:live
npm.cmd run build
```

The [QA record](PROJECT_CONTEXT.md) documents 75 backend tests, 12 isolated UI tests and three live integration tests. The separate demo verifier reads the seed CSV files directly and checks 30 metrics across four API responses, the shipping scenario and all four downloads.

## Scope and limitations

Keep both development servers on loopback. Only the hosted entry point enforces authentication. Production load testing is outside the current scope. Snapshots are processed in memory. Use pseudonymous data and keep credentials, imports and exports out of Git. The sample is fictional. Contribution excludes fixed overhead, and simulated changes assume fixed demand. No realised savings or causal effects have been measured. PDF space and font coverage can limit long or multilingual labels. Use the workbook or CSV for full text.

## Power BI Desktop

The executive page connects the monthly trend to state-level contribution. The same 12,000 orders and ₹49,82,802.66 contribution appear in the app and Power BI.

![Power BI Executive overview with six KPIs, monthly sales and contribution, and state rankings led by Maharashtra.](docs/screenshots/powerbi-overview.png)

<details>
<summary>Explore Regional operations and COD failure rates</summary>

Bihar had the highest COD failure rate in the sample. Compare the number of attempts and shipping costs before prioritising a region for a pilot.

![Power BI Regional operations compares contribution and COD failure rates by state, with delivery counts, failed COD costs and city details.](docs/screenshots/powerbi-regions.png)

</details>

The [project generator](powerbi/build_desktop.py) creates three pages covering executive performance, product economics and regional operations. In Reports, clear filters and download the Power BI ZIP and management CSV for the synthetic sample. Follow the [Desktop guide](docs/POWER_BI_GUIDE.md) to build the project, refresh the model and save a PBIX. The binary and generated data stay outside Git.

The saved report passed 736 comparisons across 23 [DAX measures](powerbi/Measures.dax), the full sample, 12 months, 10 products and nine states. The [Desktop queries](powerbi/query_desktop.ps1) and [comparison script](powerbi/verify_desktop.py) reproduce the checks.

## Design and delivery

- [Architecture and folder map](docs/ARCHITECTURE.md)
- [PostgreSQL schema](docs/DATABASE_SCHEMA.md) and [financial views](backend/migrations/versions/002_facts.sql)
- [Accounting conventions and reconciliation fixture](docs/BUSINESS_METRICS.md)
- [Completed milestones and future work](docs/ROADMAP.md)
- [Environment and verification record](PROJECT_CONTEXT.md)
