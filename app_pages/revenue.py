import streamlit as st

from src import analytics as an
from src import charts
from src.ui import (INT_COL, MONEY_COL, PCT_COL, card, get_context, page_header, plot,
                    require_data)

ctx = get_context()
page_header("Revenue analytics", "How revenue develops over time: trends, growth, seasonality and yearly comparison.")

if require_data(ctx.current):
    with card("Revenue trend"):
        with st.container(horizontal=True, vertical_alignment="bottom"):
            granularity = st.segmented_control(
                "Granularity", ["Daily", "Weekly", "Monthly", "Quarterly"], default="Monthly",
                key="rev_granularity", required=True,
            )
            show_ma = st.toggle("Moving average", value=granularity == "Daily", key="rev_ma")
        ts = an.revenue_over_time(ctx.current, granularity)
        plot(charts.revenue_profit_trend(ts, show_ma=show_ma, height=380))

    c1, c2 = st.columns(2)
    with c1:
        with card("Revenue growth over time", f"{granularity} change vs the period before"):
            if len(ts) > 1:
                plot(charts.growth_bars(ts))
            else:
                st.caption("Select a longer period to see growth between periods.")
    with c2:
        with card("Daily sales trend", "Daily revenue with a 7-day moving average"):
            daily = an.revenue_over_time(ctx.current, "Daily")
            plot(charts.revenue_profit_trend(daily, show_ma=True, height=320))

    st.subheader("Yearly comparison")
    st.caption("Uses the full history so years can be compared. Region, segment and category filters still apply.")
    y1, y2 = st.columns([3, 2])
    with y1:
        with card("Monthly revenue by year"):
            plot(charts.yearly_lines(an.yearly_comparison(ctx.scoped)))
    with y2:
        with card("Revenue and profit per year"):
            yearly = an.yearly_summary(ctx.scoped)
            plot(charts.yearly_bars(yearly, height=280))
            st.dataframe(
                yearly, hide_index=True,
                column_config={"Revenue": MONEY_COL, "Profit": MONEY_COL, "Orders": INT_COL,
                               "Margin": PCT_COL, "Growth": st.column_config.NumberColumn("YoY growth", format="%+.1f%%")},
            )

    q1, q2 = st.columns([2, 3])
    with q1:
        with card("Quarterly performance", "Selected period"):
            st.dataframe(
                an.quarterly_summary(ctx.current), hide_index=True,
                column_config={"Revenue": MONEY_COL, "Profit": MONEY_COL, "Orders": INT_COL,
                               "Margin": PCT_COL, "QoQ growth": st.column_config.NumberColumn(format="%+.1f%%")},
            )
    with q2:
        with card("Seasonality", "Average revenue per day by weekday and month"):
            plot(charts.heatmap(an.weekday_month_heatmap(ctx.current)))
