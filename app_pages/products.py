import streamlit as st

from src import analytics as an
from src import charts
from src.ui import (INT_COL, MONEY_COL, PCT_COL, card, get_context, page_header, plot,
                    require_data)

ctx = get_context()
page_header("Product analytics", "Which products and categories drive revenue and profit, and which ones hold the business back.")

if require_data(ctx.current):
    products = an.product_performance(ctx.current)
    categories = an.category_performance(ctx.current)

    with st.container(horizontal=True):
        for _, row in categories.iterrows():
            st.metric(row["Category"], f"${row['Revenue'] / 1000:,.1f}K",
                      delta=f"{row['Margin']:.1f}% margin", delta_color="off", delta_arrow="off",
                      border=True, help=f"{row['Share']:.1f}% of revenue, {int(row['Units']):,} units")

    with card("Top and bottom products"):
        with st.container(horizontal=True, vertical_alignment="bottom"):
            metric = st.segmented_control("Rank by", ["Revenue", "Profit", "Units", "Margin"],
                                          default="Revenue", key="prod_metric", required=True)
            n = st.slider("Number of products", 3, 15, 8, key="prod_n", width=260)
        money = metric in ("Revenue", "Profit")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f":green[:material/arrow_upward:] **Top {n} by {metric.lower()}**")
            top = products.sort_values(metric, ascending=False).head(n)
            plot(charts.horizontal_bar(top, metric, "Product_Name", height=60 + 32 * n, money=money,
                                       signed=metric in ("Profit", "Margin")), key="top_bar")
        with c2:
            st.markdown(f":red[:material/arrow_downward:] **Bottom {n} by {metric.lower()}**")
            bottom = products.sort_values(metric, ascending=True).head(n)
            plot(charts.horizontal_bar(bottom, metric, "Product_Name", height=60 + 32 * n, money=money,
                                       color=charts.MUTED, signed=metric in ("Profit", "Margin")), key="bottom_bar")

    c3, c4 = st.columns(2)
    with c3:
        with card("Revenue vs profit margin", "Bubble size = units sold. Products below the line earn less than the median margin."):
            plot(charts.profit_scatter(products))
    with c4:
        with card("Revenue breakdown", "Colour shows profit margin"):
            plot(charts.treemap(products))

    c5, c6 = st.columns([3, 2])
    with c5:
        with card("Pareto analysis (80/20)", "Products sorted by revenue with cumulative share"):
            pareto = an.pareto_analysis(ctx.current)
            plot(charts.pareto_chart(pareto, "Product_Name"))
    with c6:
        with card("Discount impact on margin"):
            disc = an.discount_impact(ctx.current)
            plot(charts.horizontal_bar(disc, "Margin", "Discount", height=260, money=False, signed=True))
            st.caption("Profit margin at each discount level. High discounts can turn sales into losses.")

    with card("All products"):
        st.dataframe(
            products, hide_index=True,
            column_config={
                "Product_Name": "Product", "Revenue": MONEY_COL, "Profit": MONEY_COL,
                "Units": INT_COL, "Orders": INT_COL, "Customers": INT_COL, "Margin": PCT_COL,
                "AOV": st.column_config.NumberColumn("Revenue per order", format="dollar"),
                "Share": st.column_config.ProgressColumn("Share of revenue", format="%.1f%%",
                                                         min_value=0, max_value=float(products["Share"].max())),
            },
        )
