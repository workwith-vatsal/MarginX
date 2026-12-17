# MarginX in Power BI Desktop

## Local portfolio report

Open powerbi/MarginX.pbix in Power BI Desktop when available locally. The report embeds the synthetic 2025 snapshot in compressed Power Query tables. No database, local file path or sign-in is needed to read the saved data. The PBIX is kept outside Git and the app's ZIP. Refresh reads the same embedded data. To use new business data, follow the separate CSV workflow below.

Start with Executive overview. Hover over the monthly chart for revenue growth and use the month, state and payment selectors to change the scope. Product economics compares profit and sales rankings by SKU. Regional operations shows delivery outcomes, city-level costs and failed COD charges. Slicers are page-specific. Clear selections for baseline checks. The report uses INR excluding GST, with order dates in IST through 31 December 2025 and a 22 January 2026 observation cutoff.

### Rebuild and validate the portfolio version

Save an unfiltered seed 42 Power BI ZIP and management CSV to data/reports using the default names. Use the commands below in PowerShell from the repository root. Choose a new build folder name to preserve edits in an existing Desktop project.

```powershell
$zip = Get-Item data/reports/MarginX-Synthetic-PowerBI-dfe8528372be.zip
.\.venv\Scripts\python.exe powerbi/build_desktop.py $zip.FullName Review
```

Open data/PowerBI/Review/MarginX.pbip and use **Home → Refresh**. Confirm the cards are populated, then press F12 and select **Power BI file (*.pbix)**. The generator uses the repository's Measures.dax for the embedded model. To compare a saved file, close other Desktop reports and reopen the PBIX. On the Microsoft Store installation tested here, run the following from the repository root with only that model open.

```powershell
$root = "$env:USERPROFILE\Microsoft\Power BI Desktop Store App\AnalysisServicesWorkspaces"
$ports = @(Get-ChildItem $root -Recurse -Filter msmdsrv.port.txt)
if ($ports.Count -ne 1) { throw "Open only the MarginX model before running this check." }
$port = [int](Get-Content -LiteralPath $ports[0].FullName -Encoding Unicode)
powershell.exe -NoProfile -File powerbi/query_desktop.ps1 $port
if ($LASTEXITCODE) { throw "Desktop query failed" }
$csv = Get-Item data/reports/MarginX-Synthetic-Management-dfe8528372be.csv
.\.venv\Scripts\python.exe powerbi/verify_desktop.py $csv.FullName
```

The read-only queries use the installed ADOMD client. Expected results are 23 measure definitions, 736 comparisons, eight failed-COD checks and nine active relationships. See data/PowerBI/checks/parity.csv for each value. Rates are fractions. Growth is blank outside a single month, in January without a prior month, or when previous sales are zero. Monetary totals and counts must match exactly. The verifier permits absolute numeric differences of 1e-12 for ratios and 1e-8 INR for average order value.

## CSV workflow for other snapshots

The Reports screen downloads a ZIP containing seven UTF-8 CSVs, this guide and Measures.dax. The package contains one snapshot limited to the applied MarginX filters. Use the full, unfiltered snapshot for reusable reporting.

## Import

1. Extract to a stable local folder. In Power BI Desktop use Get data, Text/CSV, then Transform Data for each CSV. Keep table names identical to the file stems. Disable automatic relationship detection or remove inferred relationships before wiring the model.
2. Use UTF-8 and comma delimiters. For decimals use a locale with a decimal point, such as English (India). Import currency columns as Fixed decimal number. Use Whole number for integer IDs, quantities and calendar numbers. Keep dataset_id, SKU, year_month, customer segment, digest and labels as Text. Set day and first_day to Date. Empty first_day means no delivered purchase in the original dataset. Set delivered, returned, cod_attempt and failed_cod to True/False.
3. Apply changes. Mark DimDate as the date table on day. It spans complete calendar years. Use year_month on the monthly axis. Avoid auto date hierarchies.
4. Create only the active one-to-many relationships below. Set cross-filter direction to Single from dimension to fact. Each dimension key must be unique. Do not join the facts or append different packages because integer IDs are local to one snapshot.

| Dimension | Key on both sides | Related fact tables |
| --- | --- | --- |
| DimDate | day | FactLine and FactOrder |
| DimProduct | product_id | FactLine |
| DimLocation | location_id | FactLine and FactOrder |
| DimCustomer | customer_id | FactLine and FactOrder |
| DimDataset | dataset_id | FactLine and FactOrder |

## Grain and measures

FactLine has one row per selected order_id and line_no. It carries gross, discounts, refunds, net, recovered, cogs, gross_profit, freight, fulfilment, fees and contribution in INR, as well as delivered and returned units. Order expenses were allocated across the original basket before filtering. returned indicates a return on this line. Failed deliveries and cancellations earn no sales.

FactOrder has one row per matching order, summing only the selected lines. returned means at least one selected line was returned. Use it for reconciliation or order-only audits. Product filters do not reach FactOrder. All dashboard measures use FactLine and count distinct order IDs to avoid counting multi-item baskets twice. Do not add facts together.

DimCustomer.first_day is the first observed successful purchase across the original snapshot. Segment reflects purchase frequency in the exported scope and stays fixed when Power BI slicers change. DimDataset supplies the source, synthetic flag via origin, digest, cutoff, filter description and currency.

Open Measures.dax as text. Select DimDataset as the home table to avoid matching names in FactLine. In Modeling, choose New measure and paste each definition separately, in file order. Format amounts as INR with two decimal places. Format Contribution Margin, Return Rate, COD Failure Rate and Monthly Revenue Growth as Percentage with two decimals. DAX returns fractions, while the API returns percentage points. Leave zero denominators blank.

| Measure | Interpretation |
| --- | --- |
| Net Sales | Gross sales less discounts and recognised refunds |
| Gross Profit | Net sales less net cost of goods sold |
| Contribution Profit | Gross profit less freight, fulfilment and payment fees |
| Contribution Margin | Contribution profit divided by net sales |
| Average Order Value | Net sales divided by distinct delivered orders |
| Return Rate | Distinct returned orders divided by distinct delivered orders |
| COD Failure Rate | Distinct failed COD orders divided by eligible COD attempts |
| Monthly Revenue Growth | Change from the previous calendar month divided by its sales. Use a contiguous monthly date context |
| Profitability by Product | Contribution Profit with DimProduct SKU or category on rows |
| Profitability by Region | Contribution Profit with DimLocation state and city on rows |

## Dashboard acceptance

- Executive page. Put dataset origin and exported scope in the header. Include KPI cards for net sales, gross profit, contribution, margin, orders and order value. Use a line chart by month for net sales and contribution. Include the monthly growth measure in tooltips.
- Product page. Rank by contribution, show margin against sales and include return rate and discounts. Use SKU and category slicers.
- Regional page. Use a state-to-city matrix with shipping, margin, returns, COD failures and incurred failed COD cost. Include method and status slicers from FactLine.
- Add date and location slicers across pages. Check each slicer against the same MarginX filters. Keep units, partial-month notes and synthetic provenance visible. Do not infer causal effects.

For the original unfiltered seed 42 sample expect 15,975 lines and 12,000 orders. Check INR 19,874,152.00 net sales, 6,805,013.75 gross profit, 4,982,802.66 contribution, 25.07% margin and INR 1,876.69 AOV. Returns are 1,348 of 10,590 delivered orders. COD failures are 822 of 5,135 attempts. Filter to Pulse earbuds and expect INR 8,165,732.40 net and 322,794.52 contribution. Clear slicers before saving a local PBIX.

Refresh by replacing all seven source files together from a new export in the same folder, refreshing Desktop and rechecking provenance and totals. A filtered package cannot recover omitted orders.
