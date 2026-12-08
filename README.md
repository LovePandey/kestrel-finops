# kestrel-finops

[![ci](https://github.com/LovePandey/kestrel-finops/actions/workflows/ci.yml/badge.svg)](https://github.com/LovePandey/kestrel-finops/actions/workflows/ci.yml)

Cloud cost analysis for a fictional 9-entity group, written in SQL over FOCUS billing data: cost by team, cost per transaction, spikes and slow leaks, Savings Plan sizing, idle non-production compute, and the month-end cloud accrual finance books before the AWS invoice arrives.

```bash
pip install -e ".[dev]"
kestrel-finops run     # generate data, run the 7 queries, write docs/report.md and the chart
pytest -q              # 13 tests, about 2 seconds
```

![Cloud cost by team and cost per 1,000 transactions](docs/cloud_cost.png)

The data follows FOCUS 1.1, the FinOps Foundation's billing format, which AWS, Azure and Google Cloud export natively. The queries only use FOCUS columns, so they also run on a real export. Spend is sized from the transaction volumes in the [Kestrel gold layer](https://github.com/LovePandey/finance-ai-portfolio-New): cloud comes to about a quarter of the hosting line in the P&L.

## Results for 2025

Full report: [docs/report.md](docs/report.md).

| Query | Result |
|---|---|
| `01_allocation` | €5.17m across four teams, with shared and untagged cost spread by direct cost. Untagged spend went from 6.0% in January to 11.1% in December after a new team started using Bedrock without tags |
| `02_unit_economics` | €87.7 per 1,000 transactions for the year: €100 in Q1, €81 in Q2 after the Savings Plan started, €90 in Q4 |
| `03_anomalies` | A three-day data transfer spike in prod-eu ($11.6k above normal) and GPU instances left running in dev ($5.8k). Baseline is the same weekday over four weeks, on list cost so the Savings Plan doesn't register as a drop |
| `04_drift` | S3 in the data-platform account growing 16% a month while transaction volume fell 1%. No single day stands out, so `03` misses it |
| `05_commitments` | Savings Plan 100% used but covering about half of eligible compute. Committing to the 5th-percentile daily floor would save about $264k a year |
| `06_idle` | €398k of €624k non-production compute would go if dev and staging ran 08:00 to 20:00 on weekdays |
| `07_accrual` | Booking last month's invoice again is off by 4.2% on average and 13% at worst. Day-25 data plus a weekday run rate gets within 0.15% |

The accrual query is there because month-end close usually happens before the invoice arrives, and the difference between estimate and invoice turns up in the next month's variance analysis.

## Known gaps

The GPU instances ran for 20 days and the anomaly query flags the first 14; after that the weekday baseline starts to include them. Excluding flagged days from the baseline would fix this. The data is daily, so the idle estimate assumes a schedule instead of measuring hourly use. All figures are synthetic.

## Files

`src/kestrel_finops/generate.py` builds the FOCUS data and plants six problems. `src/kestrel_finops/sql/` holds the views and the seven queries. `analytics.py` runs them in DuckDB and `report.py` writes the report and chart.
