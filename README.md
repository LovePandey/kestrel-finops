# kestrel-finops

[![ci](https://github.com/LovePandey/kestrel-finops/actions/workflows/ci.yml/badge.svg)](https://github.com/LovePandey/kestrel-finops/actions/workflows/ci.yml)
![focus](https://img.shields.io/badge/data-FOCUS%201.1-6E3FF3)
![sql](https://img.shields.io/badge/analyses-DuckDB%20SQL-FFF000)

FinOps from the finance side of the table. A year of AWS billing data for a 9-entity group, analysed the way FP&A needs it: who spends what, what a transaction costs to serve, where money leaks, whether the Savings Plan is the right size, and what to accrue at month end before the invoice arrives.

![Cloud cost by team and cost per 1,000 transactions](docs/cloud_cost.png)

```bash
pip install -e ".[dev]"
kestrel-finops run     # generates the data, runs 7 SQL analyses, writes docs/report.md and the chart
pytest -q              # 13 tests, ~2 s
```

**→ [The full report](docs/report.md)**

## Why FOCUS

The data follows **FOCUS 1.1**, the FinOps Foundation's open billing format, which AWS, Azure and Google Cloud all export natively. The analyses are plain SQL over FOCUS columns (`BilledCost`, `EffectiveCost`, `ListCost`, `ChargeCategory`, `CommitmentDiscountStatus`, `Tags`...), so they run unchanged on a real export from any of those clouds: point the `focus` view at it.

Cost volumes are driven by the transaction revenue in the [Kestrel gold layer](https://github.com/LovePandey/finance-ai-portfolio-New), so cloud cost lands at about a quarter of the hosting line in the P&L and cost per transaction is a real number.

## What it finds

Six problems are planted in the data. Each analysis is expected to find its own, and the tests check that it finds nothing else.

| Analysis | Finding | How |
|---|---|---|
| **Showback** | €5.17m for 2025 allocated across four teams; untagged spend rose from 6.0% to 11.1% once a new AI team started on Bedrock without tags | Shared services and untagged spend allocated in proportion to direct cost; the test checks allocation adds back to the bill to the cent |
| **Unit economics** | €87.7 per 1,000 transactions for the year. It fell from €100 in Q1 to €81 when the Savings Plan started, then climbed back to €90 in Q4 | Cloud cost against transaction volumes and revenue from the P&L |
| **Anomalies** | A 3-day data transfer spike ($11.6k excess) and GPU instances left running in dev ($5.8k) | Same-weekday median baseline, MAD scale from days 8 to 35 back, consecutive days grouped into incidents. Scored on list cost, so a Savings Plan isn't mistaken for a usage change |
| **Drift** | S3 storage in the data platform growing 16% a month while volumes fell 1% | Month-on-month cost growth more than 8 points above volume growth, three months running. The anomaly detector never fires on this: no single day is unusual |
| **Commitments** | Savings Plan 100% used but covering only half of eligible compute. Raising the commitment to the 5th-percentile daily floor saves about $264k a year while staying fully used on 95% of days | Coverage and utilisation from `CommitmentDiscountStatus`, eligible spend at on-demand rates |
| **Idle** | Dev and staging run around the clock: €398k of €624k non-prod compute would go if they ran 08:00 to 20:00 on weekdays | Weekend and night share of non-prod compute, excluding days inside detected incidents |
| **Accrual** | Booking last month's invoice again misses by 4.2% on average and 13% at worst. A weekday-aware run rate from day-25 data gets within 0.15% | Three estimators backtested against each month's final invoice |

The accrual is the one most FinOps tooling ignores and every FP&A team has to do. The books close before AWS sends the invoice, someone books an estimate, and the true-up lands next month as noise in the variance analysis. Twelve months of backtest say a short SQL query removes almost all of it.

## Honest limits

- The GPU incident ran for 20 days; the detector flags the first 14. By the third week the same-weekday baseline starts absorbing the new level. That's the argument for alerting on day one, and for excluding flagged days from the baseline in a production version.
- Daily data can't see nights, so the idle estimate assumes a schedule rather than measuring hourly usage. With hourly FOCUS data the same query gets precise.
- The data is synthetic. The SQL isn't.

## Layout

```
src/kestrel_finops/generate.py      FOCUS 1.1 data, driven by Kestrel transaction volumes
src/kestrel_finops/sql/             00_views  01_allocation  02_unit_economics  03_anomalies
                                    04_drift  05_commitments  06_idle  07_accrual
src/kestrel_finops/analytics.py     runs the SQL in DuckDB
src/kestrel_finops/report.py        report and chart, every number computed
docs/                               report.md, cloud_cost.png (generated)
```

---

Built by [Love Pandey](https://github.com/LovePandey). Part of the Kestrel platform with [kestrel-finance-dbt](https://github.com/LovePandey/finance-ai-portfolio-New), [kestrel-lakehouse](https://github.com/LovePandey/coursera-test), [kestrel-finance-agent](https://github.com/LovePandey/kestrel-finance-agent), [kestrel-forecasting](https://github.com/LovePandey/kestrel-forecasting) and [fpa-ai-toolkit](https://github.com/LovePandey/finance-ai-portfolio). MIT licence.
