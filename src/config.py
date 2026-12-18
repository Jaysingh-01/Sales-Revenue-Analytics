"""Central place for file paths and app-wide constants."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "outputs"

CUSTOMERS_FILE = DATA_DIR / "customers_dataset.csv"
PRODUCTS_FILE = DATA_DIR / "products_dataset.csv"
TRANSACTIONS_FILE = DATA_DIR / "sales_transactions_dataset.csv"
METRICS_FILE = DATA_DIR / "business_metrics_dataset.csv"

# SQLite database built by the ETL pipeline (run_analysis.py).
DATABASE_FILE = DATA_DIR / "sales.db"

DASHBOARD_IMAGE = OUTPUT_DIR / "corporate_sales_dashboard.png"
MASTER_DATASET = OUTPUT_DIR / "master_analytical_dataset.csv"

CURRENCY = "$"
