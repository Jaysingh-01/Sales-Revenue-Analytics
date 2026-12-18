"""SQLite storage layer.

The ETL pipeline writes a small star schema:

    dim_customers (Customer_ID PK)      dim_products (Product_ID PK)
                 \\                      /
                  fact_sales (Transaction_ID PK)

The dashboard reads from it with plain SQL, so every number on screen can be
traced back to a query.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

from src.config import DATABASE_FILE

MASTER_QUERY = """
SELECT
    f.Transaction_ID, f.Order_ID, f.Customer_ID, f.Product_ID, f.Order_Date,
    f.Quantity, f.Unit_Price, f.Discount, f.Revenue, f.Cost, f.Profit,
    c.Customer_Name, c.City, c.Segment, c.Region,
    p.Product_Name, p.Category, p.Sub_Category
FROM fact_sales AS f
LEFT JOIN dim_customers AS c ON c.Customer_ID = f.Customer_ID
LEFT JOIN dim_products  AS p ON p.Product_ID  = f.Product_ID
ORDER BY f.Order_Date
"""

# Predefined, read-only business queries shown on the "SQL reports" page.
REPORT_QUERIES: dict[str, str] = {
    "Revenue and profit by year": """
SELECT strftime('%Y', Order_Date)             AS year,
       COUNT(DISTINCT Order_ID)               AS orders,
       ROUND(SUM(Revenue), 2)                 AS revenue,
       ROUND(SUM(Profit), 2)                  AS profit,
       ROUND(100.0 * SUM(Profit) / SUM(Revenue), 2) AS margin_pct
FROM fact_sales
GROUP BY year
ORDER BY year;""",
    "Top 10 products by revenue": """
SELECT p.Product_Name, p.Category,
       SUM(f.Quantity)            AS units,
       ROUND(SUM(f.Revenue), 2)   AS revenue,
       ROUND(SUM(f.Profit), 2)    AS profit
FROM fact_sales f
JOIN dim_products p ON p.Product_ID = f.Product_ID
GROUP BY p.Product_ID
ORDER BY revenue DESC
LIMIT 10;""",
    "Revenue by region and segment": """
SELECT c.Region, c.Segment,
       COUNT(DISTINCT f.Order_ID)  AS orders,
       ROUND(SUM(f.Revenue), 2)    AS revenue
FROM fact_sales f
JOIN dim_customers c ON c.Customer_ID = f.Customer_ID
GROUP BY c.Region, c.Segment
ORDER BY c.Region, revenue DESC;""",
    "Top 10 customers by lifetime value": """
SELECT c.Customer_Name, c.Segment, c.Region,
       COUNT(DISTINCT f.Order_ID)  AS orders,
       ROUND(SUM(f.Revenue), 2)    AS lifetime_revenue,
       MAX(date(f.Order_Date))     AS last_order
FROM fact_sales f
JOIN dim_customers c ON c.Customer_ID = f.Customer_ID
GROUP BY c.Customer_ID
ORDER BY lifetime_revenue DESC
LIMIT 10;""",
    "Loss-making order lines by discount": """
SELECT Discount,
       COUNT(*)                                        AS lines,
       SUM(CASE WHEN Profit < 0 THEN 1 ELSE 0 END)     AS loss_lines,
       ROUND(100.0 * SUM(Profit) / SUM(Revenue), 2)    AS margin_pct
FROM fact_sales
GROUP BY Discount
ORDER BY Discount;""",
    "Monthly revenue with month-over-month growth": """
WITH monthly AS (
    SELECT strftime('%Y-%m', Order_Date) AS month,
           SUM(Revenue)                   AS revenue
    FROM fact_sales
    GROUP BY month
)
SELECT month,
       ROUND(revenue, 2) AS revenue,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
             / LAG(revenue) OVER (ORDER BY month), 2) AS mom_growth_pct
FROM monthly
ORDER BY month;""",
}


def build_database(
    df_tx: pd.DataFrame,
    df_cust: pd.DataFrame,
    df_prod: pd.DataFrame,
    quality_report: dict[str, int] | None = None,
    db_path: Path = DATABASE_FILE,
) -> Path:
    """Write cleaned tables to SQLite, replacing any previous version."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    fact_cols = [
        "Transaction_ID", "Order_ID", "Customer_ID", "Product_ID", "Order_Date",
        "Quantity", "Unit_Price", "Discount", "Revenue", "Cost", "Profit",
    ]
    fact = df_tx[fact_cols].copy()
    fact["Order_Date"] = fact["Order_Date"].dt.strftime("%Y-%m-%d %H:%M:%S")
    prod = df_prod.copy()
    if "Sub_Category" not in prod.columns:
        prod["Sub_Category"] = prod["Category"]

    with closing(sqlite3.connect(db_path)) as conn, conn:
        conn.executescript(
            """
            DROP TABLE IF EXISTS fact_sales;
            DROP TABLE IF EXISTS dim_customers;
            DROP TABLE IF EXISTS dim_products;
            DROP TABLE IF EXISTS etl_metadata;
            CREATE TABLE dim_customers (
                Customer_ID TEXT PRIMARY KEY, Customer_Name TEXT, City TEXT,
                Segment TEXT, Region TEXT);
            CREATE TABLE dim_products (
                Product_ID TEXT PRIMARY KEY, Product_Name TEXT, Category TEXT,
                Sub_Category TEXT, Price REAL, Unit_Cost REAL);
            CREATE TABLE fact_sales (
                Transaction_ID TEXT PRIMARY KEY, Order_ID TEXT NOT NULL,
                Customer_ID TEXT REFERENCES dim_customers(Customer_ID),
                Product_ID TEXT REFERENCES dim_products(Product_ID),
                Order_Date TEXT NOT NULL, Quantity INTEGER NOT NULL,
                Unit_Price REAL, Discount REAL, Revenue REAL, Cost REAL, Profit REAL);
            CREATE TABLE etl_metadata (key TEXT PRIMARY KEY, value TEXT);
            """
        )
        df_cust[["Customer_ID", "Customer_Name", "City", "Segment", "Region"]].to_sql(
            "dim_customers", conn, if_exists="append", index=False
        )
        prod_cols = ["Product_ID", "Product_Name", "Category", "Sub_Category", "Price"]
        if "Unit_Cost" in prod.columns:
            prod_cols.append("Unit_Cost")
        prod[prod_cols].to_sql("dim_products", conn, if_exists="append", index=False)
        fact.to_sql("fact_sales", conn, if_exists="append", index=False)
        conn.executescript(
            """
            CREATE INDEX idx_sales_date ON fact_sales(Order_Date);
            CREATE INDEX idx_sales_customer ON fact_sales(Customer_ID);
            CREATE INDEX idx_sales_product ON fact_sales(Product_ID);
            """
        )
        conn.execute(
            "INSERT INTO etl_metadata(key, value) VALUES (?, ?)",
            ("quality_report", json.dumps(quality_report or {})),
        )
    return db_path


def _connect_read_only(db_path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)


def load_master_from_db(db_path: Path = DATABASE_FILE) -> pd.DataFrame:
    """Return the denormalised sales table used by the dashboard."""
    with closing(_connect_read_only(db_path)) as conn:
        df = pd.read_sql_query(MASTER_QUERY, conn, parse_dates=["Order_Date"])
    df["Year_Month"] = df["Order_Date"].dt.to_period("M").astype(str)
    return df


def load_quality_report(db_path: Path = DATABASE_FILE) -> dict[str, int]:
    with closing(_connect_read_only(db_path)) as conn:
        row = conn.execute(
            "SELECT value FROM etl_metadata WHERE key = ?", ("quality_report",)
        ).fetchone()
    return json.loads(row[0]) if row else {}


def run_report(name: str, db_path: Path = DATABASE_FILE) -> pd.DataFrame:
    """Run one of the predefined queries in REPORT_QUERIES (read-only)."""
    if name not in REPORT_QUERIES:
        raise KeyError(f"Unknown report: {name}")
    with closing(_connect_read_only(db_path)) as conn:
        return pd.read_sql_query(REPORT_QUERIES[name], conn)
