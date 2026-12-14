# RFM Customer Segmentation for Targeted Marketing

[![pipeline](https://github.com/kunal216r/rfm-customer-segmentation/actions/workflows/ci.yml/badge.svg)](https://github.com/kunal216r/rfm-customer-segmentation/actions/workflows/ci.yml)

An end-to-end customer segmentation project: synthetic retail transactions are
scored with **Recency, Frequency and Monetary (RFM)** analysis in Python and SQL,
then packaged for three audiences:

- **Analysts** - reproducible Python pipeline and a validated SQL warehouse.
- **Marketers** - a formatted Excel workbook with segment KPIs and a campaign playbook.
- **Executives** - a Power BI build kit and a dashboard mock-up.

The point is not the segmentation itself (RFM is old and simple). The point is
the **decision layer**: which customers to protect, which to grow, which to
win back, what to offer each group, and what it is worth.

```
rfm_customer_segmentation/
├── data/                       synthetic source data (CSV)
├── sql/                        SQLite + PostgreSQL RFM pipelines
├── src/                        Python pipeline (data, scoring, SQL, Excel, charts)
├── outputs/                    generated tables, workbook, charts, validation
├── powerbi/                    DAX, Power Query, theme, model + layout guide
├── .vscode/                    interpreter, tasks and debug configs
├── .github/workflows/ci.yml    GitHub Actions: pipeline + parity gate
├── requirements.txt
└── README.md
```

## Preview

![Executive dashboard](outputs/charts/05_dashboard_preview.png)

| Where the revenue sits | The RFM grid |
|---|---|
| ![Revenue by segment and share](outputs/charts/01_segment_value.png) | ![RFM heatmap](outputs/charts/02_rfm_heatmap.png) |

| Value over/under-index | Recency vs monetary (win-back map) |
|---|---|
| ![Segment value map](outputs/charts/03_segment_map.png) | ![Recency vs monetary](outputs/charts/04_recency_monetary.png) |

The formatted workbook is at
`outputs/RFM_Customer_Segmentation.xlsx`; the Power BI layout reference is in
`powerbi/report_layout.md`.

---

## Headline results

Snapshot **2026-12-01** · 4,000 customers · 20,044 orders · 37,704 lines ·
**$4,176,811** revenue · **$208.38** average order value.

| Metric | Value |
|---|---:|
| Active customers | 4,000 |
| Champions | 516 customers (12.9%) → **37.2% of revenue** |
| Cannot Lose Them | 430 customers (10.8%) → 20.8% of revenue |
| Revenue at risk | **$1,464,044 (35.0%)** across 1,322 customers |
| VIP customers (M5, F4+, R3+) | 504 |
| Email opt-in | 56.8% |
| Projected lift from the plan | **$306,576** (illustrative assumptions) |

The striking result is concentration: **Champions are one in eight customers but
more than a third of revenue**, while **Cannot Lose Them** - high past value but
lapsed - hold another fifth. Together those two groups are 23.7% of customers and
**58% of revenue**. That is where the retention budget belongs.

---

## Quick start

Requires Python 3.10+ (tested on 3.11.7). On Windows PowerShell:

```powershell
cd "C:\Users\Lenovo\OneDrive\Dokumen\AI Projects\rfm_customer_segmentation"

py -3.11 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

python src\run_all.py
```

`run_all.py` runs five stages and stops on the first failure:

| Stage | Script | Output |
|---|---|---|
| 1 Data | `src/generate_data.py` | `data/transactions.csv`, `data/customers.csv` |
| 2 Python | `src/rfm.py` | scored customers, segment summary, RFM matrices, KPI JSON |
| 3 SQL | `src/run_sql.py` | `outputs/rfm.db`, SQL outputs, parity report |
| 4 Excel | `src/build_excel.py` | `outputs/RFM_Customer_Segmentation.xlsx` |
| 5 Charts | `src/build_charts.py` | `outputs/charts/*.png` |

Useful flags:

```powershell
python src\run_all.py --regenerate     # rebuild the synthetic data (seed 42)
python src\run_all.py --skip-sql       # faster loop while editing Excel/charts
python src\run_all.py --skip-excel --skip-charts
```

Each stage also runs standalone:

```powershell
python src\rfm.py --snapshot 2026-12-01
python src\run_sql.py --snapshot 2026-12-01
python src\build_excel.py
python src\build_charts.py
```

The checked-in `venv/` is machine-specific; create your own as above.

### Run it in VS Code

1. Open the **project folder** (the one containing `src/`, not its parent) with
   `File > Open Folder...`.
2. Install the recommended extensions when prompted, or accept
   `ms-python.python` at minimum.
3. `Ctrl+Shift+P` -> **Python: Select Interpreter** ->
   `.\venv\Scripts\python.exe`. The workspace already points at this path in
   `.vscode/settings.json`.
4. Open the Command Palette -> **Tasks: Run Task** -> **RFM: Full pipeline**.
   The same tasks are available from `Terminal > Run Task...`:

   | Task | What it does |
   |---|---|
   | RFM: Full pipeline | All five stages, default build task (`Ctrl+Shift+B`) |
   | RFM: Regenerate data + full pipeline | Rebuilds the dataset first |
   | RFM: Score only (Python) | Fast loop for `rfm.py` changes |
   | RFM: SQL parity check | Rebuilds `rfm.db` and validates |
   | RFM: Rebuild Excel | Workbook only |
   | RFM: Rebuild charts | PNG pack only |
   | RFM: Open workbook | Opens the `.xlsx` |
   | RFM: Open dashboard preview | Opens the 16:9 mock |

5. To debug, open **Run and Debug** (`Ctrl+Shift+D`) and choose
   `RFM: run_all.py` (or `RFM: score only`). Breakpoints work in every stage
   because the tasks and launches share the same project interpreter.

> macOS/Linux: replace `venv/Scripts/python.exe` with `venv/bin/python` in
> `.vscode/settings.json`, `tasks.json` and `launch.json`. Everything else is
> platform-independent.

### Publish to GitHub

`venv/`, `outputs/rfm.db` and the PDF previews are ignored by `.gitignore`, so the
tracked project is about 17 MB - well inside GitHub's limits. To publish your own
copy, pick one route:

**VS Code (no CLI needed)**

1. Open **Source Control** (`Ctrl+Shift+G`).
2. Click **Publish Branch** (or **Publish to GitHub** in the `...` menu).
3. Choose the account, repository name (`rfm-customer-segmentation`) and
   **public** or **private**. VS Code creates the repo and pushes.

**Git CLI**

```powershell
# create an empty repo on github.com first (no README, no .gitignore)
git remote add origin https://github.com/<your-user>/rfm-customer-segmentation.git
git branch -M main
git push -u origin main
```

If `gh` is installed and authenticated, one command does both:

```powershell
gh repo create rfm-customer-segmentation --public --source=. --remote=origin --push
```

After pushing, GitHub renders the four chart PNGs in the Preview section above
directly from the repository.

---

## Deliverables

### 1. Python and SQL

The scoring engine is intentionally implemented twice so it can be validated:

**`src/rfm.py`** - pandas pipeline:

1. Aggregate transactions to one row per customer: last purchase, first purchase,
   distinct orders, net revenue, average order value, favourite category,
   preferred channel.
2. Score each metric into quintiles 1-5. Recency is inverted (5 = most recent).
   Python uses `rank(method="first")` + `qcut` to reproduce SQL `NTILE(5)`,
   including tie-breaking.
3. Map the R x F pair to one of 11 segments via `SEGMENT_GRID`.
4. Derive `M_score` into `value_tier` (High / Medium / Low) and a stricter `is_vip`
   flag. **Monetary does not change the behavioural segment** - it only sets value
   tier, which keeps "recent but small" customers in New/Promising rather than
   mislabelling them as Champions.
5. Export CSV/JSON tables for Excel, Power BI and downstream use.

**`sql/rfm_pipeline_sqlite.sql`** - the same logic in SQL: staging tables,
parameterised snapshot, customer aggregation, `NTILE(5)` scoring, segment `CASE`
grid, value tier, a scored view and a segment summary view. `src/run_sql.py`
executes it in SQLite, exports results, and compares them row by row with the
pandas output.

**`sql/rfm_pipeline_postgres.sql`** - PostgreSQL dialect with the same logic and
notes on the differences (`julianday` → `DATE_PART`, `NTILE` behaviour, parameter
handling).

Scoring window: orders from **2023-01-15** to **2026-11-30**; recency measured
from **2026-12-01**.

### 2. Excel workbook

`outputs/RFM_Customer_Segmentation.xlsx` - 7 sheets, no macros:

| Sheet | What it does |
|---|---|
| **Start Here** | Business question, 6-step method, headline KPIs, workbook map |
| **Dashboard** | 4 KPI cards, revenue by segment, customers by segment, "what to do next" panel |
| **RFM Customers** | All 4,000 customers with R/F/M scores, segment, value tier, offer, channel; sortable table |
| **Segment Summary** | 11 segments by priority/revenue: customers, revenue, recency, frequency, monetary, budget %, expected lift |
| **Score Matrix** | R x F matrices for customer counts and revenue, plus segment colour key |
| **Playbook** | Objective, action, offer, channel, cadence, KPI, what to avoid, budget share |
| **Transactions** | 37,704 source lines for auditing and pivot work |

Formatting: native bar charts, conditional data bars, frozen headers, autofilters,
print areas set to one page, tab colours, and dynamic date text driven by the
pipeline. Currency is compacted on the dashboard (`$4.18M`, `$1.46M`) because the
author machine uses Indian digit grouping (`en-IN`), which Excel applies per
system locale and cannot be overridden per workbook. The raw customer table still
shows full dollars because every value is below 100,000.

### 3. Power BI build kit

A `.pbix` is a binary file that cannot be produced reliably in a headless build,
so the project ships the **reproducible parts** instead of a screenshot of a
report:

| File | Contents |
|---|---|
| `powerbi/power_query.m` | M queries for `fact_sales`, `dim_customer`, `dim_segment`, `dim_date`, plus analysis bands and a `DataFolder` parameter |
| `powerbi/measures.dax` | ~45 measures: volume, RFM profile, mix, ranking, playbook narrative, time intelligence, conditional-formatting helpers |
| `powerbi/theme.json` | Navy/teal theme, the 11 segment colours, page/table/card defaults |
| `powerbi/BUILD_GUIDE.md` | Load, model, measures, validation, publish, refresh |
| `powerbi/report_layout.md` | Page-by-page visual spec: positions, fields, formatting, interactions |

The star schema (`fact_sales` + `dim_customer` + `dim_segment` + `dim_date`) is
also exported as CSVs, so the kit can be rebuilt from scratch in 30-45 minutes.

### 4. Chart pack

`outputs/charts/*.png` (matplotlib, 150 dpi):

- `01_segment_value.png` - revenue by segment and customer-share vs revenue-share.
- `02_rfm_heatmap.png` - the R x F grid for customers and revenue.
- `03_segment_map.png` - value over/under-index bubble map.
- `04_recency_monetary.png` - recency vs monetary scatter, the win-back map.
- `05_dashboard_preview.png` - 16:9 executive dashboard mock (Power BI reference).

Static images use explicit `$K`/`$M` formatting, so they are immune to the
system's lakh-grouping behaviour.

---

## The segmentation

### Score definitions

| Dimension | Definition | Scoring |
|---|---|---|
| **R**ecency | Days from last purchase to 2026-12-01 | Quintiles, inverted: 5 = most recent |
| **F**requency | Distinct orders in the window | Quintiles: 5 = most orders |
| **M**onetary | Net revenue in the window (after discount) | Quintiles: 5 = highest spend |

Segments come from the **R x F grid** (below). M sets value tier and VIP status,
not the segment name. This avoids the classic RFM trap where a single large
purchase promotes a one-off customer to "Champions".

### Segment grid (R rows x F columns)

| R \ F | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| **5** (recent) | New | New | Potential Loyalist | Loyal | Champions |
| **4** | Promising | Potential Loyalist | Potential Loyalist | Loyal | Champions |
| **3** | About to Sleep | Needing Attention | Needing Attention | Loyal | Champions |
| **2** | Hibernating | Hibernating | At Risk | At Risk | Cannot Lose Them |
| **1** (lapsed) | Lost | Lost | Lost | Cannot Lose Them | Cannot Lose Them |

### Segment results

| # | Segment | Priority | Customers | % Cust | Revenue | % Rev | Avg recency | Avg orders | Avg value |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Champions | 1 | 516 | 12.9% | $1,553,483 | 37.2% | 42 | 13.1 | $3,011 |
| 2 | Cannot Lose Them | 1 | 430 | 10.8% | $870,099 | 20.8% | 276 | 9.4 | $2,023 |
| 3 | Loyal Customers | 2 | 455 | 11.4% | $546,566 | 13.1% | 60 | 5.9 | $1,201 |
| 4 | At Risk | 3 | 400 | 10.0% | $366,032 | 8.8% | 160 | 4.8 | $915 |
| 5 | Potential Loyalist | 3 | 371 | 9.3% | $216,184 | 5.2% | 43 | 3.0 | $583 |
| 6 | Customers Needing Attention | 4 | 380 | 9.5% | $207,946 | 5.0% | 88 | 3.0 | $547 |
| 7 | Lost | 5 | 501 | 12.5% | $187,250 | 4.5% | 391 | 2.3 | $374 |
| 8 | New Customers | 2 | 426 | 10.7% | $105,329 | 2.5% | 18 | 1.2 | $247 |
| 9 | Hibernating | 5 | 269 | 6.7% | $81,556 | 2.0% | 157 | 1.7 | $303 |
| 10 | Promising | 3 | 140 | 3.5% | $22,399 | 0.5% | 45 | 1.0 | $160 |
| 11 | About to Sleep | 4 | 112 | 2.8% | $19,967 | 0.5% | 90 | 1.0 | $178 |
| | **Total** | | **4,000** | **100%** | **$4,176,811** | **100%** | 136 | 5.0 | $1,044 |

Priority is the action urgency: 1 = protect now, 5 = low-cost recycle. It is not
the same as revenue rank - New Customers are priority 2 because a second purchase
is the cheapest revenue available, even though their current revenue share is small.

---

## Campaign playbook

Budget shares sum to 100% of a fixed retention budget. Expected lift is an
**illustrative planning assumption**, not a measured uplift; the workbook labels
it as such.

| Segment | Objective | Offer / action | Channel | Cadence | Budget | Assumed lift |
|---|---|---|---:|---:|---:|---:|
| Champions | Protect & amplify advocacy | VIP access, double points, referral credit - no blanket discount | Email + app + community | Weekly | 10% | 4% |
| Loyal Customers | Grow basket & frequency | Bundle-and-save 10%, tiered loyalty bonus | Email + app | Bi-weekly | 15% | 7% |
| Potential Loyalist | Convert to habit | Loyalty enrolment = 15% off next 2 orders | Email + SMS | Every 2 weeks | 12% | 12% |
| New Customers | Activate the first repeat | 15% off second order within 30 days | Email + SMS onboarding | Days 0/3/7/21 | 10% | 15% |
| Promising | Build a buying habit | Free shipping threshold + 10% category offer | Email + paid retargeting | Every 3 weeks | 8% | 10% |
| Needing Attention | Re-engage before they drift | 10% win-back + free returns | Email + paid social | Every 2 weeks | 8% | 8% |
| About to Sleep | Prevent silent churn | 12% off + free shipping, ask what changed | Email + SMS | Every 3 weeks | 10% | 6% |
| At Risk | Win back high past value | 20% off, 14-day expiry; call high-value customers | Email + phone | 2 attempts / 10 days | 10% | 9% |
| Cannot Lose Them | Save the relationship | Bespoke VIP offer + service recovery, account manager | Phone + email | Within 7 days | 9% | 12% |
| Hibernating | Low-cost reactivation | Seasonal catalogue, no deep discount | Programmatic + email | Quarterly | 5% | 4% |
| Lost | Suppress & recycle cheaply | Last-chance 25% or survey incentive | Email only | Quarterly | 3% | 2% |

What the plan is worth: applying each segment's assumed lift to its revenue gives
**$306,576** of projected incremental revenue. Treat that as a planning envelope
to be tested, not a forecast. The next step is a holdout: keep 5-10% of each
segment out of the campaign and measure the real difference.

### What to do on Monday

1. **Protect Champions.** 13% of customers, 37% of revenue, average 42 days since
   last order. Give access and recognition, not discounts. A blanket 20% discount
   to this group destroys more margin than it protects.
2. **Call the top of Cannot Lose Them.** 430 customers, $870K historical revenue,
   average 276 days lapsed. This is the highest-value win-back list in the business.
   Prioritise by monetary value and route to phone, not email.
3. **Fix the New Customer leak.** 426 customers bought recently but only 1.2 orders
   on average. A 30-day second-purchase journey is the cheapest revenue in the plan
   (15% assumed lift).
4. **Do not over-invest in Lost.** 501 customers, 4.5% of revenue, 391 days lapsed.
   Suppress from paid media and run one low-cost quarterly win-back.

---

## Validation

The Python and SQL pipelines are independent implementations. `run_sql.py`
compares them customer by customer:

```json
{
  "python_customers": 4000,
  "sql_customers": 4000,
  "recency_match_rate": 1.0,
  "frequency_match_rate": 1.0,
  "monetary_match_rate": 1.0,
  "r_score_match_rate": 1.0,
  "f_score_match_rate": 1.0,
  "m_score_match_rate": 1.0,
  "segment_match_rate": 1.0,
  "segment_mismatches": 0,
  "status": "PASS"
}
```

Artefacts: `outputs/validation.json`, `outputs/sql/sql_rfm_scored.csv`,
`outputs/sql/sql_segment_summary.csv`. The full report is in
`outputs/validation.json`; the run stops if parity drops below 100%.

Additional checks built into the pipeline:

- segment customer counts and revenue reconcile to the transaction total;
- budget shares sum to 100;
- the Excel workbook is re-opened with openpyxl and checked for all 7 sheets;
- chart renders are checked for text overflow (development-time QA).

GitHub Actions runs the whole pipeline on every push and fails the build if
parity drops below 100% (`.github/workflows/ci.yml`), then uploads the workbook
as a build artifact.

---

## Data dictionary (main outputs)

`outputs/dim_customer.csv` - one row per customer:

| Column | Meaning |
|---|---|
| `recency_days` | Days from last purchase to the snapshot |
| `frequency` | Distinct orders in the window |
| `monetary` | Net revenue in the window |
| `R_score`, `F_score`, `M_score` | Quintile scores 1-5 (5 = best) |
| `rfm_score` | Concatenated score, e.g. `545` |
| `segment` | One of the 11 behavioural segments |
| `value_tier` | High / Medium / Low from `M_score` |
| `is_vip` | `M_score = 5` and `F_score >= 4` and `R_score >= 3` |
| `revenue_at_risk` | Monetary value counted as at risk (0 for healthy segments) |
| `offer`, `recommended_channel`, `cadence` | Next best action from the playbook |

`outputs/fact_sales.csv` - one row per order line (product, quantity, price,
discount, net revenue, channel, country).

`outputs/dim_segment.csv` - 11 rows: objective, action, offer, channel, cadence,
budget share, expected lift, KPI, what to avoid, colour.

`outputs/dim_date.csv` - calendar dimension 2023-01-01 to 2026-12-31 with
month/year/weekday attributes.

---

## Design decisions

**Why synthetic data?** No dataset was supplied. The generator (`seed=42`)
creates realistic behaviour: heavy-tailed monetary values, recency-dependent
purchase rates, seasonality, discounts, channel and category preferences. It is
reproducible and safe to publish. Swap in a real extract with the same columns
and rerun.

**Why quintiles instead of fixed thresholds?** Fixed cut-offs do not transfer
between businesses. Quintiles keep segments balanced and comparable over time;
the trade-off is that scores are relative, so a "5" is "top 20% of this base",
not an absolute standard. For a production system, recalibrate on a rolling
12-month window and keep the snapshot explicit.

**Why 11 segments?** The R x F grid is readable and actionable. Adding M to the
grid multiplies cells without adding much targeting value, because monetary is
better used as a value tier and VIP flag. Fewer segments would blur the
"recent vs lapsed" distinction that drives the whole plan.

**Why Excel *and* Power BI?** They serve different jobs. Excel is where a
marketing team filters, comments and exports lists; Power BI is where the
executive sees the trend and the mix. The same numbers and colours appear in
both, so the conversation stays consistent.

**Why compact currency?** The build machine uses `en-IN`, so Excel renders
`1000000` as `10,00,000`. That is a system locale setting, not a workbook
setting. Dashboard cards use `$4.18M`, charts use `$0.0M` axes, and the chart
pack formats explicitly in matplotlib. The raw data is untouched.

---

## Limitations and production notes

- **Snapshot drift.** Recency is fixed to 2026-12-01. In production, rerun
  scoring monthly against a new snapshot; do not compute recency from `TODAY()`
  inside the BI layer or the scores will silently drift between refreshes.
- **Relative scores.** Quintiles depend on the customer base. If the base
  changes sharply, historical and current scores are not directly comparable.
- **No causal lift.** Expected lift is a planning assumption. Only a holdout
  test can establish incremental impact.
- **No margin data.** Revenue is net of discount but not cost of goods, so
  "value" means revenue, not profit. A margin column would change the budget
  allocation, especially for discount-heavy segments.
- **One-off purchases.** `is_vip` requires frequency >= 4, which deliberately
  excludes high-spend one-off buyers. They may deserve a separate concierge
  treatment outside RFM.
- **Static demo.** The Power BI kit uses CSV imports. A production model should
  point at a warehouse view and add incremental refresh; the DAX does not change.

---

## Portfolio notes

If you are using this as a portfolio piece, the parts worth talking about are:

- the **dual implementation and 100% parity check** - it proves the SQL and
  pandas logic agree rather than assuming it;
- the **M-only value tier** decision - a deliberate response to a known RFM
  failure mode;
- the **decision layer** - every segment has an objective, offer, channel,
  cadence, budget share, KPI and an explicit thing to avoid;
- the **delivery split** - SQL/Python for reproducibility, Excel for the working
  team, Power BI for the executive view;
- the **honesty about lift** - labelled as an assumption with a holdout plan,
  not presented as a result.

Numbers in this README are generated by the pipeline and match
`outputs/kpis.json` and `outputs/segment_summary.csv` at the checked-in snapshot.
