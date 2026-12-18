import streamlit as st

from src import analytics as an
from src import charts
from src.ui import (INT_COL, MONEY_COL, PCT_COL, card, fmt_money, fmt_number, fmt_pct, get_context,
                    page_header, plot, require_data)

ctx = get_context()
page_header("Regions & customers", "Where sales come from: regions, cities, customer segments and key accounts.")

if require_data(ctx.current):
    customers = an.customer_summary(ctx.current, as_of=ctx.filters.end)
    prev_customers = ctx.previous["Customer_ID"].nunique()
    active = len(customers)
    rr = an.repeat_rate(ctx.current)
    top20 = customers["Revenue"].head(max(1, round(active * 0.2))).sum() / customers["Revenue"].sum() * 100

    with st.container(horizontal=True):
        st.metric("Active customers", fmt_number(active),
                  delta=fmt_pct(an.pct_change(active, prev_customers), signed=True) if prev_customers else None,
                  delta_description=ctx.prev_label if prev_customers else None,
                  border=True, icon=":material/group:", help="Customers with at least one order in the period.")
        st.metric("Revenue per customer", fmt_money(an.safe_divide(customers["Revenue"].sum(), active)),
                  border=True, icon=":material/person:")
        st.metric("Repeat customer rate", fmt_pct(rr), border=True, icon=":material/autorenew:",
                  help="Share of active customers with more than one order in the period.")
        st.metric("Top 20% customers' share", fmt_pct(top20), border=True, icon=":material/star:",
                  help="Revenue share of the top 20% of customers by revenue.")

    st.subheader("Regional performance")
    r1, r2 = st.columns([3, 2])
    with r1:
        with card("Revenue by region vs comparison period"):
            growth = an.growth_by(ctx.current, ctx.previous, "Region")
            plot(charts.grouped_bars(growth, "Region", ["Previous", "Current"],
                                     ["Comparison period", "Selected period"]))
    with r2:
        with card("Regional summary"):
            reg = an.regional_performance(ctx.current).merge(growth[["Region", "Growth"]], on="Region")
            st.dataframe(
                reg[["Region", "Revenue", "Profit", "Margin", "Orders", "Growth"]], hide_index=True,
                column_config={"Revenue": MONEY_COL, "Profit": MONEY_COL, "Margin": PCT_COL,
                               "Orders": INT_COL, "Growth": st.column_config.NumberColumn(format="%+.1f%%")},
            )

    c1, c2 = st.columns(2)
    with c1:
        with card("Top cities"):
            city = an.performance_by(ctx.current, ["City", "Region"]).head(10)
            plot(charts.horizontal_bar(city, "Revenue", "City", height=380))
    with c2:
        with card("Region by segment"):
            rs = an.performance_by(ctx.current, ["Region", "Segment"])
            plot(charts.stacked_bars(rs, "Region", "Revenue", "Segment", height=380, money=True))

    st.subheader("Customer analysis")
    s1, s2 = st.columns(2)
    with s1:
        with card("New vs returning customers per month",
                  "A customer is new in the month of their first-ever order"):
            nvr = an.new_vs_returning(ctx.current, ctx.all_data)
            plot(charts.stacked_bars(nvr, "Month", "Customers", "Customer type"))
    with s2:
        with card("Customer revenue distribution", "Number of customers by total spend in the period"):
            plot(charts.histogram(customers["Revenue"], "Revenue per customer"))

    with card("Top customers"):
        st.dataframe(
            customers.head(25).drop(columns=["Customer_ID"]), hide_index=True,
            column_config={
                "Customer_Name": "Customer", "Revenue": MONEY_COL, "Profit": MONEY_COL,
                "Orders": INT_COL, "AOV": st.column_config.NumberColumn("Avg order value", format="dollar"),
                "First order": st.column_config.DateColumn(format="MMM D, YYYY"),
                "Last order": st.column_config.DateColumn(format="MMM D, YYYY"),
            },
        )
