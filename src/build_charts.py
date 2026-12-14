"""
Render the chart pack and a dashboard mock from the RFM outputs.

Creates outputs/charts/*.png:
  01_segment_value.png        revenue vs customer/revenue share by segment
  02_rfm_heatmap.png          R x F heatmaps for customers and revenue
  03_segment_map.png          customer share vs revenue share bubble map
  04_recency_monetary.png     recency vs monetary scatter by segment
  05_dashboard_preview.png    16:9 executive dashboard mock (Power BI layout reference)

Run:
    python src/build_charts.py
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import ticker
from matplotlib.patches import Patch

matplotlib.use("Agg")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "outputs"
CHART_DIR = OUTPUT_DIR / "charts"

# ---------------------------------------------------------------------------
# Design system (mirrors the Excel workbook and the Power BI theme)
# ---------------------------------------------------------------------------
FONT = "Segoe UI"
NAVY = "#0F2B46"
TEAL = "#0FA3A3"
AMBER = "#F2A93B"
CORAL = "#E4572E"
CRIMSON = "#B3123E"
INK = "#1B2A3A"
MUTED = "#5B6B7B"
GRID = "#D9E2EC"
LIGHT = "#F4F7FA"
PALE = "#EAF1F6"
WHITE = "#FFFFFF"

plt.rcParams.update({
    "font.family": [FONT, "DejaVu Sans"],
    "font.size": 9.5,
    "text.color": INK,
    "axes.labelcolor": MUTED,
    "axes.edgecolor": GRID,
    "axes.titlecolor": NAVY,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.6,
    "grid.alpha": 0.7,
    "figure.facecolor": WHITE,
    "axes.facecolor": WHITE,
    "savefig.facecolor": WHITE,
    "text.parse_math": False,
})


def money(value: float) -> str:
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:,.2f}M"
    if abs(value) >= 1_000:
        return f"${value / 1_000:,.0f}K"
    return f"${value:,.0f}"


def pct(value: float, digits: int = 1) -> str:
    return f"{value * 100:.{digits}f}%"


def load():
    kpis = json.loads((OUTPUT_DIR / "kpis.json").read_text(encoding="utf-8"))
    summary = pd.read_csv(OUTPUT_DIR / "segment_summary.csv")
    summary = summary.sort_values("revenue", ascending=False).reset_index(drop=True)
    rfm = pd.read_csv(OUTPUT_DIR / "dim_customer.csv")
    counts = pd.read_csv(OUTPUT_DIR / "score_matrix_counts.csv", index_col=0)
    revenue = pd.read_csv(OUTPUT_DIR / "score_matrix_revenue.csv", index_col=0)
    return kpis, summary, rfm, counts, revenue


def annotate_bars(ax, values, labels, pad_frac=0.01):
    span = max(values) * pad_frac + 1e-9
    for patch, text in zip(ax.patches, labels):
        width = patch.get_width()
        ax.text(width + span, patch.get_y() + patch.get_height() / 2, text,
                va="center", ha="left", fontsize=8.5, color=INK)


# ---------------------------------------------------------------------------
# 1. Segment value: revenue and share of customers vs share of revenue
# ---------------------------------------------------------------------------
def chart_segment_value(summary: pd.DataFrame, path: Path) -> None:
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(13, 6.2), gridspec_kw={"width_ratios": [1.25, 1]}
    )
    fig.subplots_adjust(left=0.19, right=0.95, top=0.86, bottom=0.11, wspace=0.55)

    y = np.arange(len(summary))
    colors = summary["color_hex"].tolist()

    ax1.barh(y, summary["revenue"], color=colors, height=0.68, zorder=3)
    ax1.set_yticks(y)
    ax1.set_yticklabels(summary["segment"], fontsize=9)
    ax1.invert_yaxis()
    ax1.set_xlim(0, summary["revenue"].max() * 1.24)
    ax1.xaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: money(v)))
    ax1.grid(axis="x", zorder=0)
    ax1.set_axisbelow(True)
    ax1.set_title("Revenue by segment", loc="left", fontsize=12, fontweight="bold", pad=14)
    annotate_bars(ax1, summary["revenue"], [money(v) for v in summary["revenue"]])
    ax1.set_xlabel("")

    # Paired dots: customer share vs revenue share
    for i, row in summary.iterrows():
        ax2.plot([row["customer_share"], row["revenue_share"]], [i, i],
                 color=GRID, linewidth=2, zorder=1, solid_capstyle="round")
    ax2.scatter(summary["customer_share"], y, s=52, color=TEAL, zorder=3, label="% of customers")
    ax2.scatter(summary["revenue_share"], y, s=52, color=NAVY, zorder=3, label="% of revenue")
    ax2.set_yticks(y)
    ax2.set_yticklabels([])
    ax2.invert_yaxis()
    ax2.grid(axis="x", zorder=0)
    ax2.set_axisbelow(True)
    ax2.xaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: pct(v, 0)))
    ax2.set_xlim(-0.005, max(summary["revenue_share"].max(), summary["customer_share"].max()) * 1.18)
    ax2.set_title("Share of customers vs share of revenue", loc="left",
                  fontsize=12, fontweight="bold", pad=14)
    ax2.legend(loc="lower right", frameon=False, fontsize=8.5, handletextpad=0.4)
    for i, row in summary.iterrows():
        high = max(row["customer_share"], row["revenue_share"])
        ax2.text(high + 0.008, i, pct(row["revenue_share"]) if row["revenue_share"] > row["customer_share"]
                 else pct(row["customer_share"]), va="center", fontsize=7.5, color=MUTED)

    fig.suptitle("Where the revenue sits", x=0.04, y=0.97, ha="left",
                 fontsize=16, fontweight="bold", color=NAVY)
    fig.text(0.04, 0.915,
             "Champions are 12.9% of customers but 37.2% of revenue; Lost and Hibernating hold a quarter of the base "
             "and little of the value.",
             fontsize=9.5, color=MUTED)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 2. RFM heatmaps
# ---------------------------------------------------------------------------
def chart_heatmap(counts: pd.DataFrame, revenue: pd.DataFrame, path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 5.4))
    fig.subplots_adjust(left=0.07, right=0.93, top=0.84, bottom=0.16, wspace=0.3)

    for ax, matrix, title, fmt, cmap in [
        (axes[0], counts, "Customers by R x F", "{:,.0f}", "BuGn"),
        (axes[1], revenue, "Revenue by R x F", None, "BuGn"),
    ]:
        data = matrix.reindex(index=[5, 4, 3, 2, 1], columns=[1, 2, 3, 4, 5]).values.astype(float)
        ax.imshow(data, cmap=cmap, aspect="auto", vmin=0)
        ax.set_xticks(range(5), [f"F{i}" for i in range(1, 6)])
        ax.set_yticks(range(5), [f"R{i}" for i in range(5, 0, -1)])
        ax.set_xlabel("Frequency score", labelpad=8)
        ax.set_ylabel("Recency score", labelpad=8)
        ax.grid(False)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.tick_params(length=0)

        vmax = data.max()
        for i in range(5):
            for j in range(5):
                value = data[i, j]
                color = WHITE if value > vmax * 0.55 else INK
                text = money(value) if fmt is None else fmt.format(value)
                ax.text(j, i, text, ha="center", va="center",
                        fontsize=8.6 if fmt is None else 9.4, color=color)

        ax.set_title(title, loc="left", fontsize=12, fontweight="bold", pad=16)

    fig.suptitle("The RFM grid: where customers are and where the money is",
                 x=0.02, y=0.99, ha="left", fontsize=15.5, fontweight="bold", color=NAVY)
    fig.text(0.02, 0.90,
             "Recency 5 = bought most recently, frequency 5 = most orders. Monetary sets value tier, not segment. "
             "The top-right cells are the customers to protect.",
             fontsize=9, color=MUTED)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 3. Segment map: customer share vs revenue share
# ---------------------------------------------------------------------------
def chart_segment_map(summary: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(10.2, 7.0))
    fig.subplots_adjust(left=0.14, right=0.97, top=0.86, bottom=0.14)

    limit = max(summary["customer_share"].max(), summary["revenue_share"].max()) * 1.12
    ax.plot([0, limit], [0, limit], color=MUTED, linewidth=1, linestyle=(0, (4, 4)), zorder=1)
    ax.text(limit * 0.68, limit * 0.70, "fair share (revenue = customers)",
            rotation=38, fontsize=8, color=MUTED)

    sizes = 60 + summary["customers"] * 1.8
    ax.scatter(summary["customer_share"], summary["revenue_share"], s=sizes,
               color=summary["color_hex"], alpha=0.88, edgecolor=WHITE,
               linewidth=1.6, zorder=3)

    offsets = {
        "Champions": (10, -16),
        "Cannot Lose Them": (-12, 16),
        "Loyal Customers": (10, 8),
        "At Risk": (8, -16),
        "Potential Loyalist": (10, 8),
        "New Customers": (10, -14),
        "Lost": (10, 8),
    }
    for _, row in summary.iterrows():
        dx, dy = offsets.get(row["segment"], (10, 8))
        ax.annotate(row["segment"], (row["customer_share"], row["revenue_share"]),
                    textcoords="offset points", xytext=(dx, dy),
                    fontsize=8.2, color=INK,
                    ha="right" if dx < 0 else "left",
                    va="top" if dy < 0 else "bottom")

    ax.set_xlim(0, limit)
    ax.set_ylim(0, limit)
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: pct(v, 0)))
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: pct(v, 0)))
    ax.set_xlabel("Share of customers", labelpad=8)
    ax.set_ylabel("Share of revenue", labelpad=8)
    ax.set_aspect("equal", adjustable="box")
    ax.grid(True, zorder=0)
    ax.set_axisbelow(True)

    fig.suptitle("Who over-indexes on value", x=0.04, y=0.955, ha="left",
                 fontsize=16, fontweight="bold", color=NAVY)
    fig.text(0.04, 0.89,
             "Bubble size = customers. Points above the dashed line earn more revenue than their headcount implies.",
             fontsize=9, color=MUTED)

    # Small legend of segment colours
    handles = [Patch(facecolor=c, label=s) for s, c in zip(summary["segment"], summary["color_hex"])]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, -0.16),
              ncol=4, frameon=False, fontsize=7.6, handlelength=0.9, columnspacing=1.0,
              handletextpad=0.5)

    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 4. Recency vs monetary
# ---------------------------------------------------------------------------
def chart_scatter(rfm: pd.DataFrame, summary: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(10.4, 6.4))
    fig.subplots_adjust(left=0.10, right=0.97, top=0.84, bottom=0.16)

    for segment in summary["segment"]:
        subset = rfm[rfm["segment"] == segment]
        color = summary.loc[summary["segment"] == segment, "color_hex"].iloc[0]
        ax.scatter(subset["recency_days"], subset["monetary"].clip(lower=20),
                   s=9, color=color, alpha=0.55, linewidth=0, label=segment, zorder=3)

    ax.set_yscale("log")
    ax.set_xlabel("Days since last purchase (snapshot 2026-12-01)", labelpad=8)
    ax.set_ylabel("Monetary value, log scale (USD)", labelpad=8)
    ax.grid(True, which="major", zorder=0)
    ax.set_axisbelow(True)
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: money(v)))

    ax.axvline(rfm["recency_days"].median(), color=MUTED, linestyle=(0, (4, 4)), linewidth=1)
    ax.text(rfm["recency_days"].median() + 12, ax.get_ylim()[1] * 0.62,
            f"median recency\n{int(rfm['recency_days'].median())} days",
            fontsize=8, color=MUTED)

    handles = [Patch(facecolor=c, label=s) for s, c in zip(summary["segment"], summary["color_hex"])]
    ax.legend(handles=handles, loc="upper right", frameon=False, fontsize=7.4,
              ncol=2, columnspacing=0.8, handlelength=0.9, handletextpad=0.4)

    fig.suptitle("Recency vs monetary value", x=0.04, y=0.955, ha="left",
                 fontsize=16, fontweight="bold", color=NAVY)
    fig.text(0.04, 0.895,
             "The expensive customers to lose sit high on the chart and far to the right: recent value already "
             "lapsed. That block is the win-back list.",
             fontsize=9, color=MUTED)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 5. 16:9 dashboard mock (also the Power BI layout reference)
# ---------------------------------------------------------------------------
def chart_dashboard(kpis, summary, counts, path: Path) -> None:
    fig = plt.figure(figsize=(16, 9), dpi=150)
    fig.patch.set_facecolor(WHITE)

    fig.text(0.035, 0.935, "RFM Customer Segmentation", fontsize=24,
             fontweight="bold", color=NAVY, va="center")
    fig.text(0.035, 0.895,
             f"Snapshot {kpis['snapshot_date']}   ·   {kpis['customers']:,} customers   ·   "
             f"{kpis['orders']:,} orders   ·   ${kpis['revenue']:,.0f} revenue",
             fontsize=10, color=MUTED, va="center")

    tiles = [
        ("ACTIVE CUSTOMERS", f"{kpis['customers']:,}", NAVY),
        ("REVENUE", money(kpis["revenue"]), TEAL),
        ("AVERAGE ORDER VALUE", money(kpis["avg_order_value"]), AMBER),
        ("REVENUE AT RISK", money(kpis["revenue_at_risk"]), CORAL),
    ]
    width = 0.215
    gap = 0.018
    for i, (label, value, color) in enumerate(tiles):
        left = 0.035 + i * (width + gap)
        tile = fig.add_axes([left, 0.745, width, 0.105])
        tile.set_facecolor(color)
        tile.set_xticks([]); tile.set_yticks([])
        for spine in tile.spines.values():
            spine.set_visible(False)
        tile.text(0.06, 0.70, label, fontsize=8.5, color=WHITE, alpha=0.85,
                  fontweight="bold", va="center", transform=tile.transAxes)
        tile.text(0.06, 0.30, value, fontsize=18, color=WHITE, fontweight="bold",
                  va="center", transform=tile.transAxes)

    # Revenue by segment
    ax = fig.add_axes([0.035, 0.335, 0.50, 0.34])
    y = np.arange(len(summary))
    ax.barh(y, summary["revenue"], color=summary["color_hex"], height=0.66, zorder=3)
    ax.set_yticks(y)
    ax.set_yticklabels(summary["segment"].str.replace("Customers ", ""), fontsize=7.8)
    ax.invert_yaxis()
    ax.set_xlim(0, summary["revenue"].max() * 1.2)
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: money(v)))
    ax.grid(axis="x", zorder=0)
    ax.set_axisbelow(True)
    ax.tick_params(axis="x", labelsize=7.5)
    ax.set_title("Revenue by segment", loc="left", fontsize=11.5, fontweight="bold", pad=10)
    for patch, value in zip(ax.patches, summary["revenue"]):
        ax.text(patch.get_width() + summary["revenue"].max() * 0.015,
                patch.get_y() + patch.get_height() / 2, money(value),
                va="center", fontsize=7.3, color=INK)

    # Heatmap
    ax2 = fig.add_axes([0.575, 0.395, 0.385, 0.26])
    data = counts.reindex(index=[5, 4, 3, 2, 1], columns=[1, 2, 3, 4, 5]).values.astype(float)
    ax2.imshow(data, cmap="BuGn", aspect="auto", vmin=0)
    ax2.set_xticks(range(5), [f"F{i}" for i in range(1, 6)], fontsize=7.5)
    ax2.set_yticks(range(5), [f"R{i}" for i in range(5, 0, -1)], fontsize=7.5)
    ax2.grid(False)
    ax2.tick_params(length=0)
    for spine in ax2.spines.values():
        spine.set_visible(False)
    vmax = data.max()
    for i in range(5):
        for j in range(5):
            value = data[i, j]
            ax2.text(j, i, f"{value:,.0f}", ha="center", va="center", fontsize=7.6,
                     color=WHITE if value > vmax * 0.55 else INK)
    ax2.set_title("Customers by R x F", loc="left", fontsize=11.5, fontweight="bold", pad=10)

    # Next best actions
    ax3 = fig.add_axes([0.035, 0.045, 0.93, 0.19])
    ax3.set_axis_off()
    ax3.set_facecolor(LIGHT)
    ax3.set_zorder(1)
    cannot = summary[summary["segment"] == "Cannot Lose Them"].iloc[0]
    new = summary[summary["segment"] == "New Customers"].iloc[0]
    potential = summary[summary["segment"] == "Potential Loyalist"].iloc[0]
    lines = [
        "WHAT TO DO NEXT",
        f"1   Protect Champions: 12.9% of customers, 37.2% of revenue. Reward with access, not discounts.",
        f"2   Recover {money(kpis['revenue_at_risk'])} at risk (35.0% of revenue). Start with Cannot Lose Them: "
        f"{cannot['customers']:,.0f} customers, {money(cannot['revenue'])} historical revenue.",
        f"3   Activate {new['customers']:,.0f} new customers with a 30-day second-purchase journey; grow "
        f"{potential['customers']:,.0f} potential loyalists with loyalty enrolment.",
    ]
    ax3.text(0, 0.90, lines[0], fontsize=9, fontweight="bold", color=TEAL, va="top")
    for i, line in enumerate(lines[1:], start=1):
        ax3.text(0, 0.90 - i * 0.27, line, fontsize=9, color=INK, va="top")

    fig.text(0.035, 0.012,
             "Synthetic retail demo · scores are relative quintiles · refresh monthly and hold out 5-10% of each "
             "segment to measure incremental lift.",
             fontsize=7.5, color=MUTED)

    fig.savefig(path, dpi=150, facecolor=WHITE)
    plt.close(fig)


def build() -> list[Path]:
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    kpis, summary, rfm, counts, revenue = load()

    outputs = [
        (CHART_DIR / "01_segment_value.png", lambda p: chart_segment_value(summary, p)),
        (CHART_DIR / "02_rfm_heatmap.png", lambda p: chart_heatmap(counts, revenue, p)),
        (CHART_DIR / "03_segment_map.png", lambda p: chart_segment_map(summary, p)),
        (CHART_DIR / "04_recency_monetary.png", lambda p: chart_scatter(rfm, summary, p)),
        (CHART_DIR / "05_dashboard_preview.png", lambda p: chart_dashboard(kpis, summary, counts, p)),
    ]
    written = []
    for path, render in outputs:
        render(path)
        written.append(path)
    return written


if __name__ == "__main__":
    for path in build():
        print(f"Chart written: {path}  ({path.stat().st_size / 1024:.0f} KB)")
