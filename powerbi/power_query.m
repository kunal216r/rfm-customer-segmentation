// ============================================================================
//  RFM Customer Segmentation - Power Query (M)
//  Power BI Desktop > Home > Transform data > Advanced Editor
//
//  Create the queries in this order:
//    1  DataFolder   (parameter)
//    2  dim_date
//    3  dim_segment
//    4  dim_customer
//    5  fact_sales
//
//  Edit the DataFolder path once, then Refresh. Column types here are what the
//  DAX measures and relationships expect - do not rename columns.
// ============================================================================


// ----------------------------------------------------------------------------
// 1. DataFolder  - create as a Text parameter (Manage Parameters > New)
//    Name: DataFolder   Type: Text   Current value: <path to outputs folder>
//    If you prefer Advanced Editor, paste this instead:
// ----------------------------------------------------------------------------
let
    Source = "C:\Users\Lenovo\OneDrive\Dokumen\AI Projects\rfm_customer_segmentation\outputs"
        meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]
in
    Source


// ----------------------------------------------------------------------------
// 2. dim_date  - 1,461 rows, one per calendar day (2023-01-01 .. 2026-12-31)
//    After loading: Modelling > Mark as date table > Date
// ----------------------------------------------------------------------------
let
    Source = Csv.Document(
        File.Contents(DataFolder & "\dim_date.csv"),
        [Delimiter = ",", Columns = 12, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"Date", type date},
        {"Year", Int64.Type},
        {"Quarter", Int64.Type},
        {"Month", Int64.Type},
        {"MonthName", type text},
        {"MonthYear", type text},
        {"MonthYearSort", Int64.Type},
        {"Weekday", type text},
        {"WeekdayNum", Int64.Type},
        {"IsWeekend", type logical},
        {"DayOfMonth", Int64.Type},
        {"WeekOfYear", Int64.Type}
    })
in
    Typed


// ----------------------------------------------------------------------------
// 3. dim_segment  - 11 rows, one per RFM segment
//    Sort dim_segment[segment] by dim_segment[segment_order] in Model view.
// ----------------------------------------------------------------------------
let
    Source = Csv.Document(
        File.Contents(DataFolder & "\dim_segment.csv"),
        [Delimiter = ",", Columns = 13, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"segment", type text},
        {"segment_order", Int64.Type},
        {"priority", Int64.Type},
        {"color_hex", type text},
        {"objective", type text},
        {"recommended_action", type text},
        {"offer", type text},
        {"recommended_channel", type text},
        {"cadence", type text},
        {"budget_share", Int64.Type},
        {"expected_lift", type number},
        {"kpi", type text},
        {"avoid", type text}
    })
in
    Typed


// ----------------------------------------------------------------------------
// 4. dim_customer  - 4,000 rows, one per customer, RFM already scored
//    Adds analysis bands used by the distribution page.
// ----------------------------------------------------------------------------
let
    Source = Csv.Document(
        File.Contents(DataFolder & "\dim_customer.csv"),
        [Delimiter = ",", Columns = 35, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"customer_id", type text},
        {"customer_name", type text},
        {"country", type text},
        {"gender", type text},
        {"age_band", type text},
        {"acquisition_channel", type text},
        {"email_opt_in", type logical},
        {"loyalty_member", type logical},
        {"signup_date", type date},
        {"first_purchase", type date},
        {"last_purchase", type date},
        {"recency_days", Int64.Type},
        {"frequency", Int64.Type},
        {"monetary", Currency.Type},
        {"avg_order_value", Currency.Type},
        {"R_score", Int64.Type},
        {"F_score", Int64.Type},
        {"M_score", Int64.Type},
        {"rfm_score", type text},
        {"rfm_sum", Int64.Type},
        {"segment", type text},
        {"value_tier", type text},
        {"priority", Int64.Type},
        {"is_vip", type logical},
        {"favourite_category", type text},
        {"preferred_channel", type text},
        {"avg_days_between_orders", type number},
        {"monetary_per_active_day", type number},
        {"recommended_action", type text},
        {"offer", type text},
        {"recommended_channel", type text},
        {"cadence", type text},
        {"budget_share", Int64.Type},
        {"revenue_at_risk", Currency.Type},
        {"segment_order", Int64.Type}
    }),
    // --- Recency bands (sort column keeps buckets in order) -----------------
    WithRecencyBand = Table.AddColumn(Typed, "Recency Band", each
        if [recency_days] <= 30 then "0-30 days"
        else if [recency_days] <= 60 then "31-60 days"
        else if [recency_days] <= 90 then "61-90 days"
        else if [recency_days] <= 180 then "91-180 days"
        else if [recency_days] <= 365 then "181-365 days"
        else "365+ days", type text),
    WithRecencySort = Table.AddColumn(WithRecencyBand, "Recency Band Order", each
        if [recency_days] <= 30 then 1
        else if [recency_days] <= 60 then 2
        else if [recency_days] <= 90 then 3
        else if [recency_days] <= 180 then 4
        else if [recency_days] <= 365 then 5
        else 6, Int64.Type),
    // --- Frequency bands ----------------------------------------------------
    WithFrequencyBand = Table.AddColumn(WithRecencySort, "Frequency Band", each
        if [frequency] = 1 then "1 order"
        else if [frequency] <= 3 then "2-3 orders"
        else if [frequency] <= 6 then "4-6 orders"
        else if [frequency] <= 11 then "7-11 orders"
        else "12+ orders", type text),
    WithFrequencySort = Table.AddColumn(WithFrequencyBand, "Frequency Band Order", each
        if [frequency] = 1 then 1
        else if [frequency] <= 3 then 2
        else if [frequency] <= 6 then 3
        else if [frequency] <= 11 then 4
        else 5, Int64.Type),
    // --- Monetary bands (lifetime revenue in the analysis window) -----------
    WithMonetaryBand = Table.AddColumn(WithFrequencySort, "Monetary Band", each
        if [monetary] < 250 then "< $250"
        else if [monetary] < 500 then "$250-$499"
        else if [monetary] < 1000 then "$500-$999"
        else if [monetary] < 2500 then "$1,000-$2,499"
        else "$2,500+", type text),
    WithMonetarySort = Table.AddColumn(WithMonetaryBand, "Monetary Band Order", each
        if [monetary] < 250 then 1
        else if [monetary] < 500 then 2
        else if [monetary] < 1000 then 3
        else if [monetary] < 2500 then 4
        else 5, Int64.Type)
in
    WithMonetarySort


// ----------------------------------------------------------------------------
// 5. fact_sales  - 37,704 order lines, grain = one product line per order
//    Revenue is already net of discount. Keep the grain; do not dedupe orders
//    unless the visual explicitly uses DISTINCTCOUNT(order_id).
// ----------------------------------------------------------------------------
let
    Source = Csv.Document(
        File.Contents(DataFolder & "\fact_sales.csv"),
        [Delimiter = ",", Columns = 13, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"order_id", type text},
        {"order_line_id", type text},
        {"order_date", type date},
        {"customer_id", type text},
        {"product_id", type text},
        {"product_name", type text},
        {"category", type text},
        {"channel", type text},
        {"quantity", Int64.Type},
        {"unit_price", Currency.Type},
        {"discount_pct", type number},
        {"revenue", Currency.Type},
        {"country", type text}
    }),
    // Month-Year label that sorts correctly on charts
    WithMonth = Table.AddColumn(Typed, "Order Month",
        each Date.ToText([order_date], "MMM yyyy"), type text),
    WithMonthSort = Table.AddColumn(WithMonth, "Order Month Sort",
        each Date.StartOfMonth([order_date]), type date)
in
    WithMonthSort


// ============================================================================
//  Relationships (Model view)
//    dim_date[Date]        1 ── *  fact_sales[order_date]
//    dim_customer[customer_id] 1 ── * fact_sales[customer_id]
//    dim_segment[segment]  1 ── *  dim_customer[segment]
//
//  Cross-filter direction: single (dimension -> fact / customer -> fact).
//  Hide fact_sales[order_date] and fact_sales[customer_id] from Report view.
//  Sort by columns:
//    dim_segment[segment]      -> segment_order
//    dim_customer[Recency Band]   -> Recency Band Order
//    dim_customer[Frequency Band] -> Frequency Band Order
//    dim_customer[Monetary Band]  -> Monetary Band Order
//    dim_date[MonthYear]          -> MonthYearSort
// ============================================================================
