"""Data import utilities for the Sales & Revenue Analytics Dashboard."""

from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_data(file_path: str | Path) -> pd.DataFrame:
    """Load a sales dataset from CSV or Excel."""
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".csv":
        return pd.read_csv(path)
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    raise ValueError(f"Unsupported file format: {suffix}")


def load_all_datasets(data_dir: Path | None = None) -> dict[str, pd.DataFrame]:
    """Load customers, products, transactions, and business metrics tables."""
    base = data_dir or DATA_DIR
    return {
        "customers": load_data(base / "customers_dataset.csv"),
        "products": load_data(base / "products_dataset.csv"),
        "transactions": load_data(base / "sales_transactions_dataset.csv"),
        "business_metrics": load_data(base / "business_metrics_dataset.csv"),
    }
