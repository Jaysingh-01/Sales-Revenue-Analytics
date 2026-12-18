"""Generate a realistic, reproducible synthetic sales dataset.

The generated data mimics a B2B/B2C office and technology retailer operating in
four US regions between 2023 and 2025. It intentionally contains a small
number of data quality problems (duplicates, missing values, invalid rows) so
the cleaning step in ``data_cleaner.py`` has real work to do.

Run directly:  python -m src.generate_data
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.config import (
    CUSTOMERS_FILE,
    DATA_DIR,
    METRICS_FILE,
    PRODUCTS_FILE,
    TRANSACTIONS_FILE,
)

SEED = 42
START_DATE = "2023-01-01"
END_DATE = "2025-12-31"
N_CUSTOMERS = 400
BASE_ORDERS_PER_DAY = 3.2

# (name, category, sub_category, list price, unit cost)
PRODUCTS = [
    ("27-inch Monitor", "Electronics", "Displays", 289.00, 201.00),
    ("Mechanical Keyboard", "Electronics", "Peripherals", 119.00, 64.00),
    ("Wireless Mouse", "Electronics", "Peripherals", 39.00, 17.50),
    ("Docking Station", "Electronics", "Peripherals", 189.00, 128.00),
    ("Noise-Cancelling Headphones", "Electronics", "Audio", 249.00, 151.00),
    ("Webcam HD", "Electronics", "Peripherals", 79.00, 49.00),
    ("Ring Binder", "Office Supplies", "Binders", 6.50, 2.40),
    ("Copy Paper (5 reams)", "Office Supplies", "Paper", 32.00, 23.50),
    ("Gel Pens Set", "Office Supplies", "Writing", 12.00, 4.10),
    ("Heavy-Duty Stapler", "Office Supplies", "Fasteners", 24.00, 11.00),
    ("Desk Organizer", "Office Supplies", "Storage", 29.00, 13.00),
    ("Label Printer", "Office Supplies", "Machines", 149.00, 118.00),
    ("Ergonomic Chair", "Furniture", "Chairs", 429.00, 268.00),
    ("LED Desk Lamp", "Furniture", "Lighting", 59.00, 31.00),
    ("Standing Desk", "Furniture", "Tables", 649.00, 574.00),
    ("Bookcase", "Furniture", "Storage", 219.00, 162.00),
    ("Filing Cabinet", "Furniture", "Storage", 279.00, 187.00),
    ("Conference Table", "Furniture", "Tables", 1199.00, 1032.00),
    ("Cloud Server License", "Technology", "Software", 499.00, 145.00),
    ("Biometric Scanner", "Technology", "Security", 349.00, 236.00),
    ("Business Router", "Technology", "Networking", 399.00, 262.00),
    ("Backup Drive 4TB", "Technology", "Storage", 159.00, 104.00),
    ("IP Desk Phone", "Technology", "Phones", 189.00, 117.00),
    ("Laser Printer", "Technology", "Machines", 549.00, 437.00),
]

# How often each product is picked (higher = more popular).
PRODUCT_POPULARITY = [
    6, 7, 10, 5, 5, 6,
    12, 11, 12, 7, 8, 3,
    5, 6, 2, 2, 3, 1,
    3, 2, 3, 5, 4, 2,
]

CITIES = {
    "East": ["New York", "Boston", "Philadelphia", "Washington"],
    "West": ["Los Angeles", "San Francisco", "Seattle", "Denver"],
    "Central": ["Chicago", "Detroit", "Minneapolis", "Dallas"],
    "South": ["Houston", "Miami", "Atlanta", "Charlotte"],
}
REGION_WEIGHTS = {"East": 0.31, "West": 0.30, "Central": 0.21, "South": 0.18}

SEGMENTS = ["Consumer", "Corporate", "Small Business", "Home Office"]
SEGMENT_WEIGHTS = [0.40, 0.30, 0.18, 0.12]
# Average quantity multiplier by segment (corporate buyers order more units).
SEGMENT_QTY = {"Consumer": 1.0, "Corporate": 1.8, "Small Business": 1.4, "Home Office": 0.9}

FIRST_NAMES = [
    "Aarav", "Olivia", "Liam", "Emma", "Noah", "Ava", "Ethan", "Sophia", "Mason", "Isabella",
    "Lucas", "Mia", "Arjun", "Priya", "James", "Harper", "Benjamin", "Amelia", "Elijah", "Evelyn",
    "Rohan", "Ananya", "Daniel", "Chloe", "Henry", "Grace", "Samuel", "Zoe", "David", "Nora",
]
LAST_NAMES = [
    "Sharma", "Smith", "Johnson", "Patel", "Brown", "Garcia", "Miller", "Davis", "Wilson", "Moore",
    "Taylor", "Anderson", "Thomas", "Jackson", "White", "Harris", "Martin", "Lee", "Walker", "Clark",
]
COMPANY_WORDS = [
    "Apex", "Blue Ridge", "Summit", "Northwind", "Bright", "Vertex", "Pioneer", "Cedar", "Harbor",
    "Silverline", "Keystone", "Evergreen", "Granite", "Horizon", "Lakeside", "Metro", "Orion",
]
COMPANY_SUFFIX = ["Solutions", "Partners", "Group", "Labs", "Consulting", "Industries", "Systems"]

MONTH_SEASONALITY = {
    1: 0.82, 2: 0.86, 3: 1.02, 4: 0.95, 5: 0.98, 6: 1.00,
    7: 0.93, 8: 1.05, 9: 1.10, 10: 1.04, 11: 1.22, 12: 1.30,
}
WEEKDAY_EFFECT = {0: 1.10, 1: 1.12, 2: 1.10, 3: 1.06, 4: 1.00, 5: 0.80, 6: 0.70}
ANNUAL_GROWTH = 0.14


def _build_products() -> pd.DataFrame:
    rows = []
    for i, (name, cat, sub, price, cost) in enumerate(PRODUCTS, start=1):
        rows.append(
            {
                "Product_ID": f"PROD-{i:03d}",
                "Product_Name": name,
                "Category": cat,
                "Sub_Category": sub,
                "Price": price,
                "Unit_Cost": cost,
            }
        )
    return pd.DataFrame(rows)


def _build_customers(rng: np.random.Generator) -> pd.DataFrame:
    regions = list(REGION_WEIGHTS)
    region_p = np.array(list(REGION_WEIGHTS.values()))
    rows = []
    for i in range(1, N_CUSTOMERS + 1):
        region = rng.choice(regions, p=region_p)
        segment = rng.choice(SEGMENTS, p=SEGMENT_WEIGHTS)
        if segment in ("Corporate", "Small Business"):
            name = f"{rng.choice(COMPANY_WORDS)} {rng.choice(COMPANY_SUFFIX)}"
        else:
            name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
        rows.append(
            {
                "Customer_ID": f"CUST-{i:04d}",
                "Customer_Name": name,
                "City": rng.choice(CITIES[region]),
                "Segment": segment,
                "Region": region,
            }
        )
    return pd.DataFrame(rows)


def _region_trend(region: str, date: pd.Timestamp) -> float:
    """Region-specific momentum so that the data contains real stories.

    Central weakens during 2025 and South grows quickly, which the insights
    engine should detect.
    """
    years = (date - pd.Timestamp(START_DATE)).days / 365.25
    if region == "Central" and date.year == 2025:
        return 0.72
    if region == "South":
        return 1.0 + 0.10 * years
    return 1.0


def _build_transactions(
    rng: np.random.Generator, products: pd.DataFrame, customers: pd.DataFrame
) -> pd.DataFrame:
    dates = pd.date_range(START_DATE, END_DATE, freq="D")
    start = dates[0]

    # Customer purchase propensity follows a long-tail distribution so a
    # small group of customers drives a large share of revenue.
    cust_weight = rng.pareto(1.6, len(customers)) + 0.3
    cust_regions = customers["Region"].to_numpy()
    cust_segments = customers["Segment"].to_numpy()
    cust_ids = customers["Customer_ID"].to_numpy()

    prod_p = np.array(PRODUCT_POPULARITY, dtype=float)
    prod_p = prod_p / prod_p.sum()
    prod_ids = products["Product_ID"].to_numpy()
    prod_prices = products["Price"].to_numpy()
    prod_costs = products["Unit_Cost"].to_numpy()
    prod_names = products["Product_Name"].to_numpy()

    rows = []
    order_no = 0
    line_no = 0
    for day in dates:
        years = (day - start).days / 365.25
        expected = (
            BASE_ORDERS_PER_DAY
            * (1 + ANNUAL_GROWTH) ** years
            * MONTH_SEASONALITY[day.month]
            * WEEKDAY_EFFECT[day.weekday()]
        )
        n_orders = rng.poisson(expected)
        for _ in range(n_orders):
            # Pick a customer, then accept/reject based on regional momentum.
            idx = rng.choice(len(customers), p=cust_weight / cust_weight.sum())
            if rng.random() > min(1.0, _region_trend(cust_regions[idx], day) / 1.3):
                continue
            order_no += 1
            order_id = f"ORD-{order_no:06d}"
            seconds = int(rng.integers(8 * 3600, 20 * 3600))
            order_ts = day + pd.Timedelta(seconds=seconds)
            n_lines = int(rng.choice([1, 2, 3, 4], p=[0.55, 0.28, 0.12, 0.05]))
            chosen = rng.choice(len(products), size=n_lines, replace=False, p=prod_p)
            for p_idx in chosen:
                line_no += 1
                base_qty = rng.integers(1, 6) * SEGMENT_QTY[cust_segments[idx]]
                if prod_prices[p_idx] < 40:
                    base_qty *= 2.5
                qty = max(1, int(round(base_qty)))
                discount = float(
                    rng.choice([0.0, 0.05, 0.10, 0.15, 0.20, 0.30],
                               p=[0.52, 0.16, 0.14, 0.08, 0.07, 0.03])
                )
                # Headphones lose momentum in 2025 (an underperformer story).
                if prod_names[p_idx] == "Noise-Cancelling Headphones" and day.year == 2025:
                    if rng.random() < 0.55:
                        continue
                price = prod_prices[p_idx]
                cost = prod_costs[p_idx]
                revenue = round(qty * price * (1 - discount), 2)
                total_cost = round(qty * cost, 2)
                rows.append(
                    {
                        "Transaction_ID": f"TXN-{line_no:06d}",
                        "Order_ID": order_id,
                        "Customer_ID": cust_ids[idx],
                        "Product_ID": prod_ids[p_idx],
                        "Order_Date": order_ts.strftime("%Y-%m-%d %H:%M:%S"),
                        "Quantity": float(qty),
                        "Unit_Price": price,
                        "Discount": discount,
                        "Revenue": revenue,
                        "Cost": total_cost,
                        "Profit": round(revenue - total_cost, 2),
                    }
                )
    return pd.DataFrame(rows)


def _inject_quality_issues(rng: np.random.Generator, df: pd.DataFrame) -> pd.DataFrame:
    """Add realistic data problems: missing values, duplicates and bad rows."""
    df = df.copy()
    n = len(df)
    missing_qty = rng.choice(n, size=int(n * 0.01), replace=False)
    df.loc[missing_qty, "Quantity"] = np.nan
    missing_disc = rng.choice(n, size=int(n * 0.005), replace=False)
    df.loc[missing_disc, "Discount"] = np.nan
    bad_qty = rng.choice(n, size=8, replace=False)
    df.loc[bad_qty, "Quantity"] = -1
    duplicates = df.sample(n=int(n * 0.006), random_state=SEED)
    df = pd.concat([df, duplicates], ignore_index=True)
    return df.sort_values(["Order_Date", "Transaction_ID"]).reset_index(drop=True)


def _build_monthly_metrics(df: pd.DataFrame) -> pd.DataFrame:
    clean = df.drop_duplicates()
    clean = clean[clean["Quantity"].fillna(1) > 0]
    month = pd.to_datetime(clean["Order_Date"]).dt.to_period("M").astype(str)
    out = (
        clean.assign(Month=month)
        .groupby("Month")
        .agg(Revenue=("Revenue", "sum"), Profit=("Profit", "sum"), Total_Orders=("Order_ID", "nunique"))
        .reset_index()
    )
    out["Revenue"] = out["Revenue"].round(2)
    out["Profit"] = out["Profit"].round(2)
    out["Growth_Rate"] = out["Revenue"].pct_change().fillna(0).round(4)
    return out


def generate_synthetic_data(data_dir: Path = DATA_DIR, seed: int = SEED) -> dict[str, Path]:
    """Create all four CSV files used by the pipeline and return their paths."""
    rng = np.random.default_rng(seed)
    data_dir.mkdir(parents=True, exist_ok=True)

    products = _build_products()
    customers = _build_customers(rng)
    transactions = _build_transactions(rng, products, customers)
    metrics = _build_monthly_metrics(transactions)
    transactions = _inject_quality_issues(rng, transactions)

    paths = {
        "products": data_dir / PRODUCTS_FILE.name,
        "customers": data_dir / CUSTOMERS_FILE.name,
        "transactions": data_dir / TRANSACTIONS_FILE.name,
        "business_metrics": data_dir / METRICS_FILE.name,
    }
    products.to_csv(paths["products"], index=False)
    customers.to_csv(paths["customers"], index=False)
    transactions.to_csv(paths["transactions"], index=False)
    metrics.to_csv(paths["business_metrics"], index=False)
    return paths


if __name__ == "__main__":
    for name, path in generate_synthetic_data().items():
        print(f"{name:<18} -> {path}")
