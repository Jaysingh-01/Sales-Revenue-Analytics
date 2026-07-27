"""Main pipeline: load, clean, analyze, and visualize sales data."""

from pathlib import Path

from src.analytics import (
    calculate_kpis,
    category_performance,
    monthly_performance,
    regional_performance,
    segment_performance,
    top_products,
)
from src.data_cleaner import build_master_dataset, clean_transactions
from src.data_loader import load_all_datasets
from src.visualizations import create_dashboard

PROJECT_ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = PROJECT_ROOT / "outputs"


def run_pipeline() -> dict:
    datasets = load_all_datasets()
    df_tx = clean_transactions(datasets["transactions"], datasets["products"])
    df_master = build_master_dataset(df_tx, datasets["customers"], datasets["products"])

    kpis = calculate_kpis(df_master)
    monthly = monthly_performance(df_master)
    category = category_performance(df_master)
    regional = regional_performance(df_master)
    segment = segment_performance(df_master)
    products = top_products(df_master)

    dashboard_path = create_dashboard(
        df_master,
        monthly,
        category,
        regional,
        OUTPUT_DIR / "corporate_sales_dashboard.png",
    )

    df_master.to_csv(OUTPUT_DIR / "master_analytical_dataset.csv", index=False)

    print("=" * 50)
    print("Sales & Revenue Analytics Dashboard")
    print("=" * 50)
    print("\n--- Executive KPI Summary ---")
    for key, value in kpis.items():
        if "Revenue" in key or "Profit" in key or "Value" in key:
            print(f"{key}: ${value:,.2f}" if isinstance(value, float) else f"{key}: {value:,}")
        elif "%" in key:
            print(f"{key}: {value:.2f}%")
        else:
            print(f"{key}: {value:,}")

    print("\n--- Top 5 Products by Revenue ---")
    print(products.head().to_string(index=False))

    print("\n--- Revenue by Customer Segment ---")
    print(segment.to_string(index=False))

    print(f"\nDashboard saved to: {dashboard_path}")
    print(f"Master dataset saved to: {OUTPUT_DIR / 'master_analytical_dataset.csv'}")
    print("\nPipeline completed successfully.")

    return {
        "kpis": kpis,
        "monthly": monthly,
        "category": category,
        "regional": regional,
        "segment": segment,
        "products": products,
        "master": df_master,
        "dashboard_path": dashboard_path,
    }


if __name__ == "__main__":
    run_pipeline()
