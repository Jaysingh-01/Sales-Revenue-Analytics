import streamlit as st

from src.ui import INT_COL, MONEY_COL, card, get_context, page_header, require_data

ctx = get_context()
page_header("Data explorer", "Browse, search and export the transaction lines behind every chart.")

with card("Data quality report", "Results of the cleaning step in the ETL pipeline"):
    q = ctx.quality_report
    with st.container(horizontal=True):
        st.metric("Raw rows", f"{q.get('raw_rows', 0):,}")
        st.metric("Duplicates removed", f"{q.get('duplicates_removed', 0):,}")
        st.metric("Missing quantity filled", f"{q.get('missing_quantity_filled', 0):,}",
                  help="Filled with the median quantity.")
        st.metric("Missing discount filled", f"{q.get('missing_discount_filled', 0):,}", help="Filled with 0%.")
        st.metric("Invalid rows removed",
                  f"{q.get('invalid_quantity_removed', 0) + q.get('invalid_dates_removed', 0) + q.get('unknown_product_removed', 0):,}",
                  help="Zero/negative quantity, unparseable date or unknown product.")
        st.metric("Clean rows", f"{q.get('clean_rows', 0):,}")

if require_data(ctx.current):
    df = ctx.current
    search = st.text_input("Search", placeholder="Order ID, customer, product or city",
                           icon=":material/search:", key="explorer_search")
    if search:
        term = search.strip().lower()
        mask = (
            df["Order_ID"].str.lower().str.contains(term, regex=False)
            | df["Customer_Name"].str.lower().str.contains(term, regex=False)
            | df["Product_Name"].str.lower().str.contains(term, regex=False)
            | df["City"].astype(str).str.lower().str.contains(term, regex=False)
        )
        df = df[mask]

    cols = ["Order_Date", "Order_ID", "Customer_Name", "Segment", "Region", "City", "Product_Name",
            "Category", "Quantity", "Unit_Price", "Discount", "Revenue", "Cost", "Profit"]
    view = df[cols].sort_values("Order_Date", ascending=False)
    st.caption(f"{len(view):,} transaction lines")
    if view.empty:
        st.caption("No rows match the search.")
    else:
        st.dataframe(
            view, hide_index=True, height=520,
            column_config={
                "Order_Date": st.column_config.DatetimeColumn("Order date", format="YYYY-MM-DD HH:mm"),
                "Order_ID": "Order", "Customer_Name": "Customer", "Product_Name": "Product",
                "Quantity": INT_COL, "Unit_Price": st.column_config.NumberColumn("Unit price", format="dollar"),
                "Discount": st.column_config.NumberColumn(format="percent"),
                "Revenue": MONEY_COL, "Cost": MONEY_COL, "Profit": MONEY_COL,
            },
        )
        st.download_button("Download filtered data (CSV)", view.to_csv(index=False),
                           file_name="sales_filtered.csv", mime="text/csv", icon=":material/download:")
