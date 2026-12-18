"""Data cleaning and preprocessing for sales analytics."""
from __future__ import annotations

import pandas as pd

REQUIRED_TX_COLUMNS = {"Transaction_ID", "Customer_ID", "Product_ID", "Order_Date", "Quantity"}


def clean_transactions(
    df_tx: pd.DataFrame, df_prod: pd.DataFrame
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Clean raw transactions and recalculate Revenue, Cost and Profit.

    Steps
    1. Remove exact duplicate rows.
    2. Parse dates and drop rows with an unparseable date.
    3. Fill missing Quantity with the median, missing Discount with 0.
    4. Drop rows with non-positive quantity (returns / data-entry errors).
    5. Recalculate financials from product master data:
         Revenue = Quantity x Price x (1 - Discount)
         Cost    = Quantity x Unit_Cost
         Profit  = Revenue - Cost

    Returns the cleaned frame and a small data-quality report.
    """
    missing = REQUIRED_TX_COLUMNS - set(df_tx.columns)
    if missing:
        raise ValueError(f"Transactions file is missing columns: {sorted(missing)}")

    report = {"raw_rows": len(df_tx)}
    df = df_tx.drop_duplicates().copy()
    report["duplicates_removed"] = report["raw_rows"] - len(df)

    df["Order_Date"] = pd.to_datetime(df["Order_Date"], errors="coerce")
    report["invalid_dates_removed"] = int(df["Order_Date"].isna().sum())
    df = df.dropna(subset=["Order_Date"])

    report["missing_quantity_filled"] = int(df["Quantity"].isna().sum())
    df["Quantity"] = df["Quantity"].fillna(df["Quantity"].median())

    if "Discount" not in df.columns:
        df["Discount"] = 0.0
    report["missing_discount_filled"] = int(df["Discount"].isna().sum())
    df["Discount"] = df["Discount"].fillna(0.0).clip(0, 1)

    invalid_qty = df["Quantity"] <= 0
    report["invalid_quantity_removed"] = int(invalid_qty.sum())
    df = df[~invalid_qty].copy()
    df["Quantity"] = df["Quantity"].round().astype(int)

    # Older datasets have one order per transaction line.
    if "Order_ID" not in df.columns:
        df["Order_ID"] = df["Transaction_ID"]

    prod_cols = ["Product_ID", "Price"] + (["Unit_Cost"] if "Unit_Cost" in df_prod.columns else [])
    df = df.drop(columns=["Unit_Price", "Revenue", "Cost", "Profit", "Month"], errors="ignore")
    df = df.merge(df_prod[prod_cols], on="Product_ID", how="left")
    unknown_products = df["Price"].isna()
    report["unknown_product_removed"] = int(unknown_products.sum())
    df = df[~unknown_products].copy()

    if "Unit_Cost" not in df.columns:
        # Fallback for datasets without cost data: assume a 60% cost ratio.
        df["Unit_Cost"] = df["Price"] * 0.60

    df["Revenue"] = (df["Quantity"] * df["Price"] * (1 - df["Discount"])).round(2)
    df["Cost"] = (df["Quantity"] * df["Unit_Cost"]).round(2)
    df["Profit"] = (df["Revenue"] - df["Cost"]).round(2)
    df = df.rename(columns={"Price": "Unit_Price"}).drop(columns=["Unit_Cost"])

    report["clean_rows"] = len(df)
    return df.reset_index(drop=True), report


def build_master_dataset(
    df_tx: pd.DataFrame,
    df_cust: pd.DataFrame,
    df_prod: pd.DataFrame,
) -> pd.DataFrame:
    """Merge transactions with customer and product dimensions."""
    prod = df_prod.drop(columns=["Price", "Unit_Cost"], errors="ignore")
    df_master = df_tx.merge(df_cust, on="Customer_ID", how="left")
    df_master = df_master.merge(prod, on="Product_ID", how="left")
    for col in ("Region", "Segment", "City", "Customer_Name", "Category", "Product_Name"):
        if col in df_master.columns:
            df_master[col] = df_master[col].fillna("Unknown")
    if "Sub_Category" not in df_master.columns:
        df_master["Sub_Category"] = df_master["Category"]
    df_master["Year_Month"] = df_master["Order_Date"].dt.to_period("M").astype(str)
    return df_master.sort_values("Order_Date").reset_index(drop=True)
