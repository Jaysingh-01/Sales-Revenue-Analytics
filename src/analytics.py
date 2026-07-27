"""KPI calculation and business analytics."""

import pandas as pd


def calculate_kpis(df_master: pd.DataFrame) -> dict[str, float]:
    """Calculate executive KPIs from the master analytical dataset."""
    total_revenue = df_master["Revenue"].sum()
    total_profit = df_master["Profit"].sum()
    total_orders = df_master["Transaction_ID"].nunique()
    avg_order_value = total_revenue / total_orders if total_orders else 0.0
    profit_margin = (total_profit / total_revenue) * 100 if total_revenue else 0.0

    monthly_revenue = (
        df_master.groupby("Year_Month")["Revenue"].sum().sort_index()
    )
    revenue_growth = 0.0
    if len(monthly_revenue) >= 2:
        revenue_growth = (
            (monthly_revenue.iloc[-1] - monthly_revenue.iloc[-2])
            / monthly_revenue.iloc[-2]
            * 100
        )

    repeat_customers = df_master.groupby("Customer_ID")["Transaction_ID"].nunique()
    retention_rate = (
        (repeat_customers > 1).sum() / repeat_customers.size * 100
        if repeat_customers.size
        else 0.0
    )

    return {
        "Total Revenue": round(total_revenue, 2),
        "Total Orders": int(total_orders),
        "Average Order Value": round(avg_order_value, 2),
        "Total Profit": round(total_profit, 2),
        "Profit Margin (%)": round(profit_margin, 2),
        "Revenue Growth (%)": round(revenue_growth, 2),
        "Customer Retention Rate (%)": round(retention_rate, 2),
    }


def monthly_performance(df_master: pd.DataFrame) -> pd.DataFrame:
    return (
        df_master.groupby("Year_Month")[["Revenue", "Profit"]]
        .sum()
        .reset_index()
        .sort_values("Year_Month")
    )


def category_performance(df_master: pd.DataFrame) -> pd.DataFrame:
    return (
        df_master.groupby("Category")[["Revenue", "Profit"]]
        .sum()
        .reset_index()
        .sort_values("Revenue", ascending=False)
    )


def regional_performance(df_master: pd.DataFrame) -> pd.DataFrame:
    return (
        df_master.groupby("Region")["Revenue"]
        .sum()
        .reset_index()
        .sort_values("Revenue", ascending=False)
    )


def segment_performance(df_master: pd.DataFrame) -> pd.DataFrame:
    return (
        df_master.groupby("Segment")["Revenue"]
        .sum()
        .reset_index()
        .sort_values("Revenue", ascending=False)
    )


def top_products(df_master: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    return (
        df_master.groupby("Product_Name")["Revenue"]
        .sum()
        .reset_index()
        .sort_values("Revenue", ascending=False)
        .head(n)
    )
