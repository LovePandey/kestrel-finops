import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kestrel_finops.analytics import connect, run_all  # noqa: E402
from kestrel_finops.generate import SP_DISCOUNT, generate  # noqa: E402
from kestrel_finops.report import accrual_errors, build, commitment_recommendation  # noqa: E402

FOCUS_COLUMNS = {"BillingAccountId", "SubAccountId", "SubAccountName", "ChargePeriodStart", "BillingPeriodStart",
                 "ChargeCategory", "PricingCategory", "CommitmentDiscountStatus", "ServiceName", "ServiceCategory",
                 "RegionId", "ResourceId", "ListCost", "BilledCost", "EffectiveCost", "BillingCurrency", "Tags"}


@pytest.fixture(scope="module")
def focus():
    return generate()


@pytest.fixture(scope="module")
def r(focus):
    return run_all(connect(focus))


# ------------------------------------------------------------------ the data obeys FOCUS

def test_focus_columns_and_values(focus):
    assert FOCUS_COLUMNS <= set(focus.columns)
    assert set(focus.ChargeCategory) <= {"Usage", "Purchase", "Tax", "Credit", "Adjustment"}
    assert set(focus.PricingCategory) <= {"Standard", "Dynamic", "Committed"}


def test_billed_equals_effective_over_the_year(focus):
    """Amortisation moves cost between days and lines, never creates or loses it."""
    assert focus.BilledCost.sum() == pytest.approx(focus.EffectiveCost.sum(), abs=1.0)


def test_list_cost_never_below_effective_for_usage(focus):
    usage = focus[(focus.ChargeCategory == "Usage") & (focus.CommitmentDiscountStatus != "Unused")]
    assert (usage.ListCost + 1e-6 >= usage.EffectiveCost).all()


# ------------------------------------------------------------------ analyses find what was planted

def test_allocation_conserves_cost(r):
    alloc = r["allocation"].groupby("month").total_eur.sum()
    cloud = r["unit_economics"].set_index("month").cloud_eur
    assert (alloc - cloud).abs().max() < 1.0


def test_untagged_share_climbs_with_bedrock(r):
    u = r["allocation"].groupby("month").untagged_pct_of_month.first()
    assert u.iloc[:9].max() < 7 and u.iloc[-1] > 10


def test_anomalies_are_the_two_incidents_and_nothing_else(r):
    a = r["anomalies"]
    found = {(x.account, x.service, str(x.first_day)[:10]) for x in a.itertuples()}
    assert found == {("kestrel-prod-eu", "AWS Data Transfer", "2025-11-03"),
                     ("kestrel-dev", "Amazon Elastic Compute Cloud", "2025-08-14")}


def test_drift_finds_the_s3_leak_only(r):
    d = r["drift"]
    assert list(zip(d.account, d.service, strict=True)) == [("kestrel-data-platform", "Amazon Simple Storage Service")]
    assert d.avg_cost_growth_pct.iloc[0] > d.avg_volume_growth_pct.iloc[0] + 8


def test_savings_plan_fully_used_and_half_covering(r):
    c = r["commitments"].dropna(subset=["coverage_pct"])
    assert (c.utilisation_pct >= 99.9).all()
    assert c.coverage_pct.between(40, 60).all()


def test_recommendation_is_positive_and_consistent(r):
    rec = commitment_recommendation(r["commitments"], current_daily_usd=4_000)
    assert rec["extra_daily_usd"] > 0
    assert rec["annual_saving_usd"] == pytest.approx(rec["extra_daily_usd"] / (1 - SP_DISCOUNT) * SP_DISCOUNT * 365, rel=0.01)


def test_unit_cost_falls_when_the_plan_starts(r):
    u = r["unit_economics"].eur_per_1k_transactions
    assert u.iloc[3:6].mean() < u.iloc[0:3].mean() * 0.9


def test_idle_saving_excludes_incident_days(r, focus):
    i = r["idle"]
    assert (i.schedulable_eur < i.nonprod_compute_eur).all()
    aug = i[i.month.astype(str).str.startswith("2025-08")].nonprod_compute_eur.iloc[0]
    jul = i[i.month.astype(str).str.startswith("2025-07")].nonprod_compute_eur.iloc[0]
    assert aug < jul  # the GPU incident days are out, so August isn't inflated


def test_weekday_profile_accrual_beats_run_rate_beats_last_invoice(r):
    e = accrual_errors(r["accrual"]).set_index("method").mean_abs_error_pct
    assert e["weekday_profile"] < e["run_rate"] < e["last_invoice"]
    assert e["weekday_profile"] < 0.5


def test_report_builds(tmp_path):
    out = build(tmp_path)
    text = out["report"].read_text()
    assert (tmp_path / "cloud_cost.png").exists()
    assert "## 6. Month-end accrual" in text and "nan" not in text.lower()
