# Report layout reference

Canvas: **1280 x 720 px**, 16:9, page background `#F4F7FA`, outer padding 24 px.
Coordinates are `x, y, width, height` in pixels. Field wells use the exact table
and column names from `power_query.m`. Formatting assumes `theme.json` is
applied; only deviations are listed.

Shared elements on every page:

| Element | Position | Detail |
|---|---|---|
| Title | 24, 16, 760, 34 | 24 px Segoe UI Semibold, `#0F2B46` |
| Subtitle | 24, 50, 900, 22 | 10 px, `#5B6B7B`: snapshot, customers, orders, revenue |
| Footer | 24, 694, 1232, 18 | 8 px, `#8A94A6`: "Synthetic retail demo - RFM scores are relative quintiles. Segment metrics are snapshot-based." |
| Page nav | 1040, 16, 216, 40 | 4 page buttons, 10 px, active `#0FA3A3`, inactive `#5B6B7B` |

---

## Page 1 - Executive overview

Reference: `outputs/charts/05_dashboard_preview.png`.

### KPI cards (y = 92, h = 92)

| x | w | Label | Measure | Background |
|---:|---:|---|---|---|
| 24 | 296 | ACTIVE CUSTOMERS | `Customer Base` | `#0F2B46` |
| 336 | 296 | REVENUE | `Total Revenue` | `#0FA3A3` |
| 648 | 296 | AVERAGE ORDER VALUE | `Average Order Value` | `#F2A93B` |
| 960 | 296 | REVENUE AT RISK | `Revenue at Risk` | `#E4572E` |

Card styling: title off, category label 9 px white 80% opacity, value 26 px
white, background = the hex above, border off, 6 px radius. Value formats:
`#,##0`, `$#,##0`, `$#,##0.00`, `$#,##0`.

### Visuals

| Visual | Position | Fields | Formatting |
|---|---|---|---|
| Revenue by segment | 24, 200, 560, 304 | Y `dim_segment[segment]`, X `Total Revenue` | Horizontal bar; sort by revenue descending; data labels on, `$#,##0`; bars coloured by `Segment Colour` (fx > field value); title left "Revenue by segment"; axis `$0.0M` |
| Customers by segment | 600, 200, 320, 304 | Y `dim_segment[segment]`, X `Customer Base` | Horizontal bar; same sort; labels `#,##0`; same colour rule; title "Customers by segment"; axis `#,##0` |
| RFM heatmap | 936, 200, 320, 304 | Rows `dim_customer[R_score]`, Columns `dim_customer[F_score]`, Values `Customer Base` | Matrix, stepped layout off, totals on; background colour scale min `#EAF1F6`, max `#0F2B46`; font auto; title "Customers by R x F" |
| Action panel background | 24, 524, 1232, 158 | - | Rectangle, fill `#FFFFFF`, border `#D9E2EC`, 6 px radius |
| What to do next | 40, 536, 744, 134 | Static text box | 9.5 px, navy heading `WHAT TO DO NEXT`, 3 numbered lines (below) |
| Segment spotlight | 800, 536, 440, 134 | Multi-row card: `Selected Segment`, `Selected Objective`, `Selected Action`, `Selected Offer`, `Priority Label` | 9 px; values `#1B2A3A`; no title; background transparent; border off |

Action panel copy (keep it factual, it is generated from the same playbook as
the Excel workbook):

1. **Protect Champions** - 13% of customers, 37% of revenue. Reward with access
   and service, not blanket discounts.
2. **Recover $1.46M at risk** (35% of revenue). Start with Cannot Lose Them:
   430 customers, $870K historical revenue.
3. **Activate 426 new customers** with a 30-day second-purchase journey and grow
   371 potential loyalists through loyalty enrolment.

Interaction: clicking a segment bar filters the heatmap and the spotlight card;
Ctrl+click multi-selects. Add a **Reset filters** action button (bookmark
`Clear all`) at 1150, 536, 88, 28.

---

## Page 2 - Segment deep dive

### Left rail

| Visual | Position | Fields | Formatting |
|---|---|---|---|
| Segment slicer | 24, 88, 288, 300 | `dim_segment[segment]` | Vertical list, 11 items, single select off (multi allowed), search off, header "Segment" |
| Playbook card | 24, 404, 288, 278 | Multi-row card: `Priority Label`, `Selected Objective`, `Selected Action`, `Selected Offer`, `Selected Channel`, `Selected Cadence` | 9 px; card title "Playbook"; text wraps; no scrollbar (fits 6 rows) |

### KPI strip (y = 88, h = 88)

| x | w | Measure |
|---:|---:|---|
| 328 | 220 | `Customer Base` |
| 564 | 220 | `Total Revenue` |
| 800 | 220 | `% of Revenue` |
| 1036 | 220 | `Revenue at Risk` |

Format `#,##0`, `$#,##0`, `0.0%`, `$#,##0`. Card title = measure name, 9 px
muted; value 22 px navy. When multiple segments are selected these show the
combined totals.

### Visuals

| Visual | Position | Fields | Formatting |
|---|---|---|---|
| Segment table | 328, 192, 928, 316 | Rows `segment`; values `Customer Base`, `% of Customers`, `Total Revenue`, `% of Revenue`, `Average Recency`, `Average Frequency`, `Average Monetary`, `Budget Share`, `Expected Lift`, `Projected Lift` | Table; sort revenue desc; formats `#,##0`, `0.0%`, `$#,##0`, `0.0%`, `0.0`, `0.00`, `$#,##0`, `0.0%`, `0.0%`, `$#,##0`; header band `#F4F7FA`; total row on |
| Projected lift | 328, 524, 452, 158 | Y `segment`, X `Projected Lift` | Horizontal bar; labels `$#,##0`; single teal `#0FA3A3`; title "Projected lift by segment (USD)"; sort ascending so the largest is at the top |
| Value index | 796, 524, 452, 158 | Y `segment`, X `Value Index` | Horizontal bar; labels `0.00x`; bars > 1 navy, < 1 grey; reference line at 1.0; title "Revenue share / customer share" |

Note under the table: a segment with a value index above 1.0 earns more revenue
than its headcount implies; Champions are ~2.9x, Lost ~0.4x.

---

## Page 3 - RFM grid and distributions

### Matrices (y = 88, h = 300)

| Visual | Position | Fields | Formatting |
|---|---|---|---|
| Customers by R x F | 24, 88, 600, 300 | Rows `R_score`, Columns `F_score`, Values `Customer Base` | Matrix; background colour scale `#EAF1F6` -> `#0F2B46`; totals on; row/column headers 9 px; title "Customers by R x F" |
| Revenue by R x F | 632, 88, 600, 300 | Rows `R_score`, Columns `F_score`, Values `Customer Revenue` | Same layout; background scale `#FFFFFF` -> `#0FA3A3`; values `$#,##0`; title "Revenue by R x F" |

Sort both row headers 5 -> 1 (descending) so recent customers sit at the top.
The top-right cell is the Champions core; the bottom-left is lapsed low-value.

### Distribution columns (y = 404, h = 260)

| Visual | Position | Axis | Values | Formatting |
|---|---|---|---|---|
| Recency distribution | 24, 404, 396, 260 | `Recency Band` | `Customer Base` | Column chart; labels on `#,##0`; bars `#0FA3A3`; title "Customers by recency band" |
| Frequency distribution | 436, 404, 396, 260 | `Frequency Band` | `Customer Base` | Bars `#5B8FF9`; title "Customers by order count" |
| Monetary distribution | 848, 404, 396, 260 | `Monetary Band` | `Customer Base` | Bars `#7C6FE8`; title "Customers by lifetime value band" |

Add a text box at 24, 672, 1232, 20: "Bands are computed in Power Query from
the snapshot columns; change the thresholds there, not in DAX."

---

## Page 4 - Customer action list (drill-through)

Drill-through field: `dim_customer[segment]`. Page hidden from the nav; reach it
by right-clicking a segment on page 1 or 2 > Drill through.

| Visual | Position | Fields | Formatting |
|---|---|---|---|
| Back button | 24, 16, 32, 32 | - | Action > Back, icon only, `#0F2B46` |
| Dynamic title | 68, 16, 700, 34 | Card with `Selected Segment` | 22 px navy; prefix "Action list - " via card title; title text measure optional |
| Subtitle | 68, 50, 900, 22 | Text box | "Snapshot 2026-12-01 - sorted by monetary value - export for the CRM team" |
| KPI cards | 24, 88, 296, 88 each at x 24 / 336 / 648 / 960 | `Customer Base`, `Customer Revenue`, `Average Recency`, `Average Monetary` | Same card styling as page 1, colours navy/teal/amber/grey |
| Customer table | 24, 192, 1232, 460 | `customer_id`, `customer_name`, `country`, `segment`, `R_score`, `F_score`, `M_score`, `recency_days`, `frequency`, `monetary`, `value_tier`, `offer`, `recommended_channel` | Table; sort `monetary` desc; `monetary` `$#,##0`; conditional font colour on `recency_days` > 180 -> `#E4572E`; 8 px; no totals; "Export data" allowed |
| Footer | 24, 660, 1232, 20 | Text box | "Offer and channel come from dim_segment; update the playbook there and the report follows." |

Add a **drill-through filter card** (hidden behind the title) so the selected
segment is visible even if the user clears the visual: it also feeds the
`Selected Segment` measure used in the title.

---

## Optional tooltip page

Name: `Segment tooltip`, size 320 x 240, tooltip page on.

| Visual | Position | Fields |
|---|---|---|
| Segment name | 12, 12, 296, 24 | Card `Selected Segment`, 11 px semibold |
| KPI rows | 12, 44, 140, 168 | Multi-row card: `Customer Base`, `% of Customers`, `Total Revenue`, `% of Revenue`, `Revenue at Risk` |
| Value index | 160, 44, 148, 60 | Card `Value Index`, `0.00x` |
| Action | 12, 216, 296, 16 | Card `Selected Action`, 8 px, clipped |

Assign it as the tooltip for the segment bars on pages 1 and 2.

---

## Build order (fast path)

1. Theme + canvas + header/footer.
2. Page 1 KPI cards and three visuals, then the action panel.
3. Page 2 slicer, KPI strip, table, two bars.
4. Page 3 matrices and three distribution columns.
5. Page 4 drill-through and tooltip page.
6. Cross-filter checks against `outputs/kpis.json` and
   `outputs/segment_summary.csv`; then publish.
