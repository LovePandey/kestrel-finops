"""Run the FinOps SQL over a FOCUS dataset in DuckDB and return one DataFrame per analysis.

The SQL files are the product: they run unchanged against a real FOCUS export (point
`focus` at it), and against the synthetic Kestrel data generated here.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from .generate import GOLD, SP_DISCOUNT, daily_volumes, fx_rates, generate

SQL = Path(__file__).parent / "sql"
ACCRUAL_CUTOFF_DAY = 25


def connect(focus: pd.DataFrame | None = None, gold: Path = GOLD) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.register("focus", generate() if focus is None else focus)
    con.register("fx", fx_rates())
    con.register("volumes", daily_volumes(gold))
    con.execute(f"create view pnl as select * from read_parquet('{gold.as_posix()}')")
    con.execute((SQL / "00_views.sql").read_text())
    return con


def _q(con, name: str, **params) -> pd.DataFrame:
    return con.execute((SQL / f"{name}.sql").read_text(), params or None).df()


def run_all(con: duckdb.DuckDBPyConnection | None = None) -> dict[str, pd.DataFrame]:
    con = con or connect()
    out = {
        "allocation": _q(con, "01_allocation"),
        "unit_economics": _q(con, "02_unit_economics"),
        "anomalies": _q(con, "03_anomalies"),
        "drift": _q(con, "04_drift"),
        "commitments": _q(con, "05_commitments", discount=SP_DISCOUNT),
    }
    con.register("incidents", out["anomalies"])
    out["idle"] = _q(con, "06_idle")
    out["accrual"] = _q(con, "07_accrual", cutoff=ACCRUAL_CUTOFF_DAY)
    return out
