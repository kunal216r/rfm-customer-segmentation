# Power BI build guide

This folder is a **build kit** for the Power BI layer of the RFM project. The
CSV star schema, DAX and theme are ready; the report itself is assembled in
Power BI Desktop in about 30-45 minutes. No Power BI file is shipped because a
`.pbix` cannot be produced reliably headlessly - this kit is the reproducible
alternative.

```
powerbi/
  power_query.m       Power Query (M) for the 4 tables + DataFolder parameter
  measures.dax        ~45 DAX measures, grouped and format-annotated
  theme.json          Navy / teal report theme with the 11 segment colours
  BUILD_GUIDE.md      this file - model, load, build, validate, publish
  report_layout.md    page-by-page visual specs (position, fields, formatting)
```

The report should look like `outputs/charts/05_dashboard_preview.png` and the
`Dashboard` sheet of `outputs/RFM_Customer_Segmentation.xlsx`. Use both as the
visual reference.

---

## 1. Before you start

| Requirement | Notes |
|---|---|
| Power BI Desktop | Any build from 2023 onward; DAX uses `REMOVEFILTERS`, `RANKX`, `DATESINPERIOD` |
| Project outputs | Run `python src/run_all.py` first so `outputs/*.csv` exist |
| Canvas | 16:9, 1280 x 720, page background `#F4F7FA` |
| Fonts | Segoe UI / Segoe UI Semibold (default on Windows) |

The four source tables are in `outputs/`:

| File | Rows | Grain | Role |
|---|---:|---|---|
| `fact_sales.csv` | 37,704 | one product line per order | sales fact |
| `dim_customer.csv` | 4,000 | one customer | RFM snapshot + attributes |
| `dim_segment.csv` | 11 | one segment | playbook, colour, priority, budget |
| `dim_date.csv` | 1,461 | one calendar day | date dimension |

> The dataset is synthetic but internally consistent: 4,000 customers, 20,044
> orders, 37,704 lines, $4,176,811 revenue, window 2023-01-15 to 2026-11-30,
> snapshot 2026-12-01.

---

## 2. Load the data

1. **Get data > Text/CSV** is fine for a one-off, but use Power Query so the
   path is parameterised:
   - Home > **Transform data** > **Manage Parameters > New Parameter**
     - Name `DataFolder`, Type `Text`, Current value
       `C:\...\rfm_customer_segmentation\outputs`
   - For each table, **New Source > Blank Query > Advanced Editor**, paste the
     matching block from `power_query.m`, rename the query exactly
     `dim_date`, `dim_segment`, `dim_customer`, `fact_sales`.
2. In **Data view**, confirm:
   - `fact_sales[revenue]` is a decimal number (currency is fine).
   - `dim_customer[email_opt_in]` and `[is_vip]` are True/False.
   - `dim_date[Date]`, `fact_sales[order_date]` and the customer dates are Date.
3. Set **Sort by column** (Model view, select column > Sort by column):
   - `dim_segment[segment]` -> `segment_order`
   - `dim_customer[Recency Band]` -> `Recency Band Order`
   - `dim_customer[Frequency Band]` -> `Frequency Band Order`
   - `dim_customer[Monetary Band]` -> `Monetary Band Order`
   - `dim_date[MonthYear]` -> `MonthYearSort`
4. Select `dim_date` > **Table tools > Mark as date table** > `Date`.
5. Data categories: `dim_customer[country]` and `fact_sales[country]` ->
   **Country**; `dim_segment[color_hex]` stays text.

---

## 3. Model

Create three relationships (Model view, drag key to key):

```
dim_date[Date]              1 ──── *  fact_sales[order_date]
dim_customer[customer_id]   1 ──── *  fact_sales[customer_id]
dim_segment[segment]        1 ──── *  dim_customer[segment]
```

- All single-direction, dimension -> fact.
- Hide from Report view: `fact_sales[order_date]`, `fact_sales[customer_id]`,
  `dim_customer[segment_order]`, the `* Order` sort columns, `dim_segment[color_hex]`.
- The design is a **galaxy** with one shared fact: `dim_segment` filters
  `dim_customer` filters `fact_sales`. Segment revenue therefore flows through
  the customer dimension; that is what makes "revenue by segment" work without
  duplicating segment keys on the fact table.

Why RFM is pre-computed: recency is defined against a fixed snapshot
(2026-12-01). Computing it in DAX against `TODAY()` would silently change every
score on refresh. The Python/SQL pipeline owns scoring; Power BI owns
presentation. This is also why the RFM scores reconcile 100% with the SQL and
Excel outputs.

---

## 4. Measures

Paste the blocks from `measures.dax` into **Modelling > New measure** (one
measure per block, name before the `=`). Set the format string shown in the
comment. Organise them into display folders:

| Folder | Measures |
|---|---|
| 01 Volume | Total Revenue, Total Orders, Order Lines, Active Customers, Customer Base, Average Order Value, Revenue per Customer, Orders per Customer, Average Discount |
| 02 RFM | Average Recency, Median Recency, Average Frequency, Average Monetary, Customer Revenue, Median Monetary, Revenue at Risk, Revenue at Risk %, Revenue at Risk Customers, VIP Customers, VIP Share, Email Opt-in %, Loyalty Member % |
| 03 Mix | % of Customers, % of Revenue, Value Index, Segment Rank by Revenue, Segment Priority, Budget Share, Expected Lift, Projected Lift, Projected Lift % |
| 04 Narrative | Selected Segment, Selected Objective, Selected Action, Selected Offer, Selected Channel, Selected Cadence, Priority Label, Snapshot Label |
| 05 Time | Revenue PM, Revenue MoM %, Revenue LY, Revenue YoY %, Orders PM, AOV PM, Rolling 90d Revenue, New Customers in Period |
| 06 Formatting | Segment Colour, Risk Colour, Heatmap Shade |

Sanity checks after loading (they should match `outputs/kpis.json`):

| Measure | Expected |
|---|---:|
| Total Revenue | $4,176,811 |
| Total Orders | 20,044 |
| Customer Base | 4,000 |
| Average Order Value | $208.38 |
| Revenue at Risk | $1,464,044 |
| Revenue at Risk % | 35.0% |
| VIP Customers | 504 |
| Email Opt-in % | 56.8% |
| Projected Lift | $306,576 |

---

## 5. Theme

**View > Themes > Browse for themes** > `theme.json`. This sets:

- the 11 segment colours in lifecycle order (Champions navy -> Lost grey),
- white visuals with `#D9E2EC` borders and 6 px radius on the `#F4F7FA` page,
- navy titles, muted labels, light gridlines,
- table/matrix header band `#F4F7FA` with zebra rows `#F9FBFD`.

The segment colours matter: the Excel workbook, PNG chart pack and Power BI
report all use the same hex values, so a reader can move between artefacts
without re-learning the legend.

---

## 6. Pages

Build four pages. Exact coordinates and field wells are in
`report_layout.md`; this is the intent of each page.

1. **Executive overview** - four KPI cards (customers, revenue, AOV, revenue at
   risk), revenue by segment with data labels, customers by segment, a
   R x F customer heatmap, and a "what to do next" text panel driven by the
   selected segment.
2. **Segment deep dive** - segment selector (slicer), KPI strip, customer vs
   revenue mix chart, a detail table with the playbook columns, and the
   projected-lift bar by segment. This is the page a marketing manager would
   live in.
3. **RFM grid** - two matrices (customers and revenue by R x F) with conditional
   formatting, recency/frequency/monetary distribution columns, and the value
   tier split. This is the analytical page.
4. **Customer action list** - drill-through target from any segment: customer
   table with name, segment, R/F/M, recency, monetary, offer, channel. Export
   this to CSV for the CRM team.

Interaction rules:

- Page 1 segment bar -> cross-filters the heatmap and the action panel.
- Page 2 slicer -> filters everything except the snapshot KPI cards, which use
  `REMOVEFILTERS` where appropriate.
- Page 4 is a drill-through page reached by right-clicking a segment; it must
  show the selected segment in the page title (use `Selected Segment`).

---

## 7. Validate before publishing

1. Compare the KPI cards to `outputs/kpis.json`.
2. Compare the segment table to `outputs/segment_summary.csv` - customers and
   revenue should tie to the dollar.
3. Cross-check "Projected Lift" total with the Excel `Segment Summary` total
   ($306,576).
4. Check that the 11 segment colours match `dim_segment[color_hex]`; Champions
   must be navy, Cannot Lose Them crimson, Lost grey.
5. Test a date slicer: revenue/orders/AOV move, RFM averages and segments do
   not (by design - they are snapshot metrics). Put that caveat in the report
   footer so nobody misreads it.

---

## 8. Publish and refresh

- **Publish** to a workspace, then set the dataset's scheduled refresh if the
  CSVs are replaced by a database extract. For this demo the data is static.
- If you swap in real data: keep the column names and the snapshot convention,
  rerun `src/rfm.py` with `--snapshot`, and point `DataFolder` at the new
  outputs. The report will rebind without visual changes.
- For a production semantic model, replace the CSV queries with a warehouse
  view that exposes the same four tables. The DAX does not need to change.

---

## 9. What is intentionally not in the kit

- No `.pbix`: binary report files are not diffable and cannot be generated
  headlessly. The kit plus the layout spec is reproducible and reviewable.
- No incremental refresh or gateway setup: out of scope for a static demo.
- No RLS: a real deployment would add a region/owner role on `dim_customer`.
  The model is ready for it (single-direction relationships, one customer row
  per key).
