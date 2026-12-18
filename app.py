"""Sales & Revenue Analytics Dashboard - Streamlit entry point.

Run with:  streamlit run app.py
"""
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src import analytics as an  # noqa: E402
from src.ui import Context, fmt_range, load_data  # noqa: E402

st.set_page_config(
    page_title="Sales & Revenue Analytics",
    page_icon=":material/monitoring:",
    layout="wide",
    initial_sidebar_state="expanded",
)

pages = {
    "Dashboard": [
        st.Page("app_pages/overview.py", title="Executive overview", icon=":material/dashboard:", default=True),
        st.Page("app_pages/revenue.py", title="Revenue analytics", icon=":material/trending_up:"),
        st.Page("app_pages/products.py", title="Product analytics", icon=":material/category:"),
        st.Page("app_pages/customers.py", title="Regions & customers", icon=":material/public:"),
    ],
    "Analysis": [
        st.Page("app_pages/comparison.py", title="Period comparison", icon=":material/compare_arrows:"),
        st.Page("app_pages/insights.py", title="Business insights", icon=":material/lightbulb:"),
        st.Page("app_pages/sql_reports.py", title="SQL reports", icon=":material/database:"),
        st.Page("app_pages/data_explorer.py", title="Data explorer", icon=":material/table_view:"),
    ],
}
page = st.navigation(pages, position="sidebar", expanded=True)

try:
    df_all, quality_report = load_data()
except Exception as exc:  # pragma: no cover - shown to the user
    st.error(f"Could not load the sales database: {exc}", icon=":material/error:")
    st.info("Rebuild it with `python run_analysis.py` and refresh the page.")
    st.stop()

if df_all.empty:
    st.warning("The database contains no sales records.", icon=":material/warning:")
    st.stop()

# ---------------------------------------------------------------- sidebar --- #
min_date = df_all["Order_Date"].min().date()
max_date = df_all["Order_Date"].max().date()
years = sorted(df_all["Order_Date"].dt.year.unique(), reverse=True)


def _preset_range(preset: str) -> tuple[date, date]:
    """Date presets are relative to the latest date in the data, not today."""
    if preset == "Last 30 days":
        return max_date - timedelta(days=29), max_date
    if preset == "Last 90 days":
        return max_date - timedelta(days=89), max_date
    if preset == "Last 12 months":
        start = (pd.Timestamp(max_date) - pd.DateOffset(months=12) + pd.Timedelta(days=1)).date()
        return start, max_date
    if preset == "Latest quarter":
        q_start = pd.Timestamp(max_date).to_period("Q").start_time.date()
        return q_start, max_date
    if preset == "Year to date":
        return date(max_date.year, 1, 1), max_date
    if preset.isdigit():
        y = int(preset)
        return max(date(y, 1, 1), min_date), min(date(y, 12, 31), max_date)
    return min_date, max_date  # "All time"


def _reset_filters() -> None:
    for key in ("f_preset", "f_custom", "f_regions", "f_segments", "f_categories", "f_compare"):
        st.session_state.pop(key, None)


with st.sidebar:
    st.markdown("### :material/monitoring: Sales analytics")
    st.caption(f"Data from {min_date:%b %Y} to {max_date:%b %Y}")

    presets = [str(y) for y in years] + ["Year to date", "Latest quarter", "Last 12 months",
                                         "Last 90 days", "Last 30 days", "All time", "Custom range"]
    preset = st.selectbox("Period", presets, index=0, key="f_preset")
    if preset == "Custom range":
        picked = st.date_input("Date range", value=(date(max_date.year, 1, 1), max_date),
                               min_value=min_date, max_value=max_date, key="f_custom")
        if isinstance(picked, (tuple, list)) and len(picked) == 2:
            start, end = picked
        else:
            st.caption(":orange[Select an end date to apply the range.]")
            start = end = picked[0] if isinstance(picked, (tuple, list)) and picked else max_date
    else:
        start, end = _preset_range(preset)

    compare_mode = st.segmented_control(
        "Compare with", ["Previous period", "Same period last year"],
        default="Previous period", key="f_compare", required=True,
    )

    regions = st.multiselect("Region", sorted(df_all["Region"].dropna().unique()), key="f_regions",
                             placeholder="All regions")
    segments = st.multiselect("Customer segment", sorted(df_all["Segment"].dropna().unique()),
                              key="f_segments", placeholder="All segments")
    categories = st.multiselect("Product category", sorted(df_all["Category"].dropna().unique()),
                                key="f_categories", placeholder="All categories")
    st.button("Reset filters", icon=":material/restart_alt:", on_click=_reset_filters, width="stretch")

filters = an.Filters(start, end, tuple(regions), tuple(segments), tuple(categories))
if compare_mode == "Same period last year":
    prev_start, prev_end = an.same_period_last_year(start, end)
    prev_label = "vs same period last year"
else:
    prev_start, prev_end = an.previous_period(start, end)
    prev_label = "vs previous period"

scoped = an.apply_dimension_filters(df_all, filters)
st.session_state["ctx"] = Context(
    all_data=df_all,
    scoped=scoped,
    current=an.filter_by_dates(scoped, start, end),
    previous=an.filter_by_dates(scoped, prev_start, prev_end),
    filters=filters,
    prev_start=prev_start,
    prev_end=prev_end,
    period_label=fmt_range(start, end),
    prev_label=prev_label,
    quality_report=quality_report,
)

with st.sidebar:
    active = [f for f in (regions, segments, categories) if f]
    st.caption(
        f"Showing **{fmt_range(start, end)}**, compared with {fmt_range(prev_start, prev_end)}."
        + (f" {sum(len(a) for a in active)} dimension filter(s) active." if active else "")
    )

page.run()
