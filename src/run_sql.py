"""
Run the SQL RFM pipeline and validate it against the Python results.

Builds outputs/rfm.db (SQLite), applies sql/rfm_pipeline_sqlite.sql, exports
the SQL outputs to outputs/sql/ and writes outputs/validation.json.

Run:
    python src/run_sql.py
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
SQL_DIR = PROJECT_ROOT / "sql"


def build_database(db_path: Path, fact_csv: Path) -> None:
    if db_path.exists():
        db_path.unlink()
    fact = pd.read_csv(fact_csv, parse_dates=["order_date"])
    fact["order_date"] = fact["order_date"].dt.strftime("%Y-%m-%d")
    with sqlite3.connect(db_path) as con:
        fact.to_sql("fact_sales", con, index=False, if_exists="replace")


def apply_pipeline(con: sqlite3.Connection, sql_path: Path, snapshot: str) -> None:
    script = sql_path.read_text(encoding="utf-8")
    script = re.sub(
        r"(INSERT INTO params \(snapshot_date\) VALUES \(')[^']+('\);)",
        rf"\g<1>{snapshot}\g<2>",
        script,
        count=1,
    )
    con.executescript(script)


def validate(py_path: Path, sql_df: pd.DataFrame, outdir: Path) -> dict:
    py = pd.read_csv(py_path)
    merged = py.merge(
        sql_df,
        on="customer_id",
        suffixes=("_py", "_sql"),
        validate="one_to_one",
    )
    checks = {
        "python_customers": int(len(py)),
        "sql_customers": int(len(sql_df)),
        "python_revenue": round(float(py["monetary"].sum()), 2),
        "sql_revenue": round(float(sql_df["monetary"].sum()), 2),
        "recency_match_rate": round(float((merged["recency_days_py"] == merged["recency_days_sql"]).mean()), 6),
        "frequency_match_rate": round(float((merged["frequency_py"] == merged["frequency_sql"]).mean()), 6),
        "monetary_match_rate": round(float(
            ((merged["monetary_py"] - merged["monetary_sql"]).abs() < 0.011).mean()
        ), 6),
        "r_score_match_rate": round(float((merged["R_score"] == merged["r_score"]).mean()), 6),
        "f_score_match_rate": round(float((merged["F_score"] == merged["f_score"]).mean()), 6),
        "m_score_match_rate": round(float((merged["M_score"] == merged["m_score"]).mean()), 6),
        "segment_match_rate": round(float((merged["segment_py"] == merged["segment_sql"]).mean()), 6),
        "segment_mismatches": int((merged["segment_py"] != merged["segment_sql"]).sum()),
    }
    checks["status"] = "PASS" if all(
        checks[k] == 1.0 for k in ("recency_match_rate", "frequency_match_rate",
                                   "monetary_match_rate", "r_score_match_rate",
                                   "f_score_match_rate", "m_score_match_rate",
                                   "segment_match_rate")
    ) else "REVIEW"
    checks["checked_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    with open(outdir / "validation.json", "w", encoding="utf-8") as fh:
        json.dump(checks, fh, indent=2)
    return checks


def run(db_path: Path = OUTPUT_DIR / "rfm.db",
        fact_csv: Path = OUTPUT_DIR / "fact_sales.csv",
        sql_path: Path = SQL_DIR / "rfm_pipeline_sqlite.sql",
        outdir: Path = OUTPUT_DIR,
        snapshot: str = "2026-12-01") -> dict:
    outdir.mkdir(parents=True, exist_ok=True)
    sql_out = outdir / "sql"
    sql_out.mkdir(exist_ok=True)

    build_database(db_path, fact_csv)
    with sqlite3.connect(db_path) as con:
        apply_pipeline(con, sql_path, snapshot)

        segments = pd.read_sql_query("SELECT * FROM v_rfm_segments ORDER BY customer_id", con)
        summary = pd.read_sql_query(
            "SELECT * FROM v_segment_summary ORDER BY revenue DESC", con
        )

    segments.to_csv(sql_out / "sql_rfm_scored.csv", index=False)
    summary.to_csv(sql_out / "sql_segment_summary.csv", index=False)

    checks = validate(outdir / "rfm_scored.csv", segments, outdir)
    checks["database"] = db_path.name
    with open(outdir / "validation.json", "w", encoding="utf-8") as fh:
        json.dump(checks, fh, indent=2)

    print(f"SQLite database : {db_path}")
    print(f"SQL customers   : {checks['sql_customers']:,}")
    print(f"SQL revenue     : ${checks['sql_revenue']:,.0f}")
    print(f"Segment parity  : {checks['segment_match_rate']:.2%} "
          f"({checks['segment_mismatches']} mismatches)")
    print(f"Validation      : {checks['status']}")
    return checks


def main() -> None:
    parser = argparse.ArgumentParser(description="Run and validate the SQL RFM pipeline.")
    parser.add_argument("--snapshot", default="2026-12-01")
    args = parser.parse_args()
    run(snapshot=args.snapshot)


if __name__ == "__main__":
    main()
