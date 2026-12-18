"""ETL pipeline: CSV files -> cleaning -> SQLite database + master CSV."""
from __future__ import annotations

from pathlib import Path

from src.config import DATA_DIR, DATABASE_FILE, MASTER_DATASET, TRANSACTIONS_FILE
from src.data_cleaner import build_master_dataset, clean_transactions
from src.data_loader import load_all_datasets
from src.database import build_database


def run_etl(data_dir: Path = DATA_DIR, db_path: Path = DATABASE_FILE,
            master_csv: Path | None = MASTER_DATASET) -> dict:
    """Extract raw CSVs, clean them and load them into SQLite.

    Generates the synthetic dataset first if the raw files are missing.
    """
    if not (data_dir / TRANSACTIONS_FILE.name).exists():
        from src.generate_data import generate_synthetic_data

        generate_synthetic_data(data_dir)

    datasets = load_all_datasets(data_dir)
    df_tx, report = clean_transactions(datasets["transactions"], datasets["products"])
    df_cust = datasets["customers"].drop_duplicates("Customer_ID")
    df_prod = datasets["products"].drop_duplicates("Product_ID")
    df_master = build_master_dataset(df_tx, df_cust, df_prod)

    build_database(df_tx, df_cust, df_prod, report, db_path)
    if master_csv is not None:
        master_csv.parent.mkdir(parents=True, exist_ok=True)
        df_master.to_csv(master_csv, index=False)
    return {"master": df_master, "quality_report": report, "db_path": db_path}
