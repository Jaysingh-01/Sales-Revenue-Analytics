import sys
import os
from pathlib import Path

try:
    PROJECT_ROOT = Path(__file__).resolve().parent
except NameError:
    PROJECT_ROOT = Path.cwd()

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
import seaborn as sns

st.set_page_config(page_title="Corporate Operations Dashboard", page_icon="??", layout="wide")

if not os.path.exists("data/processed/corporate_master_dataset.csv") and not os.path.exists("corporate_master_dataset.csv"):
    try:
        from src.generate_data import generate_synthetic_data
        from src.transform import run_pipeline
        generate_synthetic_data()
        run_pipeline()
    except Exception:
        pass

st.title("?? Corporate Revenue Operations ^& Sales Analytics Dashboard")
st.markdown("---")

@st.cache_data
def load_analytical_matrix():
    path = "data/processed/corporate_master_dataset.csv"
    if not os.path.exists(path):
        path = "corporate_master_dataset.csv"
    df = pd.read_csv(path)
    df["Order_Date"] = pd.to_datetime(df["Order_Date"])
    if "Year_Month" not in df.columns:
        df["Year_Month"] = df["Order_Date"].dt.to_period("M").astype(str)
    return df

try:
    df_master = load_analytical_matrix()
except Exception as e:
    st.error(f"Error loading dataset: {e}")
    st.stop()

st.sidebar.header("Interactive Filtration Workspace")
selected_segments = st.sidebar.multiselect("Filter Customer Segment", options=df_master["Segment"].unique(), default=df_master["Segment"].unique())
selected_regions = st.sidebar.multiselect("Filter Market Region", options=df_master["Region"].unique(), default=df_master["Region"].unique())

df_filtered = df_master[(df_master["Segment"].isin(selected_segments)) & (df_master["Region"].isin(selected_regions))]

total_rev = df_filtered["Net_Revenue"].sum()
total_profit = df_filtered["Profit"].sum()
total_orders = df_filtered["Transaction_ID"].nunique()
avg_aov = total_rev / max(1, total_orders)
profit_margin = (total_profit / total_rev * 100) if total_rev > 0 else 0.0

kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)
kpi1.metric("Total Revenue", f"${total_rev:,.2f}")
kpi2.metric("Total Profit", f"${total_profit:,.2f}")
kpi3.metric("Total Orders", f"{total_orders:,}")
kpi4.metric("Avg Order Value", f"${avg_aov:,.2f}")
kpi5.metric("Profit Margin", f"{profit_margin:.2f}%%")
st.markdown("---")

left, right = st.columns(2)
with left:
    st.subheader("Category Revenue Performance")
    fig, ax = plt.subplots(figsize=(7, 4))
    category_data = df_filtered.groupby("Category")["Net_Revenue"].sum().reset_index().sort_values("Net_Revenue", ascending=True)
    sns.barplot(data=category_data, x="Net_Revenue", y="Category", hue="Category", legend=False, ax=ax, palette="Blues_d")
    ax.set_xlabel("Revenue ($)")
    ax.set_ylabel("")
    st.pyplot(fig)
    plt.close(fig)

with right:
    st.subheader("Monthly Revenue Trend")
    fig2, ax2 = plt.subplots(figsize=(7, 4))
    monthly_data = df_filtered.groupby("Year_Month")["Net_Revenue"].sum().reset_index().sort_values("Year_Month")
    ax2.plot(monthly_data["Year_Month"], monthly_data["Net_Revenue"], marker="o", linewidth=2.5, color="#2563eb")
    ax2.tick_params(axis="x", rotation=45)
    ax2.set_ylabel("Revenue ($)")
    st.pyplot(fig2)
    plt.close(fig2)

st.markdown("---")
st.subheader("Production Data Stream Registry")
st.dataframe(df_filtered.drop(columns=["Customer_ID", "Product_ID"], errors="ignore"), width="stretch")
