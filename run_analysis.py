"""Command-line entry point: rebuild the database and print a KPI summary.

Usage:
    python run_analysis.py              # clean existing CSVs and rebuild sales.db
    python run_analysis.py --regenerate # create a fresh synthetic dataset first
"""
import argparse

from src.analytics import (
    calculate_kpis,
    category_performance,
    monthly_performance,
    regional_performance,
    segment_performance,
    top_products,
    yearly_summary,
)
from src.config import DASHBOARD_IMAGE
from src.pipeline import run_etl
from src.visualizations import create_dashboard


def run_pipeline(regenerate: bool = False) -> dict:
    if regenerate:
        from src.generate_data import generate_synthetic_data

        generate_synthetic_data()

    result = run_etl()
    df_master = result["master"]

    kpis = calculate_kpis(df_master)
    monthly = monthly_performance(df_master)
    category = category_performance(df_master)
    regional = regional_performance(df_master)
    segment = segment_performance(df_master)
    products = top_products(df_master)
    dashboard_path = create_dashboard(df_master, monthly, category, regional, DASHBOARD_IMAGE)

    print("=" * 56)
    print("Sales & Revenue Analytics - pipeline summary")
    print("=" * 56)
    print("\nData quality")
    for key, value in result["quality_report"].items():
        print(f"  {key.replace('_', ' '):<28}{value:>10,}")
    print("\nKPIs (full history)")
    print(f"  Total revenue               ${kpis['revenue']:>14,.2f}")
    print(f"  Total profit                ${kpis['profit']:>14,.2f}")
    print(f"  Total orders                {kpis['orders']:>15,}")
    print(f"  Average order value         ${kpis['aov']:>14,.2f}")
    print(f"  Units sold                  {kpis['units']:>15,}")
    print(f"  Profit margin               {kpis['margin']:>14.2f}%")
    print("\nYearly summary")
    print(yearly_summary(df_master).round(2).to_string(index=False))
    print("\nTop 5 products by revenue")
    print(products.head()[["Product_Name", "Category", "Revenue", "Margin"]].round(2).to_string(index=False))
    print("\nRevenue by segment")
    print(segment[["Segment", "Revenue", "Share"]].round(2).to_string(index=False))
    print(f"\nDatabase:        {result['db_path']}")
    print(f"Static report:   {dashboard_path}")
    print("\nPipeline completed successfully.")
    return {
        "kpis": kpis, "monthly": monthly, "category": category, "regional": regional,
        "segment": segment, "products": products, "master": df_master,
        "dashboard_path": dashboard_path,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regenerate", action="store_true", help="regenerate synthetic data")
    run_pipeline(parser.parse_args().regenerate)
