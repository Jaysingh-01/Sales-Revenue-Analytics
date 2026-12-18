"""Streamlit helpers shared by every page: data loading, formatting, KPI cards."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import analytics as an
from src.config import DATABASE_FILE
from src.database import load_master_from_db, load_quality_report


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #
@st.cache_data(ttl="1h", show_spinner="Loading sales data...")
def load_data() -> tuple[pd.DataFrame, dict]:
    """Load the master table from SQLite, building the database if needed."""
    if not DATABASE_FILE.exists():
        from src.pipeline import run_etl

        run_etl()
    df = load_master_from_db()
    return df, load_quality_report()


@dataclass
class Context:
    """Everything a page needs after the global sidebar filters are applied."""
    all_data: pd.DataFrame          # full history, no filters
    scoped: pd.DataFrame            # dimension filters, all dates
    current: pd.DataFrame           # dimension filters + selected period
    previous: pd.DataFrame          # dimension filters + comparison period
    filters: an.Filters
    prev_start: date
    prev_end: date
    period_label: str
    prev_label: str
    quality_report: dict


def get_context() -> Context:
    return st.session_state["ctx"]


# --------------------------------------------------------------------------- #
# Formatting
# --------------------------------------------------------------------------- #
def md(text: str) -> str:
    """Escape dollar signs so Markdown does not render them as LaTeX."""
    return text.replace("$", "\\$")


def fmt_money(value: float, compact: bool = True) -> str:
    if value is None or pd.isna(value):
        return "-"
    sign = "-" if value < 0 else ""
    v = abs(value)
    if compact and v >= 1_000_000:
        return f"{sign}${v / 1_000_000:,.2f}M"
    if compact and v >= 10_000:
        return f"{sign}${v / 1_000:,.1f}K"
    return f"{sign}${v:,.2f}"


def fmt_number(value: float) -> str:
    if value is None or pd.isna(value):
        return "-"
    return f"{value:,.0f}"


def fmt_pct(value: float | None, signed: bool = False, unit: str = "%") -> str:
    if value is None or pd.isna(value):
        return "n/a"
    return f"{value:+.1f}{' ' if unit == 'pp' else ''}{unit}" if signed else f"{value:.1f}{unit}"


def fmt_range(start: date, end: date) -> str:
    if start == end:
        return f"{start:%b %d, %Y}"
    if start.year == end.year:
        return f"{start:%b %d} - {end:%b %d, %Y}"
    return f"{start:%b %d, %Y} - {end:%b %d, %Y}"


KPI_FORMAT = {
    "revenue": fmt_money, "profit": fmt_money, "aov": lambda v: fmt_money(v, compact=False),
    "orders": fmt_number, "units": fmt_number, "customers": fmt_number,
    "margin": lambda v: fmt_pct(v),
}
KPI_ICONS = {
    "revenue": ":material/payments:", "orders": ":material/receipt_long:",
    "profit": ":material/savings:", "aov": ":material/shopping_cart:",
    "units": ":material/inventory_2:", "margin": ":material/percent:",
    "customers": ":material/group:",
}


# --------------------------------------------------------------------------- #
# Components
# --------------------------------------------------------------------------- #
def kpi_cards(current: pd.DataFrame, previous: pd.DataFrame, prev_label: str,
              keys: tuple[str, ...] = ("revenue", "orders", "profit", "aov", "units", "margin")) -> None:
    """Row of KPI cards with value, change vs previous period and a sparkline."""
    table = an.compare_kpis(current, previous).set_index("key")
    monthly = an.revenue_over_time(current, "Weekly" if len(current["Year_Month"].unique()) <= 3
                                   else "Monthly") if not current.empty else pd.DataFrame()
    spark_cols = {"revenue": "Revenue", "profit": "Profit", "orders": "Orders",
                  "units": "Units", "margin": "Margin"}
    with st.container(horizontal=True, gap="small"):
        for key in keys:
            row = table.loc[key]
            label, definition = an.KPI_DEFINITIONS.get(key, ("Active customers", "Distinct customers."))
            fmt = KPI_FORMAT[key]
            spark = None
            if not monthly.empty and len(monthly) > 1:
                if key == "aov":
                    spark = (monthly["Revenue"] / monthly["Orders"].replace(0, pd.NA)).fillna(0).tolist()
                elif key in spark_cols:
                    spark = monthly[spark_cols[key]].tolist()
            st.metric(
                label,
                fmt(row["current"]),
                delta=fmt_pct(row["change"], signed=True, unit=row["unit"]) if row["change"] is not None
                and not pd.isna(row["change"]) else None,
                delta_description=prev_label if row["change"] is not None and not pd.isna(row["change"]) else None,
                help=md(f"{definition}  \nPrevious period: **{fmt(row['previous'])}**"),
                icon=KPI_ICONS[key],
                border=True,
                chart_data=spark,
                chart_type="area",
                width=180,
            )


def page_header(title: str, description: str) -> None:
    ctx = get_context()
    st.title(title)
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.badge(ctx.period_label, icon=":material/calendar_month:", color="blue")
        st.badge(f"{ctx.prev_label.replace('vs ', 'Compared with ')}: {fmt_range(ctx.prev_start, ctx.prev_end)}",
                 icon=":material/history:", color="gray")
        f = ctx.filters
        for values, icon in ((f.regions, ":material/public:"), (f.segments, ":material/group:"),
                             (f.categories, ":material/category:")):
            if values:
                st.badge(", ".join(values), icon=icon, color="violet")
    st.caption(description)


def card(title: str, caption: str | None = None):
    """Bordered card with a title. Use as a context manager."""
    c = st.container(border=True)
    c.markdown(f"**{title}**")
    if caption:
        c.caption(caption)
    return c


def plot(fig: go.Figure, key: str | None = None) -> None:
    st.plotly_chart(fig, theme="streamlit", key=key, config={"displaylogo": False,
                                                             "modeBarButtonsToRemove": ["lasso2d", "select2d"]})


def empty_state(message: str = "No sales match the selected filters.") -> None:
    with st.container(border=True):
        st.markdown(":material/search_off: **Nothing to show**")
        st.caption(f"{message} Widen the date range or clear some filters in the sidebar.")


def require_data(df: pd.DataFrame, message: str | None = None) -> bool:
    """Show an empty state and return False when ``df`` has no rows."""
    if df.empty:
        empty_state(message or "No sales match the selected filters.")
        return False
    return True


INSIGHT_STYLE = {
    "positive": (":material/trending_up:", "green"),
    "negative": (":material/warning:", "red"),
    "info": (":material/lightbulb:", "blue"),
}


def insight_item(ins: an.Insight) -> None:
    icon, color = INSIGHT_STYLE[ins.kind]
    st.markdown(f":{color}[{icon}] **{md(ins.title)}**")
    st.caption(md(ins.detail))


MONEY_COL = st.column_config.NumberColumn(format="dollar")
PCT_COL = st.column_config.NumberColumn(format="%.1f%%")
INT_COL = st.column_config.NumberColumn(format="localized")
