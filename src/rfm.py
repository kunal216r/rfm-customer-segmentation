"""
RFM segmentation engine.

Recency  - days since the customer's last order (lower is better)
Frequency- number of distinct orders in the analysis window (higher is better)
Monetary - total net revenue in the analysis window (higher is better)

Each metric is scored into quintiles 1-5 (5 = best) and the R/F pair is mapped
to one of 11 actionable segments. Monetary value sets the value tier and the
VIP flag but does not change the behavioural segment, so a high-spend customer
who is going quiet still lands in "At Risk".

Run:
    python src/rfm.py
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "outputs"

SNAPSHOT_DATE = pd.Timestamp("2026-12-01")

# ---------------------------------------------------------------------------
# Segment definitions
# ---------------------------------------------------------------------------
SEGMENT_GRID: dict[tuple[int, int], str] = {
    # Recency 5 (most recent)
    (5, 1): "New Customers",
    (5, 2): "New Customers",
    (5, 3): "Potential Loyalist",
    (5, 4): "Loyal Customers",
    (5, 5): "Champions",
    # Recency 4
    (4, 1): "Promising",
    (4, 2): "Potential Loyalist",
    (4, 3): "Potential Loyalist",
    (4, 4): "Loyal Customers",
    (4, 5): "Champions",
    # Recency 3
    (3, 1): "About to Sleep",
    (3, 2): "Customers Needing Attention",
    (3, 3): "Customers Needing Attention",
    (3, 4): "Loyal Customers",
    (3, 5): "Champions",
    # Recency 2
    (2, 1): "Hibernating",
    (2, 2): "Hibernating",
    (2, 3): "At Risk",
    (2, 4): "At Risk",
    (2, 5): "Cannot Lose Them",
    # Recency 1 (least recent)
    (1, 1): "Lost",
    (1, 2): "Lost",
    (1, 3): "Lost",
    (1, 4): "Cannot Lose Them",
    (1, 5): "Cannot Lose Them",
}

SEGMENT_ORDER = [
    "Champions", "Loyal Customers", "Potential Loyalist", "New Customers",
    "Promising", "Customers Needing Attention", "About to Sleep", "At Risk",
    "Cannot Lose Them", "Hibernating", "Lost",
]

# budget_share values sum to 100 (percent of retention budget)
# expected_lift values are ILLUSTRATIVE planning assumptions, not measured results.
PLAYBOOK: dict[str, dict] = {
    "Champions": dict(
        priority=1, color_hex="#0F2B46", objective="Protect & amplify advocacy",
        recommended_action="VIP loyalty tier, early access to launches, referral programme. Do not discount.",
        offer="Exclusive previews, double loyalty points, referral credit",
        recommended_channel="Email + app push + community", cadence="Weekly",
        budget_share=10, expected_lift=0.04, kpi="12-month retention & referral rate",
        avoid="Blanket discounts that erode margin",
    ),
    "Loyal Customers": dict(
        priority=2, color_hex="#0FA3A3", objective="Grow basket size & frequency",
        recommended_action="Cross-sell bundles, membership upsell, personalised replenishment reminders.",
        offer="Bundle & save 10%, tiered loyalty bonus",
        recommended_channel="Email + mobile app", cadence="Bi-weekly",
        budget_share=15, expected_lift=0.07, kpi="AOV and orders per customer",
        avoid="One-size-fits-all mass campaigns",
    ),
    "Potential Loyalist": dict(
        priority=3, color_hex="#3E9E8F", objective="Convert to habit",
        recommended_action="Loyalty programme enrolment, category education, 2nd/3rd purchase nudge.",
        offer="Join loyalty = 15% off next 2 orders",
        recommended_channel="Email + SMS", cadence="Every 2 weeks",
        budget_share=12, expected_lift=0.12, kpi="2nd purchase rate within 60 days",
        avoid="Offering the deepest discount too early",
    ),
    "New Customers": dict(
        priority=2, color_hex="#5B8FF9", objective="Activate the first repeat purchase",
        recommended_action="Welcome journey, onboarding content, first-repeat incentive in the first 30 days.",
        offer="15% off 2nd order within 30 days",
        recommended_channel="Email + SMS + onboarding", cadence="Days 0, 3, 7, 21",
        budget_share=10, expected_lift=0.15, kpi="30-day repeat purchase rate",
        avoid="Silence after the first order",
    ),
    "Promising": dict(
        priority=3, color_hex="#7C6FE8", objective="Build a buying habit",
        recommended_action="Category discovery, bestseller recommendations, time-limited incentive.",
        offer="Free shipping over threshold + 10% category offer",
        recommended_channel="Email + paid retargeting", cadence="Every 3 weeks",
        budget_share=8, expected_lift=0.10, kpi="Orders per customer (next 90 days)",
        avoid="Discounting before demonstrating value",
    ),
    "Customers Needing Attention": dict(
        priority=4, color_hex="#F2A93B", objective="Re-engage before they drift",
        recommended_action="Personalised recommendations, feedback survey, medium-strength win-back offer.",
        offer="10% win-back + free returns",
        recommended_channel="Email + paid social", cadence="Every 2 weeks",
        budget_share=8, expected_lift=0.08, kpi="90-day reactivation rate",
        avoid="Ignoring them until they are lost",
    ),
    "About to Sleep": dict(
        priority=4, color_hex="#D9B45B", objective="Prevent silent churn",
        recommended_action="Reactivation test, new-arrivals content, short survey to learn the blocker.",
        offer="12% off + free shipping",
        recommended_channel="Email + SMS", cadence="Every 3 weeks",
        budget_share=10, expected_lift=0.06, kpi="90-day reactivation rate",
        avoid="Sending the same campaign as active buyers",
    ),
    "At Risk": dict(
        priority=3, color_hex="#E4572E", objective="Win back high past value",
        recommended_action="Strong win-back offer plus social proof; call high-value customers personally.",
        offer="20% off next order, expires in 14 days",
        recommended_channel="Email + phone (high value)", cadence="2 attempts, 10 days apart",
        budget_share=10, expected_lift=0.09, kpi="Revenue recovered per 100 customers",
        avoid="Reactivating without a reason to return",
    ),
    "Cannot Lose Them": dict(
        priority=1, color_hex="#B3123E", objective="Save the relationship",
        recommended_action="Personal outreach, executive sponsor for top accounts, bespoke retention offer.",
        offer="Bespoke VIP offer + service recovery",
        recommended_channel="Phone + email + account manager", cadence="Personal, within 7 days",
        budget_share=9, expected_lift=0.12, kpi="Revenue retained",
        avoid="Automated-only outreach for top accounts",
    ),
    "Hibernating": dict(
        priority=5, color_hex="#8A94A6", objective="Low-cost reactivation",
        recommended_action="Seasonal catalogue, low-cost retargeting, preference-centre update.",
        offer="Seasonal sale access, no deep discount",
        recommended_channel="Programmatic + email", cadence="Quarterly",
        budget_share=5, expected_lift=0.04, kpi="Cost per reactivation",
        avoid="Expensive 1:1 outreach",
    ),
    "Lost": dict(
        priority=5, color_hex="#C7CDD6", objective="Suppress & recycle cheaply",
        recommended_action="Suppress from paid media; low-cost quarterly win-back only.",
        offer="Last-chance 25% off or survey incentive",
        recommended_channel="Email only", cadence="Quarterly",
        budget_share=3, expected_lift=0.02, kpi="Cost per recovered customer",
        avoid="Spending acquisition-level budget on lost customers",
    ),
}

AT_RISK_SEGMENTS = {"At Risk", "Cannot Lose Them", "Customers Needing Attention", "About to Sleep"}


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------
def _quintile(series: pd.Series) -> pd.Series:
    """NTILE(5) equivalent: equal-sized buckets, ties broken by row order."""
    ranks = series.rank(method="first", ascending=True)
    return (pd.qcut(ranks, 5, labels=False) + 1).astype(int)


def score_rfm(base: pd.DataFrame) -> pd.DataFrame:
    """Add R/F/M scores, combined score, segment and value tier."""
    out = base.copy()
    out = out.sort_values("customer_id").reset_index(drop=True)

    out["R_score"] = 6 - _quintile(out["recency_days"])
    out["F_score"] = _quintile(out["frequency"])
    out["M_score"] = _quintile(out["monetary"])

    out["rfm_score"] = (
        out["R_score"].astype(str) + out["F_score"].astype(str) + out["M_score"].astype(str)
    )
    out["rfm_sum"] = out[["R_score", "F_score", "M_score"]].sum(axis=1)
    out["segment"] = [
        SEGMENT_GRID[(int(r), int(f))]
        for r, f in zip(out["R_score"], out["F_score"])
    ]
    out["value_tier"] = np.select(
        [out["M_score"] >= 4, out["M_score"] == 3],
        ["High", "Medium"],
        default="Low",
    )
    out["is_vip"] = (out["M_score"] == 5) & (out["F_score"] >= 4) & (out["R_score"] >= 3)
    return out


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------
def build_rfm(transactions: pd.DataFrame, customers: pd.DataFrame | None = None,
              snapshot: pd.Timestamp = SNAPSHOT_DATE) -> tuple[pd.DataFrame, dict]:
    tx = transactions.copy()
    tx["order_date"] = pd.to_datetime(tx["order_date"])

    if customers is not None:
        demo_cols = ["customer_id", "customer_name", "country", "gender", "age_band",
                     "acquisition_channel", "email_opt_in", "loyalty_member", "signup_date"]
        demo = customers[demo_cols].copy()
        demo["signup_date"] = pd.to_datetime(demo["signup_date"])
    else:
        demo = tx[["customer_id", "customer_name", "country", "gender", "age_band",
                   "acquisition_channel", "email_opt_in", "loyalty_member"]].drop_duplicates("customer_id")
        demo["signup_date"] = pd.NaT

    agg = (
        tx.groupby("customer_id", as_index=False)
        .agg(
            first_purchase=("order_date", "min"),
            last_purchase=("order_date", "max"),
            frequency=("order_id", "nunique"),
            monetary=("revenue", "sum"),
            units=("quantity", "sum"),
            line_items=("order_line_id", "count"),
            avg_discount=("discount_pct", "mean"),
            avg_order_value=("revenue", lambda s: s.sum() / tx.loc[s.index, "order_id"].nunique()),
        )
    )
    agg["monetary"] = agg["monetary"].round(2)
    agg["avg_order_value"] = agg["avg_order_value"].round(2)
    agg["avg_discount"] = agg["avg_discount"].round(3)
    agg["recency_days"] = (snapshot - agg["last_purchase"]).dt.days
    agg["tenure_days"] = (snapshot - agg["first_purchase"]).dt.days.clip(lower=1)
    agg["avg_days_between_orders"] = np.where(
        agg["frequency"] > 1,
        ((agg["last_purchase"] - agg["first_purchase"]).dt.days / (agg["frequency"] - 1)).round(1),
        np.nan,
    )
    agg["monetary_per_active_day"] = (agg["monetary"] / agg["tenure_days"]).round(2)

    channel_mode = (
        tx.groupby(["customer_id", "channel"]).size().reset_index(name="n")
        .sort_values(["customer_id", "n", "channel"], ascending=[True, False, True])
        .drop_duplicates("customer_id")[["customer_id", "channel"]]
        .rename(columns={"channel": "preferred_channel"})
    )
    cat_mode = (
        tx.groupby(["customer_id", "category"]).size().reset_index(name="n")
        .sort_values(["customer_id", "n", "category"], ascending=[True, False, True])
        .drop_duplicates("customer_id")[["customer_id", "category"]]
        .rename(columns={"category": "favourite_category"})
    )

    base = agg.merge(demo, on="customer_id", how="left").merge(channel_mode, on="customer_id", how="left").merge(cat_mode, on="customer_id", how="left")
    base = score_rfm(base)

    playbook = pd.DataFrame([
        {"segment": seg, **vals} for seg, vals in PLAYBOOK.items()
    ])
    playbook["segment_order"] = playbook["segment"].map({s: i + 1 for i, s in enumerate(SEGMENT_ORDER)})
    rfm = base.merge(playbook, on="segment", how="left")
    rfm["segment_order"] = rfm["segment_order"].astype(int)
    rfm["revenue_at_risk"] = np.where(rfm["segment"].isin(AT_RISK_SEGMENTS), rfm["monetary"], 0.0)
    rfm["priority"] = rfm["priority"].astype(int)
    rfm["email_opt_in"] = rfm["email_opt_in"].astype(bool)
    rfm["loyalty_member"] = rfm["loyalty_member"].astype(bool)
    rfm = rfm.sort_values(["segment_order", "monetary"], ascending=[True, False]).reset_index(drop=True)

    kpis = build_kpis(rfm, tx, snapshot)
    return rfm, kpis


def build_kpis(rfm: pd.DataFrame, tx: pd.DataFrame, snapshot: pd.Timestamp) -> dict:
    revenue = float(rfm["monetary"].sum())
    orders = int(rfm["frequency"].sum())
    champions = rfm[rfm["segment"] == "Champions"]
    at_risk = rfm[rfm["revenue_at_risk"] > 0]
    by_rev = rfm.groupby("segment")["monetary"].sum().sort_values(ascending=False)
    return {
        "snapshot_date": snapshot.strftime("%Y-%m-%d"),
        "customers": int(len(rfm)),
        "orders": orders,
        "line_items": int(len(tx)),
        "revenue": round(revenue, 2),
        "avg_order_value": round(revenue / orders, 2) if orders else 0,
        "avg_orders_per_customer": round(orders / len(rfm), 2),
        "avg_recency_days": round(float(rfm["recency_days"].mean()), 1),
        "median_recency_days": int(rfm["recency_days"].median()),
        "champions_customers": int(len(champions)),
        "champions_revenue": round(float(champions["monetary"].sum()), 2),
        "champions_revenue_share": round(float(champions["monetary"].sum()) / revenue, 4),
        "revenue_at_risk": round(float(at_risk["monetary"].sum()), 2),
        "revenue_at_risk_share": round(float(at_risk["monetary"].sum()) / revenue, 4),
        "at_risk_customers": int(len(at_risk)),
        "top_segment_by_revenue": str(by_rev.index[0]),
        "top_segment_revenue_share": round(float(by_rev.iloc[0]) / revenue, 4),
        "vip_customers": int(rfm["is_vip"].sum()),
        "email_opt_in_share": round(float(rfm["email_opt_in"].mean()), 4),
    }


def segment_summary(rfm: pd.DataFrame) -> pd.DataFrame:
    total_rev = rfm["monetary"].sum()
    total_cust = len(rfm)
    summary = (
        rfm.groupby("segment", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            revenue=("monetary", "sum"),
            avg_recency_days=("recency_days", "mean"),
            median_recency_days=("recency_days", "median"),
            avg_frequency=("frequency", "mean"),
            avg_monetary=("monetary", "mean"),
            median_monetary=("monetary", "median"),
            avg_order_value=("avg_order_value", "mean"),
            revenue_at_risk=("revenue_at_risk", "sum"),
            priority=("priority", "first"),
            color_hex=("color_hex", "first"),
            budget_share=("budget_share", "first"),
            expected_lift=("expected_lift", "first"),
            objective=("objective", "first"),
            recommended_action=("recommended_action", "first"),
            offer=("offer", "first"),
            recommended_channel=("recommended_channel", "first"),
            cadence=("cadence", "first"),
            kpi=("kpi", "first"),
            segment_order=("segment_order", "first"),
        )
        .sort_values("segment_order")
        .reset_index(drop=True)
    )
    summary["customer_share"] = summary["customers"] / total_cust
    summary["revenue_share"] = summary["revenue"] / total_rev
    summary["revenue_per_customer"] = summary["revenue"] / summary["customers"]
    summary["projected_lift_value"] = (summary["revenue"] * summary["expected_lift"]).round(0)
    numeric = ["revenue", "avg_recency_days", "avg_frequency", "avg_monetary", "avg_order_value",
               "revenue_at_risk", "revenue_per_customer"]
    summary[numeric] = summary[numeric].round(2)
    summary["median_recency_days"] = summary["median_recency_days"].astype(int)
    return summary


def score_matrices(rfm: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    counts = (
        rfm.pivot_table(index="R_score", columns="F_score", values="customer_id",
                        aggfunc="count", fill_value=0)
        .reindex(index=[5, 4, 3, 2, 1], columns=[1, 2, 3, 4, 5], fill_value=0)
    )
    revenue = (
        rfm.pivot_table(index="R_score", columns="F_score", values="monetary",
                        aggfunc="sum", fill_value=0)
        .reindex(index=[5, 4, 3, 2, 1], columns=[1, 2, 3, 4, 5], fill_value=0)
        .round(2)
    )
    return counts, revenue


def build_dim_date(start: str = "2023-01-01", end: str = "2026-12-31") -> pd.DataFrame:
    dates = pd.date_range(start, end, freq="D")
    df = pd.DataFrame({"Date": dates})
    df["Year"] = df["Date"].dt.year
    df["Quarter"] = "Q" + df["Date"].dt.quarter.astype(str)
    df["Month"] = df["Date"].dt.month
    df["MonthName"] = df["Date"].dt.strftime("%b")
    df["MonthYear"] = df["Date"].dt.strftime("%b %Y")
    df["MonthYearSort"] = df["Date"].dt.year * 100 + df["Date"].dt.month
    df["Weekday"] = df["Date"].dt.strftime("%a")
    df["WeekdayNum"] = df["Date"].dt.day_of_week + 1
    df["IsWeekend"] = df["WeekdayNum"] >= 6
    df["DayOfMonth"] = df["Date"].dt.day
    df["WeekOfYear"] = df["Date"].dt.isocalendar().week.astype(int)
    return df


def export_all(rfm: pd.DataFrame, summary: pd.DataFrame, counts: pd.DataFrame,
               revenue_matrix: pd.DataFrame, kpis: dict, tx: pd.DataFrame,
               outdir: Path = OUTPUT_DIR) -> None:
    outdir.mkdir(parents=True, exist_ok=True)

    dim_customer_cols = [
        "customer_id", "customer_name", "country", "gender", "age_band",
        "acquisition_channel", "email_opt_in", "loyalty_member", "signup_date",
        "first_purchase", "last_purchase", "recency_days", "frequency", "monetary",
        "avg_order_value", "R_score", "F_score", "M_score", "rfm_score", "rfm_sum",
        "segment", "value_tier", "priority", "is_vip", "favourite_category",
        "preferred_channel", "avg_days_between_orders", "monetary_per_active_day",
        "recommended_action", "offer", "recommended_channel", "cadence", "budget_share",
        "revenue_at_risk", "segment_order",
    ]
    dim_customer = rfm[dim_customer_cols].sort_values("customer_id")
    dim_customer.to_csv(outdir / "dim_customer.csv", index=False, date_format="%Y-%m-%d")

    rfm.to_csv(outdir / "rfm_scored.csv", index=False, date_format="%Y-%m-%d")
    summary.to_csv(outdir / "segment_summary.csv", index=False)

    counts.to_csv(outdir / "score_matrix_counts.csv")
    revenue_matrix.to_csv(outdir / "score_matrix_revenue.csv")

    playbook = pd.DataFrame([
        {"segment": seg, "segment_order": i + 1, **vals} for i, (seg, vals) in enumerate(PLAYBOOK.items())
    ]).sort_values("segment_order")
    playbook.to_csv(outdir / "segment_playbook.csv", index=False)

    fact_cols = ["order_id", "order_line_id", "order_date", "customer_id", "product_id",
                 "product_name", "category", "channel", "quantity", "unit_price",
                 "discount_pct", "revenue", "country"]
    tx[fact_cols].to_csv(outdir / "fact_sales.csv", index=False, date_format="%Y-%m-%d")

    dim_segment = playbook.copy()
    dim_segment = dim_segment.rename(columns={"color": "color_hex"}) if "color" in dim_segment else dim_segment
    dim_segment.to_csv(outdir / "dim_segment.csv", index=False)

    build_dim_date().to_csv(outdir / "dim_date.csv", index=False, date_format="%Y-%m-%d")

    metadata = {
        "snapshot_date": kpis["snapshot_date"],
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "customers": kpis["customers"],
        "orders": kpis["orders"],
        "revenue": kpis["revenue"],
        "python": ".".join(map(str, __import__("sys").version_info[:3])),
        "pandas": pd.__version__,
        "numpy": np.__version__,
    }
    (outdir / "run_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (outdir / "kpis.json").write_text(json.dumps(kpis, indent=2), encoding="utf-8")


def run(transactions: pd.DataFrame, customers: pd.DataFrame | None = None,
        snapshot: pd.Timestamp = SNAPSHOT_DATE, outdir: Path = OUTPUT_DIR):
    rfm, kpis = build_rfm(transactions, customers, snapshot)
    summary = segment_summary(rfm)
    counts, revenue_matrix = score_matrices(rfm)
    export_all(rfm, summary, counts, revenue_matrix, kpis, transactions, outdir)
    return rfm, summary, kpis


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute RFM segments.")
    parser.add_argument("--input", type=Path, default=DATA_DIR / "transactions.csv")
    parser.add_argument("--customers", type=Path, default=DATA_DIR / "customers.csv")
    parser.add_argument("--snapshot", default=str(SNAPSHOT_DATE.date()))
    parser.add_argument("--outdir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()

    tx = pd.read_csv(args.input, parse_dates=["order_date"])
    customers = pd.read_csv(args.customers, parse_dates=["signup_date"]) if args.customers.exists() else None
    rfm, summary, kpis = run(tx, customers, pd.Timestamp(args.snapshot), args.outdir)

    print(f"Snapshot      : {kpis['snapshot_date']}")
    print(f"Customers     : {kpis['customers']:,}")
    print(f"Revenue       : ${kpis['revenue']:,.0f}")
    print(f"Top segment   : {kpis['top_segment_by_revenue']} "
          f"({kpis['top_segment_revenue_share']:.1%} of revenue)")
    print(f"Revenue at risk: ${kpis['revenue_at_risk']:,.0f} "
          f"({kpis['revenue_at_risk_share']:.1%})")
    print()
    display = summary[["segment", "customers", "customer_share", "revenue",
                       "revenue_share", "avg_recency_days", "avg_frequency", "avg_monetary"]].copy()
    display["customer_share"] = (display["customer_share"] * 100).round(1)
    display["revenue_share"] = (display["revenue_share"] * 100).round(1)
    print(display.to_string(index=False, formatters={
        "revenue": "${:,.0f}".format,
        "avg_monetary": "${:,.0f}".format,
        "avg_recency_days": "{:.0f}".format,
        "avg_frequency": "{:.1f}".format,
    }))
    print(f"\nOutputs written to {args.outdir}")


if __name__ == "__main__":
    main()
