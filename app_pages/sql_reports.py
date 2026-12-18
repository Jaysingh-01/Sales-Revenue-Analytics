import streamlit as st

from src.database import REPORT_QUERIES, run_report
from src.ui import card

st.title("SQL reports")
st.caption("Business questions answered with SQL against the SQLite database (`data/sales.db`). "
           "These reports use the full dataset and ignore the sidebar filters.")

with st.expander("Database schema", icon=":material/schema:"):
    st.markdown(
        """
| Table | Key | Columns |
|---|---|---|
| `fact_sales` | `Transaction_ID` | Order_ID, Customer_ID, Product_ID, Order_Date, Quantity, Unit_Price, Discount, Revenue, Cost, Profit |
| `dim_customers` | `Customer_ID` | Customer_Name, City, Segment, Region |
| `dim_products` | `Product_ID` | Product_Name, Category, Sub_Category, Price, Unit_Cost |
"""
    )


@st.cache_data(ttl="1h")
def cached_report(name: str):
    return run_report(name)


report = st.selectbox("Report", list(REPORT_QUERIES), key="sql_report")
with card(report):
    st.code(REPORT_QUERIES[report].strip(), language="sql")
    result = cached_report(report)
    st.dataframe(result, hide_index=True)
    st.download_button("Download CSV", result.to_csv(index=False), file_name=f"{report}.csv",
                       mime="text/csv", icon=":material/download:")
