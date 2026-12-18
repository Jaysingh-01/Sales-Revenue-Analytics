import streamlit as st

from src import analytics as an
from src.ui import MONEY_COL, PCT_COL, card, get_context, insight_item, page_header, require_data

ctx = get_context()
page_header("Business insights",
            "Automatically generated findings. Each one comes from a simple rule applied to the filtered data.")

if require_data(ctx.current):
    insights = an.generate_insights(ctx.current, ctx.previous)
    sections = ["Highlights", "Opportunities", "Risks", "Recommendations"]
    icons = {"Highlights": ":material/insights:", "Opportunities": ":material/rocket_launch:",
             "Risks": ":material/report:", "Recommendations": ":material/task_alt:"}

    left, right = st.columns(2)
    for i, section in enumerate(sections):
        items = [x for x in insights if x.section == section]
        with (left if i % 2 == 0 else right):
            with card(f"{icons[section]} {section}"):
                if not items:
                    st.caption("Nothing notable for the current selection.")
                for ins in items:
                    insight_item(ins)

    st.subheader("Underperformers")
    threshold = st.slider("Flag margins below", 0, 40, 10, format="%d%%", key="ins_margin", width=320)
    u1, u2 = st.columns(2)
    cfg = {"Revenue": MONEY_COL, "Profit": MONEY_COL, "Previous": MONEY_COL, "Margin": PCT_COL,
           "Share": PCT_COL, "Growth": st.column_config.NumberColumn(format="%+.1f%%")}
    with u1:
        with card("Products", "Revenue falling vs comparison period, or margin below threshold"):
            prod = an.underperformers(ctx.current, ctx.previous, "Product_Name", threshold)
            if prod.empty:
                st.caption("No underperforming products.")
            else:
                st.dataframe(prod, hide_index=True, column_config={"Product_Name": "Product", **cfg})
    with u2:
        with card("Regions"):
            reg = an.underperformers(ctx.current, ctx.previous, "Region", threshold)
            if reg.empty:
                st.caption("No underperforming regions.")
            else:
                st.dataframe(reg, hide_index=True, column_config=cfg)
        with card("Categories"):
            cat = an.underperformers(ctx.current, ctx.previous, "Category", threshold)
            if cat.empty:
                st.caption("No underperforming categories.")
            else:
                st.dataframe(cat, hide_index=True, column_config=cfg)

    with st.expander("How are insights generated?", icon=":material/help:"):
        st.markdown(
            """
- **Growth** compares the selected period with the comparison period:
  `(current - previous) / previous x 100`.
- **Margin change** is reported in percentage points (pp), the difference between two margins.
- **Movers** flag any region, product or category whose revenue changed by 10% or more.
- **Loss-making products** have total profit below zero. **Low margin** means under 10%.
- **Pareto** counts how many products produce 80% of revenue.
- **Discount rule** compares margin on lines with 20%+ discount with all other lines.
"""
        )
