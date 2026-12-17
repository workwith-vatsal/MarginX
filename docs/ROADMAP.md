# Delivery roadmap

The local portfolio scope through Milestone 7 is complete. See the [verification record](../PROJECT_CONTEXT.md) and [demonstration guide](PORTFOLIO.md).

| Milestone | Output and exit check |
| --- | --- |
| 0 · Foundation | Inspect host, propose design, test local API liveness and pause for approval |
| 1 · Data | Migrate an isolated PostgreSQL database, generate and validate reproducible synthetic records, reconcile a small fixture |
| 2 · Analytics | Implement financial SQL and Python aggregations, verify filtered groups against order totals |
| 3 · API | Add database sessions, analytical routes, mapped uploads, import history and deletion. Verify rollback and error responses |
| 4 · Interface | Integrate React screens incrementally. Test filtering, accessibility, empty states and displayed KPI parity |
| 5 · Decisions | Deliver ten leakage diagnostics and six scenario controls with comparison. Test expense attribution and unchanged baseline identity |
| 6 · Reporting | Reconcile PDF, XLSX, CSV and Power BI source facts. Document DAX and Desktop setup |
| 7 · QA | Run clean setup, regression and end-to-end checks. Prepare demo, screenshot list, interview notes and limitations |

## Optional follow-up work

1. Extend the [validated Power BI report](POWER_BI_GUIDE.md) to support switching snapshots if recurring analysis is needed.
2. Profile larger datasets before changing the query design. Measure memory, latency and export size with representative filters.
3. Add authentication, dataset permissions, backups and operational controls before considering shared use.
4. Assess licensed real data for cost and return coverage. Validate scenario assumptions with controlled pilots before using projections in planning.
