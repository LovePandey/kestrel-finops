"""Synthetic AWS cost data for Kestrel Group in FOCUS 1.1 columns, 2025, daily.

FOCUS (FinOps Open Cost and Usage Specification) is the vendor-neutral billing format
AWS, Azure and GCP all export, so every query in this repo runs on a real FOCUS export
with no changes. Volumes are driven by the transaction revenue in the Kestrel gold layer,
so cost per transaction means something.

Planted problems, each one an analysis is expected to find:
  1. dev account: GPU instances left running 14 Aug to 2 Sep              -> anomalies
  2. prod-eu: data transfer spike 3-5 Nov                                 -> anomalies
  3. data-platform: S3 lifecycle rule deleted 1 Jun, storage creeps up    -> drift
  4. a new AI team using Bedrock from Oct without tags                    -> allocation
  5. dev and staging compute running 24/7                                 -> idle
  6. Compute Savings Plan bought 1 Apr covering ~2/3 of eligible spend    -> commitments
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

DAYS = pd.date_range("2025-01-01", "2025-12-31", freq="D")
GOLD = Path(__file__).resolve().parents[2] / "data" / "budget_vs_actual.parquet"
EUR_PER_TXN = 0.85            # average price, used to turn transaction revenue into volumes
SP_START = date(2025, 4, 1)
SP_HOURLY_COMMIT_USD = 4_000 / 24
SP_DISCOUNT = 0.28            # Compute Savings Plan discount vs on-demand

# (account id, name, env)
ACCOUNTS = [
    ("111111111111", "kestrel-prod-eu", "prod"),
    ("222222222222", "kestrel-prod-uk", "prod"),
    ("333333333333", "kestrel-staging", "staging"),
    ("444444444444", "kestrel-dev", "dev"),
    ("555555555555", "kestrel-data-platform", "prod"),
    ("666666666666", "kestrel-shared-services", "shared"),
]
SERVICE_CATEGORY = {
    "Amazon Elastic Compute Cloud": "Compute", "Amazon Elastic Kubernetes Service": "Compute",
    "AWS Lambda": "Compute", "Amazon Relational Database Service": "Databases",
    "Amazon Simple Storage Service": "Storage", "AWS Data Transfer": "Networking",
    "Amazon CloudWatch": "Management and Governance", "AWS Key Management Service": "Security",
    "Amazon Bedrock": "AI and Machine Learning", "Savings Plans for AWS Compute usage": "Compute",
}
SP_ELIGIBLE = {"Amazon Elastic Compute Cloud", "Amazon Elastic Kubernetes Service", "AWS Lambda"}

# account -> list of (service, team, base USD/day at January volumes, volume-driven share)
SPEND = {
    "kestrel-prod-eu": [
        ("Amazon Elastic Compute Cloud", "identity-verification", 3_100, 0.9),
        ("Amazon Elastic Kubernetes Service", "payments", 1_900, 0.9),
        ("AWS Lambda", "identity-verification", 650, 1.0),
        ("Amazon Relational Database Service", "payments", 1_400, 0.6),
        ("Amazon Simple Storage Service", "identity-verification", 520, 0.7),
        ("AWS Data Transfer", "platform", 610, 1.0),
        ("Amazon CloudWatch", "platform", 260, 0.5),
    ],
    "kestrel-prod-uk": [
        ("Amazon Elastic Compute Cloud", "identity-verification", 1_250, 0.9),
        ("Amazon Relational Database Service", "payments", 540, 0.6),
        ("AWS Data Transfer", "platform", 210, 1.0),
    ],
    "kestrel-staging": [
        ("Amazon Elastic Compute Cloud", "platform", 820, 0.0),
        ("Amazon Relational Database Service", "platform", 310, 0.0),
    ],
    "kestrel-dev": [
        ("Amazon Elastic Compute Cloud", "data", 690, 0.0),
        ("Amazon Elastic Compute Cloud", "identity-verification", 480, 0.0),
        ("Amazon Simple Storage Service", "data", 90, 0.0),
    ],
    "kestrel-data-platform": [
        ("Amazon Simple Storage Service", "data", 640, 0.3),
        ("Amazon Elastic Compute Cloud", "data", 980, 0.5),
        ("Amazon Relational Database Service", "data", 360, 0.3),
    ],
    "kestrel-shared-services": [
        ("AWS Key Management Service", "security", 140, 0.0),
        ("Amazon CloudWatch", "security", 230, 0.2),
        ("AWS Data Transfer", "platform", 180, 0.5),
    ],
}
UNTAGGED_SHARE = 0.06  # part of every line that arrives with no team tag


@dataclass(frozen=True)
class Planted:
    gpu_dev: tuple[date, date, float] = (date(2025, 8, 14), date(2025, 9, 2), 420.0)
    transfer_spike: tuple[date, date, float] = (date(2025, 11, 3), date(2025, 11, 5), 6.0)
    s3_drift_start: date = date(2025, 6, 1)
    s3_drift_daily: float = 0.005
    bedrock_start: date = date(2025, 10, 1)


PLANTED = Planted()


def fx_rates() -> pd.DataFrame:
    """Synthetic monthly EUR per USD (average rate), roughly 2025-shaped."""
    eur_per_usd = [0.963, 0.957, 0.925, 0.889, 0.886, 0.871, 0.858, 0.859, 0.853, 0.860, 0.865, 0.858]
    return pd.DataFrame({"month": pd.date_range("2025-01-01", periods=12, freq="MS"), "eur_per_usd": eur_per_usd})


def daily_volumes(gold: Path = GOLD) -> pd.DataFrame:
    """Transactions per day, from monthly transaction revenue (account 4100) / average price."""
    g = pd.read_parquet(gold)
    g = g[(g.account == "4100")]
    g["period"] = pd.to_datetime(g["period"])
    monthly = g[g.period.dt.year == 2025].groupby("period").actual.sum().astype(float) / EUR_PER_TXN
    rows = []
    for d in DAYS:
        m = pd.Timestamp(d.year, d.month, 1)
        n_days = m.days_in_month
        weekday = 1.08 if d.weekday() < 5 else 0.80
        norm = (sum(1.08 if (m + timedelta(i)).weekday() < 5 else 0.80 for i in range(n_days)))
        rows.append((d.date(), monthly[m] * weekday / norm))
    return pd.DataFrame(rows, columns=["day", "transactions"])


def generate(seed: int = 3, gold: Path = GOLD) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    vol = daily_volumes(gold).set_index("day").transactions
    vol_index = vol / vol.iloc[:31].mean()  # 1.0 = January average
    rows = []

    def add(day, account, service, team, cost, pricing="Standard", charge="Usage", sp_status=None,
            billed=None, list_cost=None, resource=None):
        acc_id, acc_name, env = next(a for a in ACCOUNTS if a[1] == account)
        tags = {"env": env}
        if team:
            tags["team"] = team
        rows.append({
            "BillingAccountId": "999999999999", "SubAccountId": acc_id, "SubAccountName": account,
            "ChargePeriodStart": day, "BillingPeriodStart": day.replace(day=1),
            "ChargeCategory": charge, "PricingCategory": pricing,
            "CommitmentDiscountStatus": sp_status,
            "ServiceName": service, "ServiceCategory": SERVICE_CATEGORY[service],
            "RegionId": "eu-west-2" if account == "kestrel-prod-uk" else "eu-central-1",
            "ResourceId": resource or f"{account}/{service}/{team or 'untagged'}",
            "ListCost": round(list_cost if list_cost is not None else cost, 4),
            "BilledCost": round(billed if billed is not None else cost, 4),
            "EffectiveCost": round(cost, 4),
            "BillingCurrency": "USD",
            "Tags": json.dumps(tags),
        })

    for ts in DAYS:
        day = ts.date()
        weekend = day.weekday() >= 5
        eligible = []  # (account, service, team, on-demand USD) for Savings Plan application
        for account, lines in SPEND.items():
            env = next(a[2] for a in ACCOUNTS if a[1] == account)
            for service, team, base, vol_share in lines:
                level = base * (1 - vol_share + vol_share * vol_index[day])
                if env == "prod" and weekend and service in SP_ELIGIBLE:
                    level *= 0.85
                # non-prod runs 24/7: no weekend dip at all (planted problem 5)
                cost = level * (1 + rng.normal(0, 0.03))
                if account == "kestrel-data-platform" and service == "Amazon Simple Storage Service" \
                        and day >= PLANTED.s3_drift_start:
                    cost *= (1 + PLANTED.s3_drift_daily) ** (day - PLANTED.s3_drift_start).days
                if account == "kestrel-prod-eu" and service == "AWS Data Transfer" \
                        and PLANTED.transfer_spike[0] <= day <= PLANTED.transfer_spike[1]:
                    cost *= PLANTED.transfer_spike[2]
                for t, share in ((team, 1 - UNTAGGED_SHARE), (None, UNTAGGED_SHARE)):
                    c = cost * share
                    if service in SP_ELIGIBLE and day >= SP_START:
                        eligible.append((account, service, t, c))
                    else:
                        add(day, account, service, t, c)

        # forgotten GPU instances in dev (planted problem 1)
        g0, g1, gpu = PLANTED.gpu_dev
        if g0 <= day <= g1:
            c = gpu * (1 + rng.normal(0, 0.02))
            if day >= SP_START:
                eligible.append(("kestrel-dev", "Amazon Elastic Compute Cloud", "data", c))
            else:
                add(day, "kestrel-dev", "Amazon Elastic Compute Cloud", "data", c,
                    resource="kestrel-dev/i-0gpu4a1/g5.12xlarge")

        # new AI team on Bedrock, never tagged (planted problem 4)
        if day >= PLANTED.bedrock_start:
            ramp = min(1.0, (day - PLANTED.bedrock_start).days / 45)
            add(day, "kestrel-data-platform", "Amazon Bedrock", None, (150 + 650 * ramp) * (1 + rng.normal(0, 0.05)))

        # Savings Plan: daily commitment covers eligible usage at the discounted rate, largest first
        if day >= SP_START:
            budget = SP_HOURLY_COMMIT_USD * 24
            add(day, "kestrel-shared-services", "Savings Plans for AWS Compute usage", None, 0.0,
                charge="Purchase", pricing="Committed", billed=budget, list_cost=0.0,
                resource="arn:aws:savingsplans::999999999999:savingsplan/sp-0kestrel")
            for account, service, t, od in sorted(eligible, key=lambda x: -x[3]):
                discounted = od * (1 - SP_DISCOUNT)
                covered = min(discounted, budget)
                budget -= covered
                covered_od = covered / (1 - SP_DISCOUNT)
                if covered > 0:
                    add(day, account, service, t, covered, pricing="Committed", sp_status="Used",
                        billed=0.0, list_cost=covered_od)
                if od - covered_od > 1e-6:
                    add(day, account, service, t, od - covered_od)
            if budget > 1e-6:
                add(day, "kestrel-shared-services", "Savings Plans for AWS Compute usage", None, budget,
                    pricing="Committed", sp_status="Unused", billed=0.0, list_cost=0.0)

    df = pd.DataFrame(rows)
    df["ChargePeriodStart"] = pd.to_datetime(df["ChargePeriodStart"])
    df["BillingPeriodStart"] = pd.to_datetime(df["BillingPeriodStart"])
    return df


def write(out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {"focus": out_dir / "focus_2025.parquet", "fx": out_dir / "fx_rates.parquet",
             "volumes": out_dir / "daily_volumes.parquet"}
    generate().to_parquet(paths["focus"], index=False)
    fx_rates().to_parquet(paths["fx"], index=False)
    daily_volumes().to_parquet(paths["volumes"], index=False)
    return paths
