"""
Build the formatted Excel workbook from the RFM outputs.

Creates outputs/RFM_Customer_Segmentation.xlsx with:
  Start Here       - method, KPIs, validation, refresh steps
  Dashboard        - KPI cards, charts, next-best-actions, segment scorecard
  RFM Customers    - 4,000 scored customers, filters, conditional formatting
  Segment Summary  - scorecard + customer/revenue share chart
  Score Matrix     - R x F heatmaps for customers and revenue
  Playbook         - offer, channel, cadence and budget per segment
  Transactions     - 5,000-row sample of order lines

Run:
    python src/build_excel.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.data_source import AxDataSource, StrRef
from openpyxl.chart.marker import DataPoint
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties
from openpyxl.worksheet.table import Table, TableStyleInfo

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "outputs"
XLSX_PATH = OUTPUT_DIR / "RFM_Customer_Segmentation.xlsx"

# ---------------------------------------------------------------------------
# Design system
# ---------------------------------------------------------------------------
FONT = "Segoe UI"
NAVY = "0F2B46"
TEAL = "0FA3A3"
AMBER = "F2A93B"
CORAL = "E4572E"
CRIMSON = "B3123E"
INK = "1B2A3A"
MUTED = "5B6B7B"
LIGHT = "F4F7FA"
PALE = "EAF1F6"
WHITE = "FFFFFF"
GRID = "D9E2EC"
GREEN = "D5F5E3"
RED = "FADBD8"
YELLOW = "FCF3CF"

THIN = Side(style="thin", color=GRID)
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def fill(hex_color: str) -> PatternFill:
    return PatternFill("solid", fgColor=hex_color.lstrip("#"))


def font(size: float = 10, bold: bool = False, color: str = INK,
         italic: bool = False, name: str = FONT, underline: str | None = None) -> Font:
    return Font(name=name, size=size, bold=bold, color=color, italic=italic, underline=underline)


def tint(hex_color: str, amount: float = 0.84) -> str:
    """Mix a colour with white; amount=0 is original, 1 is white."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    r, g, b = (round(c + (255 - c) * amount) for c in (r, g, b))
    return f"{r:02X}{g:02X}{b:02X}"


def text_on(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return NAVY if (0.299 * r + 0.587 * g + 0.114 * b) > 175 else WHITE


def excel_value(value):
    if value is None:
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if isinstance(value, float) and np.isnan(value):
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def set_widths(ws, widths: dict[str, float]) -> None:
    for col, width in widths.items():
        ws.column_dimensions[col].width = width


def section(ws, row: int, text: str, last_col: int = 20) -> None:
    cell = ws.cell(row=row, column=1, value=text.upper())
    cell.font = font(9.5, bold=True, color=TEAL)
    cell.alignment = Alignment(vertical="center")
    for c in range(1, last_col + 1):
        ws.cell(row=row, column=c).border = Border(bottom=Side(style="medium", color=GRID))


def paragraph(ws, row: int, text: str, last_col: int = 20, height: float | None = None,
              size: float = 10, color: str = INK, bold: bool = False) -> None:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=last_col)
    cell = ws.cell(row=row, column=1, value=text)
    cell.font = font(size, bold=bold, color=color)
    cell.alignment = Alignment(wrap_text=True, vertical="top")
    if height:
        ws.row_dimensions[row].height = height


def write_header(ws, row: int, headers: list[str], start_col: int = 1,
                 fill_color: str = NAVY, height: float = 32) -> None:
    ws.row_dimensions[row].height = height
    for i, header in enumerate(headers):
        cell = ws.cell(row=row, column=start_col + i, value=header)
        cell.fill = fill(fill_color)
        cell.font = font(9, bold=True, color=WHITE)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER


def write_records(ws, df: pd.DataFrame, start_row: int, start_col: int = 1) -> None:
    for r, record in enumerate(df.itertuples(index=False), start=start_row):
        for c, value in enumerate(record, start=start_col):
            ws.cell(row=r, column=c, value=excel_value(value))


def add_table(ws, name: str, ref: str, style: str = "TableStyleMedium2") -> None:
    table = Table(displayName=name, ref=ref)
    table.tableStyleInfo = TableStyleInfo(
        name=style, showFirstColumn=False, showLastColumn=False,
        showRowStripes=True, showColumnStripes=False,
    )
    ws.add_table(table)


def text_categories(chart, ref: str) -> None:
    """Force a string reference so text segment names render as axis labels."""
    for series in chart.series:
        if series.cat is None:
            series.cat = AxDataSource()
        series.cat.numRef = None
        series.cat.strRef = StrRef(f=ref)


def kpi_card(ws, top_row: int, left_col: int, width: int, label: str,
             value, number_format: str, color: str) -> None:
    ws.merge_cells(start_row=top_row, start_column=left_col,
                   end_row=top_row, end_column=left_col + width - 1)
    ws.merge_cells(start_row=top_row + 1, start_column=left_col,
                   end_row=top_row + 1, end_column=left_col + width - 1)
    for r in (top_row, top_row + 1):
        for c in range(left_col, left_col + width):
            cell = ws.cell(row=r, column=c)
            cell.fill = fill(color)
            cell.border = Border(left=Side(style="medium", color=WHITE),
                                 right=Side(style="medium", color=WHITE),
                                 top=Side(style="medium", color=WHITE),
                                 bottom=Side(style="medium", color=WHITE))
    label_cell = ws.cell(row=top_row, column=left_col, value=label.upper())
    label_cell.font = font(8.5, bold=True, color=tint(WHITE, 0.15))
    label_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    value_cell = ws.cell(row=top_row + 1, column=left_col, value=value)
    value_cell.font = font(21, bold=True, color=WHITE)
    value_cell.number_format = number_format
    value_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)


# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
def load_data():
    kpis = json.loads((OUTPUT_DIR / "kpis.json").read_text(encoding="utf-8"))
    summary = pd.read_csv(OUTPUT_DIR / "segment_summary.csv")
    rfm = pd.read_csv(OUTPUT_DIR / "dim_customer.csv",
                      parse_dates=["signup_date", "last_purchase"])
    playbook = pd.read_csv(OUTPUT_DIR / "segment_playbook.csv")
    counts = pd.read_csv(OUTPUT_DIR / "score_matrix_counts.csv", index_col=0)
    revenue_matrix = pd.read_csv(OUTPUT_DIR / "score_matrix_revenue.csv", index_col=0)
    counts.index = [int(i) for i in counts.index]
    counts.columns = [int(c) for c in counts.columns]
    revenue_matrix.index = [int(i) for i in revenue_matrix.index]
    revenue_matrix.columns = [int(c) for c in revenue_matrix.columns]
    tx = pd.read_csv(OUTPUT_DIR / "fact_sales.csv", parse_dates=["order_date"])
    validation = None
    vpath = OUTPUT_DIR / "validation.json"
    if vpath.exists():
        validation = json.loads(vpath.read_text(encoding="utf-8"))
    summary = summary.sort_values("revenue", ascending=False).reset_index(drop=True)
    rfm = rfm.merge(summary[["segment", "color_hex"]], on="segment", how="left")
    kpis["window_start"] = tx["order_date"].min().strftime("%Y-%m-%d")
    kpis["window_end"] = tx["order_date"].max().strftime("%Y-%m-%d")
    return kpis, summary, rfm, playbook, counts, revenue_matrix, tx, validation


# ---------------------------------------------------------------------------
# Sheets
# ---------------------------------------------------------------------------
def build_start_here(ws, kpis, summary, validation) -> None:
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 100
    set_widths(ws, {"A": 26, "B": 18, "C": 18, "D": 18,
                    "E": 20, "F": 20, "G": 20, "H": 20})
    for c in range(1, 9):
        ws.cell(row=1, column=c).fill = fill(NAVY)

    ws.merge_cells("A1:H1")
    ws["A1"] = "RFM Customer Segmentation"
    ws["A1"].font = font(24, bold=True, color=WHITE)
    ws["A1"].alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[1].height = 44

    ws.merge_cells("A2:H2")
    ws["A2"] = (f"Recency · Frequency · Monetary   |   Snapshot {kpis['snapshot_date']}   |   "
                f"{kpis['customers']:,} customers   |   ${kpis['revenue']:,.0f} revenue")
    ws["A2"].font = font(10.5, color=tint(WHITE, 0.35))
    ws["A2"].alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[2].height = 26

    section(ws, 4, "The question this workbook answers")
    paragraph(ws, 5, (
        "Which customers should marketing target first, with what message, and how much budget "
        "should each group receive? RFM ranks every customer on how recently they bought, how "
        "often they buy and how much they spend, then groups them into 11 segments that map to "
        "specific retention and win-back plays."
    ), last_col=8, height=58, size=10.5)

    section(ws, 7, "How the pipeline works")
    steps = [
        ("1", "Extract order lines for the analysis window and exclude refunds/cancellations."),
        ("2", f"Aggregate to one row per customer at the snapshot date ({kpis['snapshot_date']})."),
        ("3", "Score each metric into quintiles 1-5 (NTILE in SQL, rank + qcut in Python)."),
        ("4", "Map Recency x Frequency to a segment; Monetary sets value tier and VIP flag."),
        ("5", "Apply the playbook: offer, channel, cadence and budget share per segment."),
        ("6", "Test against a holdout, track lift and refresh the scores every month."),
    ]
    row = 8
    for number, text in steps:
        ws.cell(row=row, column=1, value=number).font = font(12, bold=True, color=TEAL)
        ws.cell(row=row, column=1).alignment = Alignment(horizontal="center", vertical="top")
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=8)
        cell = ws.cell(row=row, column=2, value=text)
        cell.font = font(10)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[row].height = 22
        row += 1

    section(ws, 15, "Snapshot KPIs")
    ws.cell(row=16, column=5, value="WORKBOOK MAP").font = font(9.5, bold=True, color=TEAL)
    for c in range(5, 9):
        ws.cell(row=16, column=c).border = Border(bottom=Side(style="medium", color=GRID))

    kpi_rows = [
        ("Customers analysed", f"{kpis['customers']:,}", "#,##0"),
        ("Orders in window", f"{kpis['orders']:,}", "#,##0"),
        ("Revenue in window", f"${kpis['revenue']:,.0f}", None),
        ("Average order value", f"${kpis['avg_order_value']:,.2f}", None),
        ("Average orders per customer", f"{kpis['avg_orders_per_customer']:.2f}", None),
        ("Champions revenue share", f"{kpis['champions_revenue_share']:.1%}", None),
        ("Revenue at risk", f"${kpis['revenue_at_risk']:,.0f} ({kpis['revenue_at_risk_share']:.1%})", None),
        ("VIP customers (M5, F4+)", f"{kpis['vip_customers']:,}", "#,##0"),
        ("Email opt-in share", f"{kpis['email_opt_in_share']:.1%}", None),
    ]
    for i, (label, value, fmt) in enumerate(kpi_rows):
        r = 17 + i
        ws.cell(row=r, column=1, value=label).font = font(10, color=MUTED)
        cell = ws.cell(row=r, column=2, value=value)
        cell.font = font(11, bold=True, color=NAVY)
        if fmt:
            cell.number_format = fmt
        cell.alignment = Alignment(horizontal="left")

    sheets = [
        ("Dashboard", "One-page view of where revenue sits and what to do next"),
        ("RFM Customers", "4,000 scored customers, filterable and colour-coded"),
        ("Segment Summary", "Scorecard with customer vs revenue share chart"),
        ("Score Matrix", "R x F heatmaps for customer counts and revenue"),
        ("Playbook", "Offer, channel, cadence, budget and KPI per segment"),
        ("Transactions", "5,000-row sample; full file in data/transactions.csv"),
    ]
    for i, (name, purpose) in enumerate(sheets):
        r = 17 + i
        link = ws.cell(row=r, column=5, value=name)
        link.hyperlink = f"#'{name}'!A1"
        link.font = font(10, bold=True, color="0563C1", underline="single")
        ws.merge_cells(start_row=r, start_column=6, end_row=r, end_column=8)
        cell = ws.cell(row=r, column=6, value=purpose)
        cell.font = font(9.5, color=MUTED)
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.row_dimensions[r].height = 20

    section(ws, 27, "Score interpretation (relative to your own customer base)")
    headers = ["Score", "Recency", "Frequency", "Monetary"]
    for i, header in enumerate(headers):
        cell = ws.cell(row=28, column=1 + i, value=header)
        cell.fill = fill(NAVY)
        cell.font = font(9, bold=True, color=WHITE)
        cell.alignment = Alignment(horizontal="center")
    score_rows = [
        (5, "Bought most recently", "Buys most often", "Highest spend"),
        (4, "Recent buyer", "Frequent buyer", "High spend"),
        (3, "Average recency", "Average frequency", "Average spend"),
        (2, "Starting to lapse", "Infrequent buyer", "Low spend"),
        (1, "Long lapsed", "Rarely buys", "Lowest spend"),
    ]
    for i, values in enumerate(score_rows):
        r = 29 + i
        for j, value in enumerate(values):
            cell = ws.cell(row=r, column=1 + j, value=value)
            cell.font = font(10, bold=(j == 0), color=NAVY if j == 0 else INK)
            cell.alignment = Alignment(horizontal="center" if j == 0 else "left",
                                       vertical="center", indent=0 if j == 0 else 1)
            cell.border = BORDER
        ws.cell(row=r, column=1).fill = fill(tint(TEAL, 0.75))

    section(ws, 35, "Validation: Python vs SQL")
    if validation:
        status = validation.get("status", "UNKNOWN")
        color = TEAL if status == "PASS" else CORAL
        ws.merge_cells("A36:H36")
        cell = ws["A36"]
        cell.value = (
            f"{status}  ·  {validation['sql_customers']:,} customers  ·  "
            f"{validation['segment_match_rate']:.1%} segment parity  ·  "
            f"{validation['segment_mismatches']} mismatches  ·  "
            f"revenue ${validation['sql_revenue']:,.0f}"
        )
        cell.font = font(11, bold=True, color=color)
        cell.fill = fill(tint(color, 0.9))
        cell.alignment = Alignment(vertical="center", indent=1)
        ws.row_dimensions[36].height = 26
    else:
        ws["A36"] = "Run src/run_sql.py to generate the parity report."
        ws["A36"].font = font(10, italic=True, color=MUTED)

    section(ws, 38, "How to refresh")
    refresh = [
        "1.  Run  python src/run_all.py  (or each step in src/ separately).",
        "2.  Re-open this workbook: tables and charts read the refreshed CSV outputs.",
        "3.  Power BI: point the folder source at outputs/ and click Refresh.",
        "4.  Change the snapshot date only through the pipeline so every output stays consistent.",
    ]
    for i, text in enumerate(refresh):
        ws.merge_cells(start_row=39 + i, start_column=1, end_row=39 + i, end_column=8)
        cell = ws.cell(row=39 + i, column=1, value=text)
        cell.font = font(10)
        cell.alignment = Alignment(vertical="center")
        ws.row_dimensions[39 + i].height = 20

    section(ws, 44, "Assumptions & guardrails")
    notes = [
        (f"·  Synthetic, privacy-safe data: {kpis['customers']:,} customers, orders from "
         f"{kpis['window_start']} to {kpis['window_end']}, snapshot {kpis['snapshot_date']}."),
        "·  Revenue is net of line-level discounts; refunds and cancellations are excluded.",
        "·  Scores are relative quintiles, so segment sizes change as the customer base changes.",
        "·  Budget shares and lift assumptions in the Playbook are planning placeholders.",
        "·  RFM ignores margin, product mix and campaign cost. Validate with a holdout test before scaling.",
        "·  Do not use the simulator's source archetype field for targeting; it is ground truth only.",
    ]
    for i, text in enumerate(notes):
        ws.merge_cells(start_row=45 + i, start_column=1, end_row=45 + i, end_column=8)
        cell = ws.cell(row=45 + i, column=1, value=text)
        cell.font = font(9.5, color=MUTED)
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.row_dimensions[45 + i].height = 18

    ws.print_area = "A1:H52"
    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)


def build_rfm_customers(ws, rfm: pd.DataFrame) -> None:
    ws.sheet_view.showGridLines = False
    headers = [
        "Customer ID", "Customer", "Country", "Segment", "Recency (days)",
        "Frequency (orders)", "Monetary (USD)", "Avg Order Value", "R", "F", "M",
        "RFM Score", "Value Tier", "Priority", "Signup Date", "Last Purchase",
        "Preferred Channel", "Favourite Category", "Email Opt-in",
        "Recommended Action", "Offer", "Budget %",
    ]
    export = rfm[[
        "customer_id", "customer_name", "country", "segment", "recency_days",
        "frequency", "monetary", "avg_order_value", "R_score", "F_score", "M_score",
        "rfm_score", "value_tier", "priority", "signup_date", "last_purchase",
        "preferred_channel", "favourite_category", "email_opt_in",
        "recommended_action", "offer", "budget_share", "revenue_at_risk",
    ]].copy()
    export = export.sort_values(["priority", "monetary"], ascending=[True, False])
    export["budget_share"] = export["budget_share"] / 100.0
    export.columns = headers + ["Revenue at Risk"]
    last_row = len(export) + 1

    write_header(ws, 1, headers + ["Revenue at Risk"], height=36)
    write_records(ws, export, start_row=2)
    ws.column_dimensions["W"].hidden = True
    ws.freeze_panes = "C2"

    widths = {"A": 12, "B": 22, "C": 16, "D": 20, "E": 10, "F": 11, "G": 13,
              "H": 13, "I": 5.5, "J": 5.5, "K": 5.5, "L": 9, "M": 10, "N": 8,
              "O": 12, "P": 12, "Q": 16, "R": 18, "S": 10, "T": 62, "U": 42,
              "V": 9, "W": 13}
    set_widths(ws, widths)

    currency = '"$"#,##0'
    for r in range(2, last_row + 1):
        ws.cell(row=r, column=5).number_format = "0"
        ws.cell(row=r, column=6).number_format = "0"
        ws.cell(row=r, column=7).number_format = currency
        ws.cell(row=r, column=8).number_format = currency
        ws.cell(row=r, column=9).number_format = "0"
        ws.cell(row=r, column=10).number_format = "0"
        ws.cell(row=r, column=11).number_format = "0"
        ws.cell(row=r, column=12).number_format = "@"
        ws.cell(row=r, column=15).number_format = "yyyy-mm-dd"
        ws.cell(row=r, column=16).number_format = "yyyy-mm-dd"
        ws.cell(row=r, column=22).number_format = "0%"
        ws.cell(row=r, column=23).number_format = currency
        ws.cell(row=r, column=20).alignment = Alignment(vertical="center", wrap_text=False)
        ws.cell(row=r, column=21).alignment = Alignment(vertical="center", wrap_text=False)
    for col in ("E", "F", "I", "J", "K", "N", "S"):
        for r in range(2, last_row + 1):
            ws.cell(row=r, column=ws[col + "1"].column).alignment = Alignment(horizontal="center")

    add_table(ws, "tblRFM", f"A1:V{last_row}")

    # Segment colour banding on the first four columns
    colors = rfm.drop_duplicates("segment").set_index("segment")["color_hex"].to_dict()
    for segment, color in colors.items():
        rule = FormulaRule(
            formula=[f'$D2="{segment}"'],
            fill=fill(tint(color, 0.84)),
            font=Font(name=FONT, color=INK, bold=False),
        )
        ws.conditional_formatting.add(f"A2:D{last_row}", rule)

    ws.conditional_formatting.add(
        f"E2:E{last_row}",
        ColorScaleRule(start_type="min", start_color=GREEN,
                       end_type="max", end_color=RED),
    )
    ws.conditional_formatting.add(
        f"F2:F{last_row}",
        DataBarRule(start_type="num", start_value=1, end_type="max",
                    color=TEAL, showValue=True),
    )
    ws.conditional_formatting.add(
        f"G2:G{last_row}",
        DataBarRule(start_type="num", start_value=0, end_type="max",
                    color=NAVY, showValue=True),
    )
    for col in ("I", "J", "K"):
        ws.conditional_formatting.add(
            f"{col}2:{col}{last_row}",
            ColorScaleRule(start_type="num", start_value=1, start_color=RED,
                           mid_type="num", mid_value=3, mid_color=YELLOW,
                           end_type="num", end_value=5, end_color=GREEN),
        )
    ws.sheet_view.zoomScale = 90
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.print_title_rows = "1:1"
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)


def build_segment_summary(ws, summary: pd.DataFrame) -> None:
    ws.sheet_view.showGridLines = False
    set_widths(ws, {"A": 25, "B": 9, "C": 11, "D": 12, "E": 14, "F": 11,
                    "G": 11, "H": 11, "I": 11, "J": 13, "K": 13, "L": 13,
                    "M": 10, "N": 10, "O": 14, "P": 62})

    ws.merge_cells("A1:P1")
    ws["A1"] = "Segment scorecard"
    ws["A1"].font = font(20, bold=True, color=NAVY)
    ws.row_dimensions[1].height = 32
    ws.merge_cells("A2:P2")
    ws["A2"] = ("Sorted by revenue. Customer share vs revenue share shows where value is concentrated. "
                "Revenue is shown in $ thousands; budget % and expected lift are planning assumptions, "
                "not measured results.")
    ws["A2"].font = font(9.5, color=MUTED)
    ws["A2"].alignment = Alignment(vertical="center")

    headers = [
        "Segment", "Priority", "Customers", "% Customers", "Revenue ($K)",
        "% Revenue", "Avg Recency", "Median Recency", "Avg Frequency",
        "Avg Monetary", "Median Monetary", "Revenue / Customer",
        "Budget %", "Expected Lift", "Projected Lift ($K)", "Recommended Action",
    ]
    ws.row_dimensions[4].height = 30
    for i, header in enumerate(headers):
        cell = ws.cell(row=4, column=1 + i, value=header)
        cell.fill = fill(NAVY)
        cell.font = font(9, bold=True, color=WHITE)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for r, row in enumerate(summary.itertuples(index=False), start=5):
        values = [
            row.segment, row.priority, row.customers, row.customer_share, row.revenue,
            row.revenue_share, row.avg_recency_days, row.median_recency_days,
            row.avg_frequency, row.avg_monetary, row.median_monetary,
            row.revenue_per_customer, row.budget_share / 100.0, row.expected_lift,
            row.projected_lift_value, row.recommended_action,
        ]
        for c, value in enumerate(values, start=1):
            cell = ws.cell(row=r, column=c, value=excel_value(value))
            cell.border = BORDER
            cell.font = font(9.5, color=INK)
            if c == 1:
                cell.fill = fill(row.color_hex)
                cell.font = font(9.5, bold=True, color=text_on(row.color_hex))
            if c in (3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15):
                cell.alignment = Alignment(horizontal="center")
            if c == 16:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[r].height = 34

    total_row = 5 + len(summary)
    ws.cell(row=total_row, column=1, value="Total").font = font(10, bold=True, color=WHITE)
    ws.cell(row=total_row, column=1).fill = fill(NAVY)
    formulas = {
        3: f"=SUM(C5:C{total_row - 1})",
        4: f"=SUM(D5:D{total_row - 1})",
        5: f"=SUM(E5:E{total_row - 1})",
        6: f"=SUM(F5:F{total_row - 1})",
        7: f"=SUMPRODUCT($C$5:$C${total_row - 1},G5:G{total_row - 1})/$C${total_row}",
        9: f"=SUMPRODUCT($C$5:$C${total_row - 1},I5:I{total_row - 1})/$C${total_row}",
        10: f"=E{total_row}/C{total_row}",
        12: f"=E{total_row}/C{total_row}",
        13: f"=SUM(M5:M{total_row - 1})",
        15: f"=SUM(O5:O{total_row - 1})",
    }
    for c in range(1, 17):
        cell = ws.cell(row=total_row, column=c)
        cell.fill = fill(NAVY)
        cell.font = font(10, bold=True, color=WHITE)
        cell.border = BORDER
        cell.alignment = Alignment(horizontal="center")
    for c, formula in formulas.items():
        ws.cell(row=total_row, column=c, value=formula)
    ws.cell(row=total_row, column=16, value="Budget shares are a % of the fixed retention budget.")
    ws.cell(row=total_row, column=16).alignment = Alignment(wrap_text=True, vertical="center")

    for r in range(5, total_row + 1):
        ws.cell(row=r, column=5).number_format = '"$"#,##0,"K"'
        ws.cell(row=r, column=10).number_format = '"$"#,##0'
        ws.cell(row=r, column=11).number_format = '"$"#,##0'
        ws.cell(row=r, column=12).number_format = '"$"#,##0'
        ws.cell(row=r, column=15).number_format = '"$"#,##0,"K"'
        for c in (4, 6, 13, 14):
            ws.cell(row=r, column=c).number_format = "0.0%"
        for c in (7, 8, 9):
            ws.cell(row=r, column=c).number_format = "0.0"
    ws.conditional_formatting.add(
        f"E5:E{total_row - 1}",
        DataBarRule(start_type="num", start_value=0, end_type="max",
                    color=TEAL, showValue=True),
    )
    ws.conditional_formatting.add(
        f"G5:G{total_row - 1}",
        ColorScaleRule(start_type="min", start_color=GREEN,
                       end_type="max", end_color=RED),
    )
    ws.freeze_panes = "A5"

    chart = BarChart()
    chart.type = "col"
    chart.grouping = "clustered"
    chart.title = "Customer share vs revenue share"
    chart.height = 10.5
    chart.width = 22
    chart.y_axis.numFmt = "0%"
    chart.y_axis.scaling.min = 0
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.legend.position = "b"
    chart.gapWidth = 60
    data1 = Reference(ws, min_col=4, min_row=4, max_row=total_row - 1)
    data2 = Reference(ws, min_col=6, min_row=4, max_row=total_row - 1)
    cats = Reference(ws, min_col=1, min_row=5, max_row=total_row - 1)
    chart.add_data(data1, titles_from_data=True)
    chart.add_data(data2, titles_from_data=True)
    chart.set_categories(cats)
    text_categories(chart, "'Segment Summary'!$A$5:$A$15")
    chart.series[0].graphicalProperties.solidFill = TEAL
    chart.series[1].graphicalProperties.solidFill = NAVY
    ws.add_chart(chart, "A19")

    ws.merge_cells("A42:P43")
    ws["A42"] = ("Reading the chart: if the navy bar (revenue share) is much taller than the teal bar "
                 "(customer share), that segment is worth disproportionate revenue. Protect those customers "
                 "first and do not treat every segment with the same discount.")
    ws["A42"].font = font(9.5, color=MUTED)
    ws["A42"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.print_area = "A1:P43"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)


def build_score_matrix(ws, counts: pd.DataFrame, revenue_matrix: pd.DataFrame,
                       rfm: pd.DataFrame) -> None:
    ws.sheet_view.showGridLines = False
    set_widths(ws, {"A": 13, "B": 13, "C": 13, "D": 13, "E": 13, "F": 13,
                    "G": 14, "H": 14, "I": 14})

    ws.merge_cells("A1:I1")
    ws["A1"] = "RFM score matrix"
    ws["A1"].font = font(20, bold=True, color=NAVY)
    ws.row_dimensions[1].height = 32
    ws.merge_cells("A2:I2")
    ws["A2"] = ("Rows are Recency score (5 = bought most recently). Columns are Frequency score "
                "(5 = most orders). Monetary is shown separately because it sets value tier, not segment.")
    ws["A2"].font = font(9.5, color=MUTED)
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[2].height = 30

    def matrix_block(top_row: int, title: str, matrix: pd.DataFrame, fmt: str, color: str):
        ws.merge_cells(start_row=top_row, start_column=1, end_row=top_row, end_column=7)
        ws.cell(row=top_row, column=1, value=title).font = font(9.5, bold=True, color=TEAL)
        header_row = top_row + 1
        ws.cell(row=header_row, column=1, value="R \\ F").fill = fill(NAVY)
        ws.cell(row=header_row, column=1).font = font(9, bold=True, color=WHITE)
        ws.cell(row=header_row, column=1).alignment = Alignment(horizontal="center")
        ws.cell(row=header_row, column=1).border = BORDER
        for j, f_score in enumerate([1, 2, 3, 4, 5], start=2):
            cell = ws.cell(row=header_row, column=j, value=f_score)
            cell.fill = fill(TEAL)
            cell.font = font(9, bold=True, color=WHITE)
            cell.alignment = Alignment(horizontal="center")
            cell.border = BORDER
        total_header = ws.cell(row=header_row, column=7, value="Total")
        total_header.fill = fill(PALE)
        total_header.font = font(9, bold=True, color=NAVY)
        total_header.alignment = Alignment(horizontal="center")
        total_header.border = BORDER

        for i, r_score in enumerate([5, 4, 3, 2, 1], start=1):
            r = header_row + i
            label = ws.cell(row=r, column=1, value=f"R {r_score}")
            label.fill = fill(PALE)
            label.font = font(9.5, bold=True, color=NAVY)
            label.alignment = Alignment(horizontal="center")
            label.border = BORDER
            for j, f_score in enumerate([1, 2, 3, 4, 5], start=2):
                value = matrix.loc[r_score, f_score]
                cell = ws.cell(row=r, column=j, value=float(value))
                cell.number_format = fmt
                cell.alignment = Alignment(horizontal="center")
                cell.border = BORDER
                cell.font = font(9.5, color=INK)
            total = ws.cell(row=r, column=7, value=int(matrix.loc[r_score].sum()))
            total.number_format = fmt
            total.font = font(9.5, bold=True, color=NAVY)
            total.alignment = Alignment(horizontal="center")
            total.border = BORDER
        total_row = header_row + 6
        ws.cell(row=total_row, column=1, value="Total").font = font(9.5, bold=True, color=NAVY)
        ws.cell(row=total_row, column=1).fill = fill(PALE)
        ws.cell(row=total_row, column=1).alignment = Alignment(horizontal="center")
        ws.cell(row=total_row, column=1).border = BORDER
        for j, f_score in enumerate([1, 2, 3, 4, 5], start=2):
            cell = ws.cell(row=total_row, column=j, value=int(matrix[f_score].sum()))
            cell.number_format = fmt
            cell.font = font(9.5, bold=True, color=NAVY)
            cell.fill = fill(PALE)
            cell.alignment = Alignment(horizontal="center")
            cell.border = BORDER
        grand = ws.cell(row=total_row, column=7, value=int(matrix.values.sum()))
        grand.number_format = fmt
        grand.font = font(9.5, bold=True, color=WHITE)
        grand.fill = fill(NAVY)
        grand.alignment = Alignment(horizontal="center")
        grand.border = BORDER

        ws.conditional_formatting.add(
            f"B{header_row + 1}:F{total_row - 1}",
            ColorScaleRule(start_type="min", start_color=WHITE,
                           end_type="max", end_color=color),
        )
        return total_row

    end_counts = matrix_block(4, "CUSTOMER COUNT BY R x F", counts, "#,##0", "8FD3D3")
    end_revenue = matrix_block(end_counts + 3, "REVENUE (USD '000) BY R x F", revenue_matrix,
                               '"$"#,##0,"K"', "0FA3A3")

    section(ws, end_revenue + 3, "Score distribution across the base")
    header_row = end_revenue + 4
    for i, header in enumerate(["Score", "Customers (R)", "Customers (F)", "Customers (M)"], start=1):
        cell = ws.cell(row=header_row, column=i, value=header)
        cell.fill = fill(NAVY)
        cell.font = font(9, bold=True, color=WHITE)
        cell.alignment = Alignment(horizontal="center")
        cell.border = BORDER
    for i, score in enumerate([5, 4, 3, 2, 1], start=1):
        r = header_row + i
        ws.cell(row=r, column=1, value=score).font = font(10, bold=True, color=NAVY)
        ws.cell(row=r, column=1).alignment = Alignment(horizontal="center")
        ws.cell(row=r, column=1).border = BORDER
        for col, field in [(2, "R_score"), (3, "F_score"), (4, "M_score")]:
            cell = ws.cell(row=r, column=col, value=int((rfm[field] == score).sum()))
            cell.number_format = "#,##0"
            cell.alignment = Alignment(horizontal="center")
            cell.border = BORDER

    section(ws, header_row + 8, "Reading the matrix")
    notes = [
        "·  Each cell is a segment candidate: 25 R x F combinations collapse into 11 named segments.",
        "·  Bottom-right (R1/R2, F4/F5) is where high-value lapsed customers sit: 'Cannot Lose Them'.",
        "·  Top-left (R5, F1) is new and unproven: activate before spending retention budget.",
        "·  A heavy bottom row means the base has drifted; a heavy right column means concentration risk.",
    ]
    for i, text in enumerate(notes):
        r = header_row + 9 + i
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=9)
        cell = ws.cell(row=r, column=1, value=text)
        cell.font = font(9.5, color=MUTED)
        cell.alignment = Alignment(vertical="center")

    ws.print_area = "A1:I37"
    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)


def build_playbook(ws, playbook: pd.DataFrame) -> None:
    ws.sheet_view.showGridLines = False
    set_widths(ws, {"A": 26, "B": 9, "C": 28, "D": 52, "E": 36, "F": 26,
                    "G": 22, "H": 10, "I": 11, "J": 28, "K": 32})
    ws.merge_cells("A1:K1")
    ws["A1"] = "Segment playbook"
    ws["A1"].font = font(20, bold=True, color=NAVY)
    ws.row_dimensions[1].height = 32
    ws.merge_cells("A2:K2")
    ws["A2"] = ("One page per segment is overkill: put the offer, channel and cadence in the campaign brief. "
                "Budget shares are a starting allocation of a fixed retention budget.")
    ws["A2"].font = font(9.5, color=MUTED)
    ws["A2"].alignment = Alignment(vertical="center")

    headers = ["Segment", "Priority", "Objective", "Recommended Action", "Offer",
               "Channel", "Cadence", "Budget %", "Expected Lift", "KPI", "Avoid"]
    write_header(ws, 4, headers, height=32)
    last_data = 4 + len(playbook)
    for r, row in enumerate(playbook.itertuples(index=False), start=5):
        values = [row.segment, row.priority, row.objective, row.recommended_action,
                  row.offer, row.recommended_channel, row.cadence,
                  row.budget_share / 100.0, row.expected_lift, row.kpi, row.avoid]
        for c, value in enumerate(values, start=1):
            cell = ws.cell(row=r, column=c, value=excel_value(value))
            cell.border = BORDER
            cell.font = font(9.5, color=INK)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if c == 1:
                cell.fill = fill(row.color_hex)
                cell.font = font(9.5, bold=True, color=text_on(row.color_hex))
                cell.alignment = Alignment(vertical="center")
            if c == 2:
                cell.alignment = Alignment(horizontal="center", vertical="center")
            if c in (8, 9):
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.number_format = "0.0%" if c == 8 else "0.0%"
        ws.row_dimensions[r].height = 62

    total = last_data + 1
    ws.cell(row=total, column=1, value="Total / blended").font = font(10, bold=True, color=WHITE)
    for c in range(1, 12):
        ws.cell(row=total, column=c).fill = fill(NAVY)
        ws.cell(row=total, column=c).border = BORDER
        ws.cell(row=total, column=c).font = font(9.5, bold=True, color=WHITE)
    ws.cell(row=total, column=8, value=f"=SUM(H5:H{last_data})").number_format = "0.0%"
    ws.cell(row=total, column=8).alignment = Alignment(horizontal="center")
    ws.cell(row=total, column=9, value=f"=SUMPRODUCT(H5:H{last_data},I5:I{last_data})/SUM(H5:H{last_data})").number_format = "0.0%"
    ws.cell(row=total, column=9).alignment = Alignment(horizontal="center")
    ws.cell(row=total, column=4, value="Planning assumptions: replace expected lift with measured holdout results.")
    ws.cell(row=total, column=4).alignment = Alignment(wrap_text=True, vertical="center")

    ws.freeze_panes = "B5"
    section(ws, total + 3, "Campaign design rules")
    rules = [
        "·  Champions and loyal customers: reward, do not discount. Margin protection matters more than response rate.",
        "·  New and promising customers: the goal is the second purchase, not the biggest first-order discount.",
        "·  At-risk and cannot-lose customers: lead with service recovery and relevance, then the offer.",
        "·  Hibernating and lost: cap spend per reactivation and suppress from paid media unless the test pays back.",
        "·  Always hold out 5-10% of each segment to measure incremental lift, not just open or click rates.",
    ]
    for i, text in enumerate(rules):
        r = total + 4 + i
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=11)
        cell = ws.cell(row=r, column=1, value=text)
        cell.font = font(9.5, color=MUTED)
        cell.alignment = Alignment(vertical="center")
    ws.print_area = "A1:K24"
    ws.page_setup.paperSize = 8  # A3
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)


def build_transactions(ws, tx: pd.DataFrame) -> None:
    ws.sheet_view.showGridLines = False
    sample = tx.sort_values("order_date", ascending=False).head(5000).copy()
    sample["order_date"] = sample["order_date"].dt.date
    ws.merge_cells("A1:M1")
    ws["A1"] = "Transaction sample (5,000 most recent lines)"
    ws["A1"].font = font(16, bold=True, color=NAVY)
    ws.row_dimensions[1].height = 28
    ws.merge_cells("A2:M2")
    ws["A2"] = ("Full dataset: data/transactions.csv. Returns and cancellations are excluded. "
                "Filter by date, segment, category or channel to build campaign lists.")
    ws["A2"].font = font(9, color=MUTED)

    headers = ["Order ID", "Line ID", "Order Date", "Customer ID", "Product ID",
               "Product", "Category", "Channel", "Qty", "Unit Price", "Discount",
               "Revenue", "Country"]
    write_header(ws, 4, headers, height=30)
    write_records(ws, sample, start_row=5)
    last = 4 + len(sample)
    add_table(ws, "tblTransactions", f"A4:M{last}", style="TableStyleMedium2")
    widths = {"A": 14, "B": 20, "C": 12, "D": 12, "E": 11, "F": 36, "G": 12,
              "H": 13, "I": 6, "J": 11, "K": 9, "L": 12, "M": 16}
    set_widths(ws, widths)
    for r in range(5, last + 1):
        ws.cell(row=r, column=3).number_format = "yyyy-mm-dd"
        ws.cell(row=r, column=10).number_format = '"$"#,##0.00'
        ws.cell(row=r, column=11).number_format = "0%"
        ws.cell(row=r, column=12).number_format = '"$"#,##0.00'
    ws.freeze_panes = "C5"
    ws.sheet_view.zoomScale = 90
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.print_title_rows = "4:4"
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)


def build_dashboard(ws, summary: pd.DataFrame, kpis: dict, rfm: pd.DataFrame) -> None:
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 85
    for c in range(1, 21):
        ws.column_dimensions[get_column_letter(c)].width = 5.2

    ws.merge_cells("A1:T1")
    ws["A1"] = "RFM Customer Segmentation  |  Executive View"
    ws["A1"].font = font(22, bold=True, color=NAVY)
    ws["A1"].alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 36

    ws.merge_cells("A2:T2")
    ws["A2"] = (f"Snapshot {kpis['snapshot_date']}   ·   {kpis['customers']:,} customers   ·   "
                f"{kpis['orders']:,} orders   ·   window {kpis['window_start']} to {kpis['window_end']}   ·   "
                f"synthetic retail demo")
    ws["A2"].font = font(9.5, color=MUTED)
    ws["A2"].alignment = Alignment(vertical="center")
    ws.row_dimensions[2].height = 20

    last_row = 1 + len(rfm)
    kpi_card(ws, 4, 1, 5, "Active customers", f"=COUNTA('RFM Customers'!$A$2:$A${last_row})",
             "#,##0", NAVY)
    kpi_card(ws, 4, 6, 5, "Revenue in window", f"=SUM('RFM Customers'!$G$2:$G${last_row})",
             '"$"0.00,,"M"', TEAL)
    kpi_card(ws, 4, 11, 5, "Average order value",
             f"=SUM('RFM Customers'!$G$2:$G${last_row})/SUM('RFM Customers'!$F$2:$F${last_row})",
             '"$"#,##0', AMBER)
    kpi_card(ws, 4, 16, 5, "Revenue at risk",
             f"=SUM('RFM Customers'!$W$2:$W${last_row})", '"$"0.00,,"M"', CORAL)
    ws.row_dimensions[4].height = 16
    ws.row_dimensions[5].height = 38

    # --- Chart helper block (ascending, hidden, outside the print area) -----
    helper = summary.iloc[::-1].reset_index(drop=True)
    helpers = [("V", "Segment"), ("W", "Revenue"), ("X", "Customers")]
    for col, header in helpers:
        cell = ws[f"{col}8"]
        cell.value = header
        cell.font = font(8, bold=True, color=MUTED)
    for i, row in enumerate(helper.itertuples(index=False), start=9):
        ws[f"V{i}"] = row.segment.replace("Customers ", "")
        ws[f"W{i}"] = excel_value(row.revenue)
        ws[f"X{i}"] = excel_value(row.customers)
    for col in ("V", "W", "X"):
        ws.column_dimensions[col].hidden = True
    helper_end = 8 + len(helper)

    # --- Revenue by segment (horizontal bar) --------------------------------
    bar = BarChart()
    bar.type = "bar"
    bar.style = 10
    bar.title = "Revenue by segment (USD)"
    bar.height = 7.4
    bar.width = 10.6
    bar.legend = None
    bar.gapWidth = 45
    bar.y_axis.numFmt = '"$"0.0,,"M"'
    bar.x_axis.delete = False
    bar.y_axis.delete = False
    bar.x_axis.majorGridlines = None
    bar.visible_cells_only = False
    data = Reference(ws, min_col=23, min_row=8, max_row=helper_end)
    cats = Reference(ws, min_col=22, min_row=9, max_row=helper_end)
    bar.add_data(data, titles_from_data=True)
    bar.set_categories(cats)
    bar.series[0].graphicalProperties.solidFill = TEAL
    bar.series[0].graphicalProperties.line.solidFill = TEAL
    for i, color in enumerate(helper["color_hex"]):
        point = DataPoint(idx=i)
        point.graphicalProperties.solidFill = color.lstrip("#")
        bar.series[0].dPt.append(point)
    ws.add_chart(bar, "A8")

    # --- Customers by segment (horizontal bar) ------------------------------
    cust = BarChart()
    cust.type = "bar"
    cust.style = 10
    cust.title = "Customers by segment"
    cust.height = 7.4
    cust.width = 8.2
    cust.legend = None
    cust.gapWidth = 45
    cust.y_axis.numFmt = "#,##0"
    cust.x_axis.delete = False
    cust.y_axis.delete = False
    cust.x_axis.majorGridlines = None
    cust.visible_cells_only = False
    data = Reference(ws, min_col=24, min_row=8, max_row=helper_end)
    cust.add_data(data, titles_from_data=True)
    cust.set_categories(cats)
    for i, color in enumerate(helper["color_hex"]):
        point = DataPoint(idx=i)
        point.graphicalProperties.solidFill = color.lstrip("#")
        cust.series[0].dPt.append(point)
    ws.add_chart(cust, "M8")

    # --- Next best actions --------------------------------------------------
    ws.merge_cells("A23:T31")
    top = summary.iloc[0]
    at_risk_rev = kpis["revenue_at_risk"]
    cannot = summary[summary["segment"] == "Cannot Lose Them"].iloc[0]
    new = summary[summary["segment"] == "New Customers"].iloc[0]
    potential = summary[summary["segment"] == "Potential Loyalist"].iloc[0]
    panel = (
        "WHAT TO DO NEXT\n"
        f"1.  Protect {top['segment']}: {top['customer_share']:.0%} of customers, "
        f"{top['revenue_share']:.0%} of revenue. Reward loyalty with access, not discounts.\n"
        f"2.  Recover ${at_risk_rev:,.0f} at risk ({kpis['revenue_at_risk_share']:.0%} of revenue). "
        f"Start with Cannot Lose Them: {cannot['customers']:,.0f} customers, "
        f"${cannot['revenue']:,.0f} historical revenue.\n"
        f"3.  Activate {new['customers']:,.0f} new customers: a 30-day second-purchase journey "
        f"is the cheapest revenue in the base.\n"
        f"4.  Grow {potential['customers']:,.0f} potential loyalists with loyalty enrolment "
        f"and a second/third purchase nudge.\n"
        f"5.  Suppress Lost and Hibernating from paid media; test win-back only where payback is proven."
    )
    cell = ws["A23"]
    cell.value = panel
    cell.font = font(9.5, color=INK)
    cell.alignment = Alignment(wrap_text=True, vertical="center", indent=1)
    for r in range(23, 32):
        for c in range(1, 21):
            ws.cell(row=r, column=c).fill = fill(LIGHT)
            ws.cell(row=r, column=c).border = Border(
                left=Side(style="thin", color=GRID) if c == 1 else None,
                right=Side(style="thin", color=GRID) if c == 20 else None,
                top=Side(style="thin", color=GRID) if r == 23 else None,
                bottom=Side(style="thin", color=GRID) if r == 31 else None,
            )
        ws.row_dimensions[r].height = 17

    ws.merge_cells("A33:T33")
    ws["A33"] = ("Snapshot date drives recency · refresh monthly · segment detail and playbook are on the "
                 "Segment Summary and Playbook tabs · hold out 5-10% of each segment to measure lift")
    ws["A33"].font = font(8.5, italic=True, color=MUTED)

    ws.print_area = "A1:T33"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def build() -> Path:
    kpis, summary, rfm, playbook, counts, revenue_matrix, tx, validation = load_data()

    wb = Workbook()
    ws_start = wb.active
    ws_start.title = "Start Here"
    ws_dash = wb.create_sheet("Dashboard")
    ws_rfm = wb.create_sheet("RFM Customers")
    ws_summary = wb.create_sheet("Segment Summary")
    ws_matrix = wb.create_sheet("Score Matrix")
    ws_play = wb.create_sheet("Playbook")
    ws_tx = wb.create_sheet("Transactions")

    build_start_here(ws_start, kpis, summary, validation)
    build_rfm_customers(ws_rfm, rfm)
    build_segment_summary(ws_summary, summary)
    build_score_matrix(ws_matrix, counts, revenue_matrix, rfm)
    build_playbook(ws_play, playbook)
    build_transactions(ws_tx, tx)
    build_dashboard(ws_dash, summary, kpis, rfm)  # after Segment Summary exists

    tab_colors = {
        "Start Here": NAVY, "Dashboard": TEAL, "RFM Customers": "5B8FF9",
        "Segment Summary": "0FA3A3", "Score Matrix": "7C6FE8",
        "Playbook": AMBER, "Transactions": "8A94A6",
    }
    for name, color in tab_colors.items():
        wb[name].sheet_properties.tabColor = color

    wb.active = 0
    wb.calculation.fullCalcOnLoad = True
    wb.properties.title = "RFM Customer Segmentation"
    wb.properties.subject = "Recency, Frequency, Monetary segmentation for targeted marketing"
    wb.properties.creator = "RFM Segmentation Demo"
    wb.properties.description = "Synthetic retail dataset; snapshot 2026-12-01."

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    wb.save(XLSX_PATH)
    return XLSX_PATH


if __name__ == "__main__":
    path = build()
    print(f"Workbook written: {path}")
    print(f"Size: {path.stat().st_size / 1024:.0f} KB")
