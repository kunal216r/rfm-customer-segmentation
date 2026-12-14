"""
End-to-end runner for the RFM segmentation project.

Stages
------
1  data      generate the synthetic retail dataset (skipped if it exists)
2  python    score RFM in pandas and export the analysis tables
3  sql       rebuild the SQLite warehouse and validate SQL vs Python parity
4  excel     build the 7-sheet formatted workbook
5  charts    render the PNG chart pack and dashboard mock

Run:
    python src/run_all.py                 # reuse existing data
    python src/run_all.py --regenerate    # rebuild the synthetic data first
    python src/run_all.py --skip-sql      # pandas + Excel + charts only

The script stops on the first failing stage and exits non-zero, so it is safe
to use as a build step.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import pandas as pd  # noqa: E402

import build_charts  # noqa: E402
import build_excel  # noqa: E402
import generate_data  # noqa: E402
import rfm  # noqa: E402
import run_sql  # noqa: E402

DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
TX_PATH = DATA_DIR / "transactions.csv"
CUSTOMERS_PATH = DATA_DIR / "customers.csv"
XLSX_PATH = OUTPUT_DIR / "RFM_Customer_Segmentation.xlsx"

SNAPSHOT = "2026-12-01"


def banner(step: int, total: int, title: str) -> None:
    print()
    print(f"[{step}/{total}] {title}")
    print("-" * 64)


def stage_data(regenerate: bool) -> None:
    fresh = not (TX_PATH.exists() and CUSTOMERS_PATH.exists())
    if fresh or regenerate:
        tx, customers = generate_data.generate(customers=4000, seed=42)
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tx.to_csv(TX_PATH, index=False, date_format="%Y-%m-%d")
        customers.to_csv(CUSTOMERS_PATH, index=False, date_format="%Y-%m-%d")
        print(f"Generated {len(customers):,} customers, {tx['order_id'].nunique():,} orders")
    else:
        print(f"Using existing data: {TX_PATH.name} / {CUSTOMERS_PATH.name}")
    tx = pd.read_csv(TX_PATH, parse_dates=["order_date"])
    print(f"Transactions: {len(tx):,} lines  |  "
          f"window {tx['order_date'].min():%Y-%m-%d} -> {tx['order_date'].max():%Y-%m-%d}")


def stage_python(snapshot: str) -> dict:
    tx = pd.read_csv(TX_PATH, parse_dates=["order_date"])
    customers = (pd.read_csv(CUSTOMERS_PATH, parse_dates=["signup_date"])
                 if CUSTOMERS_PATH.exists() else None)
    _, summary, kpis = rfm.run(tx, customers, pd.Timestamp(snapshot), OUTPUT_DIR)
    print(f"Snapshot        : {kpis['snapshot_date']}")
    print(f"Customers       : {kpis['customers']:,}")
    print(f"Revenue         : ${kpis['revenue']:,.0f}")
    print(f"Champions       : {kpis['champions_customers']:,} customers, "
          f"{kpis['champions_revenue_share']:.1%} of revenue")
    print(f"Revenue at risk : ${kpis['revenue_at_risk']:,.0f} "
          f"({kpis['revenue_at_risk_share']:.1%})")
    print(f"CSV/JSON tables : {len(summary)} segments exported to outputs/")
    return kpis


def stage_sql(snapshot: str) -> dict:
    checks = run_sql.run(snapshot=snapshot)
    if checks.get("status") != "PASS":
        raise SystemExit("SQL parity validation failed - see outputs/validation.json")
    print(f"Parity          : {checks['segment_match_rate']:.2%} "
          f"({checks['segment_mismatches']} segment mismatches)")
    return checks


def stage_excel() -> Path:
    path = build_excel.build()
    print(f"Workbook        : {path.name}  ({path.stat().st_size / 1024:.0f} KB)")

    from openpyxl import load_workbook

    wb = load_workbook(path)
    expected = {"Start Here", "Dashboard", "RFM Customers", "Segment Summary",
                "Score Matrix", "Playbook", "Transactions"}
    missing = expected.difference(wb.sheetnames)
    if missing:
        raise SystemExit(f"Workbook is missing sheets: {sorted(missing)}")
    charts = sum(len(ws._charts) for ws in wb.worksheets)
    print(f"Sheets          : {len(wb.sheetnames)}  |  charts: {charts}  |  "
          f"tables: {sorted(t for ws in wb.worksheets for t in ws.tables)}")
    return path


def stage_charts() -> list[Path]:
    paths = build_charts.build()
    for path in paths:
        print(f"Chart           : {path.name}  ({path.stat().st_size / 1024:.0f} KB)")
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the whole RFM segmentation project.")
    parser.add_argument("--snapshot", default=SNAPSHOT,
                        help="Snapshot date used for recency (default 2026-12-01)")
    parser.add_argument("--regenerate", action="store_true",
                        help="Regenerate the synthetic dataset before scoring")
    parser.add_argument("--skip-data", action="store_true", help="Skip the data stage")
    parser.add_argument("--skip-sql", action="store_true", help="Skip the SQL warehouse stage")
    parser.add_argument("--skip-excel", action="store_true", help="Skip the Excel workbook stage")
    parser.add_argument("--skip-charts", action="store_true", help="Skip the chart pack stage")
    args = parser.parse_args()

    started = time.perf_counter()
    total = 5
    print("RFM Customer Segmentation - full pipeline")
    print(f"Project : {PROJECT_ROOT}")

    if not args.skip_data:
        banner(1, total, "DATA - synthetic retail dataset")
        stage_data(args.regenerate)

    banner(2, total, "PYTHON - RFM scoring and exports")
    kpis = stage_python(args.snapshot)

    if not args.skip_sql:
        banner(3, total, "SQL - SQLite warehouse and parity check")
        stage_sql(args.snapshot)

    if not args.skip_excel:
        banner(4, total, "EXCEL - formatted workbook")
        stage_excel()

    if not args.skip_charts:
        banner(5, total, "CHARTS - PNG chart pack")
        stage_charts()

    elapsed = time.perf_counter() - started
    print()
    print("=" * 64)
    print(f"DONE in {elapsed:.1f}s")
    print(f"Headline: {kpis['customers']:,} customers | "
          f"${kpis['revenue']:,.0f} revenue | "
          f"{kpis['top_segment_by_revenue']} = {kpis['top_segment_revenue_share']:.1%} of revenue")
    print(f"Outputs : {OUTPUT_DIR}")
    print("=" * 64)


if __name__ == "__main__":
    main()
