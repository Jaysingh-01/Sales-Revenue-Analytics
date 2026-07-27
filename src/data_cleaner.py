"""Data cleaning and preprocessing for sales analytics."""

import pandas as pd


def clean_transactions(df_tx: pd.DataFrame, df_prod: pd.DataFrame) -> pd.DataFrame:
    """Clean transaction data and recalculate revenue/profit."""
    df = df_tx.drop_duplicates().copy()

    median_quantity = df["Quantity"].median()
    df["Quantity"] = df["Quantity"].fillna(median_quantity)
    df["Order_Date"] = pd.to_datetime(df["Order_Date"])
    df["Quantity"] = df["Quantity"].astype(int)

    df = df.merge(df_prod[["Product_ID", "Price"]], on="Product_ID", how="left")
    df["Revenue"] = ((df["Quantity"] * df["Price"]) * (1 - df["Discount"])).round(2)
    df["Profit"] = (df["Revenue"] * 0.40).round(2)
    return df.drop(columns=["Price"])


def build_master_dataset(
    df_tx: pd.DataFrame,
    df_cust: pd.DataFrame,
    df_prod: pd.DataFrame,
) -> pd.DataFrame:
    """Merge transactions with customer and product dimensions."""
    df_master = df_tx.merge(df_cust, on="Customer_ID", how="left")
    df_master = df_master.merge(df_prod, on="Product_ID", how="left")
    df_master["Year_Month"] = df_master["Order_Date"].dt.to_period("M").astype(str)
    return df_master
