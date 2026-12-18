import streamlit as st

from src import analytics as an
from src import charts
from src.ui import (MONEY_COL, PCT_COL, card, get_context, insight_item, kpi_cards, page_header,
                    plot, require_data)

ctx = get_context()
page_header("Executive overview", "Headline performance for the selected period and filters.")

if require_data(ctx.current):
    kpi_cards(ctx.current, ctx.previous, ctx.prev_label)

    days = (ctx.filters.end - ctx.filters.start).days
    granularity = "Daily" if days <= 45 else "Weekly" if days <= 120 else "Monthly"

    left, right = st.columns([2, 1])
    with left:
        with card("Revenue and profit trend", f"{granularity} totals"):
            plot(charts.revenue_profit_trend(an.revenue_over_time(ctx.current, granularity)))
    with right:
        with card("Revenue by category"):
            plot(charts.donut(an.category_performance(ctx.current), "Category", "Revenue", height=360))

    c1, c2 = st.columns(2)
    with c1:
        with card("Revenue by region"):
            plot(charts.horizontal_bar(an.regional_performance(ctx.current), "Revenue", "Region", height=280))
    with c2:
        with card("Revenue by customer segment"):
            plot(charts.horizontal_bar(an.segment_performance(ctx.current), "Revenue", "Segment",
                                       height=280, color=charts.SECONDARY))

    c3, c4 = st.columns([3, 2])
    with c3:
        with card("Top 5 products"):
            top = an.top_products(ctx.current, 5)
            st.dataframe(
                top[["Product_Name", "Category", "Revenue", "Profit", "Margin", "Share"]],
                hide_index=True,
                column_config={
                    "Product_Name": "Product",
                    "Revenue": MONEY_COL,
                    "Profit": MONEY_COL,
                    "Margin": PCT_COL,
                    "Share": st.column_config.ProgressColumn("Share of revenue", format="%.1f%%",
                                                             min_value=0, max_value=100),
                },
            )
    with c4:
        with card("Key insights"):
            insights = an.generate_insights(ctx.current, ctx.previous)
            for ins in insights[:4]:
                insight_item(ins)
            st.page_link("app_pages/insights.py", label="See all insights", icon=":material/arrow_forward:")
