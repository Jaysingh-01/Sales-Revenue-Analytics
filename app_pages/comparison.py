from datetime import date

import pandas as pd
import streamlit as st

from src import analytics as an
from src import charts
from src.ui import (KPI_FORMAT, MONEY_COL, card, fmt_pct, fmt_range, get_context, page_header, plot,
                    require_data)

ctx = get_context()
page_header("Period comparison", "Compare any two periods side by side. Region, segment and category filters from the sidebar apply.")

min_date = ctx.all_data["Order_Date"].min().date()
max_date = ctx.all_data["Order_Date"].max().date()

def _clamp(d: date) -> date:
    return min(max(d, min_date), max_date)


no_baseline = ctx.prev_end < min_date
default_a = (_clamp(ctx.filters.start), _clamp(ctx.filters.end))
if no_baseline:
    # The sidebar comparison period is before the data starts, so fall back
    # to the first year of data as the baseline.
    default_b = (min_date, _clamp(date(min_date.year, 12, 31)))
else:
    default_b = (_clamp(ctx.prev_start), _clamp(ctx.prev_end))

with card("Choose periods"):
    c1, c2 = st.columns(2)
    with c1:
        period_a = st.date_input("Period A (focus)", value=default_a,
                                 min_value=min_date, max_value=max_date, key="cmp_a")
    with c2:
        period_b = st.date_input("Period B (baseline)", value=default_b,
                                 min_value=min_date, max_value=max_date, key="cmp_b")
    if no_baseline:
        st.caption(":orange[The sidebar comparison period has no data, so period B defaults to the first year.]")

valid = all(isinstance(p, (tuple, list)) and len(p) == 2 for p in (period_a, period_b))
if not valid:
    st.info("Pick a start and end date for both periods.", icon=":material/date_range:")
    st.stop()

(a_start, a_end), (b_start, b_end) = period_a, period_b
label_a, label_b = fmt_range(a_start, a_end), fmt_range(b_start, b_end)
df_a = an.filter_by_dates(ctx.scoped, a_start, a_end)
df_b = an.filter_by_dates(ctx.scoped, b_start, b_end)

if require_data(df_a, "Period A has no sales."):
    table = an.compare_kpis(df_a, df_b)

    with st.container(horizontal=True):
        for _, row in table.iterrows():
            fmt = KPI_FORMAT[row["key"]]
            has_change = row["change"] is not None and not pd.isna(row["change"])
            st.metric(row["metric"], fmt(row["current"]),
                      delta=fmt_pct(row["change"], signed=True, unit=row["unit"]) if has_change else None,
                      delta_description=f"vs {fmt(row['previous'])}", border=True, width=170)

    with card("Cumulative revenue", "Running total from the first day of each period"):
        def _cumulative(df: pd.DataFrame, start: date) -> pd.DataFrame:
            daily = df.groupby(df["Order_Date"].dt.normalize())["Revenue"].sum()
            idx = pd.date_range(start, daily.index.max() if len(daily) else start, freq="D")
            daily = daily.reindex(idx, fill_value=0)
            return pd.DataFrame({"Index": range(1, len(daily) + 1), "Cumulative": daily.cumsum().values})

        plot(charts.period_overlay(_cumulative(df_a, a_start), _cumulative(df_b, b_start),
                                   f"A: {label_a}", f"B: {label_b}"))

    c1, c2 = st.columns(2)
    dims = {"Category": "Category", "Region": "Region", "Segment": "Segment", "Product": "Product_Name"}
    with c1:
        with card("Revenue by dimension"):
            dim_label = st.segmented_control("Dimension", list(dims), default="Category",
                                             key="cmp_dim", required=True)
            dim = dims[dim_label]
            g = an.growth_by(df_a, df_b, dim)
            plot(charts.grouped_bars(g.sort_values("Current", ascending=False).head(12), dim,
                                     ["Previous", "Current"], [f"B: {label_b}", f"A: {label_a}"]))
    with c2:
        with card("Biggest movers", "Change in revenue from period B to period A"):
            movers = pd.concat([g.head(5), g.tail(5)]).drop_duplicates(subset=[dim])
            plot(charts.horizontal_bar(movers, "Change", dim, height=380, signed=True))

    with card("Detailed comparison"):
        st.dataframe(
            g.rename(columns={"Current": "Period A", "Previous": "Period B"}), hide_index=True,
            column_config={"Period A": MONEY_COL, "Period B": MONEY_COL, "Change": MONEY_COL,
                           "Growth": st.column_config.NumberColumn(format="%+.1f%%")},
        )
