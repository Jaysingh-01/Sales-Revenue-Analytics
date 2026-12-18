"""Unit tests for KPI formulas, periods, cleaning and the database layer."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from src import analytics as an
from src.data_cleaner import build_master_dataset, clean_transactions
from src.database import build_database, load_master_from_db, run_report, REPORT_QUERIES


@pytest.fixture
def sales() -> pd.DataFrame:
    """Two orders in Jan 2025 and one in Feb 2025, values chosen by hand."""
    return pd.DataFrame({
        "Transaction_ID": ["T1", "T2", "T3", "T4"],
        "Order_ID": ["O1", "O1", "O2", "O3"],
        "Customer_ID": ["C1", "C1", "C2", "C1"],
        "Customer_Name": ["A", "A", "B", "A"],
        "City": ["X", "X", "Y", "X"],
        "Order_Date": pd.to_datetime(["2025-01-05", "2025-01-05", "2025-01-20", "2025-02-10"]),
        "Quantity": [2, 1, 3, 4],
        "Discount": [0.0, 0.0, 0.1, 0.2],
        "Revenue": [200.0, 100.0, 300.0, 400.0],
        "Cost": [120.0, 50.0, 330.0, 200.0],
        "Profit": [80.0, 50.0, -30.0, 200.0],
        "Region": ["East", "East", "West", "East"],
        "Segment": ["Consumer", "Consumer", "Corporate", "Consumer"],
        "Category": ["Tech", "Office", "Tech", "Office"],
        "Product_Name": ["P1", "P2", "P1", "P2"],
        "Year_Month": ["2025-01", "2025-01", "2025-01", "2025-02"],
    })


def test_kpi_formulas(sales):
    k = an.calculate_kpis(sales)
    assert k["revenue"] == 1000
    assert k["profit"] == 300
    assert k["profit"] == k["revenue"] - k["cost"]
    assert k["orders"] == 3                       # distinct orders, not lines
    assert k["aov"] == pytest.approx(1000 / 3)
    assert k["units"] == 10
    assert k["margin"] == pytest.approx(30.0)
    assert k["customers"] == 2


def test_kpis_on_empty_frame_do_not_divide_by_zero(sales):
    k = an.calculate_kpis(sales.iloc[0:0])
    assert k["revenue"] == 0 and k["aov"] == 0 and k["margin"] == 0


def test_pct_change_and_safe_divide():
    assert an.pct_change(120, 100) == pytest.approx(20)
    assert an.pct_change(80, 100) == pytest.approx(-20)
    assert an.pct_change(50, 0) is None
    assert an.pct_change(50, np.nan) is None
    assert an.safe_divide(1, 0) == 0
    assert an.safe_divide(np.nan, 5) == 0


def test_compare_kpis_margin_in_percentage_points(sales):
    jan = sales[sales["Year_Month"] == "2025-01"]
    feb = sales[sales["Year_Month"] == "2025-02"]
    t = an.compare_kpis(feb, jan).set_index("key")
    assert t.loc["revenue", "change"] == pytest.approx((400 - 600) / 600 * 100)
    jan_margin, feb_margin = 100 / 600 * 100, 50.0
    assert t.loc["margin", "change"] == pytest.approx(feb_margin - jan_margin)
    assert t.loc["margin", "unit"] == "pp"


def test_compare_kpis_without_previous_data(sales):
    t = an.compare_kpis(sales, sales.iloc[0:0]).set_index("key")
    assert t["change"].isna().all()


@pytest.mark.parametrize("start,end,expected", [
    (date(2025, 1, 1), date(2025, 12, 31), (date(2024, 1, 1), date(2024, 12, 31))),
    (date(2025, 4, 1), date(2025, 6, 30), (date(2025, 1, 1), date(2025, 3, 31))),
    (date(2025, 3, 1), date(2025, 3, 31), (date(2025, 2, 1), date(2025, 2, 28))),
    (date(2025, 3, 10), date(2025, 3, 19), (date(2025, 2, 28), date(2025, 3, 9))),
])
def test_previous_period(start, end, expected):
    assert an.previous_period(start, end) == expected


def test_filter_by_dates_includes_end_day():
    df = pd.DataFrame({"Order_Date": pd.to_datetime(["2025-01-31 23:59:00", "2025-02-01 00:00:00"])})
    assert len(an.filter_by_dates(df, date(2025, 1, 1), date(2025, 1, 31))) == 1


def test_dimension_filters(sales):
    f = an.Filters(date(2025, 1, 1), date(2025, 12, 31), regions=("West",))
    assert an.apply_dimension_filters(sales, f)["Region"].unique().tolist() == ["West"]
    assert len(an.apply_dimension_filters(sales, an.Filters(date(2025, 1, 1), date(2025, 1, 1)))) == 4


def test_monthly_growth(sales):
    ts = an.revenue_over_time(sales, "Monthly")
    assert ts["Revenue"].tolist() == [600, 400]
    assert np.isnan(ts["Growth"].iloc[0])
    assert ts["Growth"].iloc[1] == pytest.approx(-33.333, rel=1e-3)


def test_performance_by_share_sums_to_100(sales):
    p = an.performance_by(sales, "Category")
    assert p["Share"].sum() == pytest.approx(100)
    tech = p.set_index("Category").loc["Tech"]
    assert tech["Margin"] == pytest.approx(50 / 500 * 100)


def test_pareto_cumulative_share_ends_at_100(sales):
    assert an.pareto_analysis(sales)["Cumulative share"].iloc[-1] == pytest.approx(100)


def test_new_vs_returning(sales):
    nvr = an.new_vs_returning(sales, sales).set_index(["Month", "Customer type"])["Customers"]
    assert nvr[(pd.Timestamp("2025-01-01"), "New")] == 2
    assert nvr[(pd.Timestamp("2025-02-01"), "Returning")] == 1


def test_insights_flag_loss_making_product(sales):
    sales = sales.copy()
    sales.loc[sales["Product_Name"] == "P1", "Profit"] = -10
    titles = [i.title for i in an.generate_insights(sales, sales.iloc[0:0])]
    assert any("P1 is losing money" in t for t in titles)


def test_clean_transactions_recalculates_financials():
    products = pd.DataFrame({"Product_ID": ["P1"], "Product_Name": ["Pen"], "Category": ["Office"],
                             "Price": [10.0], "Unit_Cost": [6.0]})
    raw = pd.DataFrame({
        "Transaction_ID": ["T1", "T1", "T2", "T3", "T4"],
        "Order_ID": ["O1", "O1", "O2", "O3", "O4"],
        "Customer_ID": ["C1"] * 5,
        "Product_ID": ["P1"] * 5,
        "Order_Date": ["2025-01-01", "2025-01-01", "2025-01-02", "not a date", "2025-01-03"],
        "Quantity": [2, 2, np.nan, 1, -1],
        "Discount": [0.5, 0.5, np.nan, 0, 0],
    })
    clean, report = clean_transactions(raw, products)
    assert report["duplicates_removed"] == 1
    assert report["invalid_dates_removed"] == 1
    assert report["invalid_quantity_removed"] == 1
    assert report["missing_discount_filled"] == 1
    t1 = clean.set_index("Transaction_ID").loc["T1"]
    assert t1["Revenue"] == 10.0          # 2 x 10 x (1 - 0.5)
    assert t1["Cost"] == 12.0             # 2 x 6
    assert t1["Profit"] == -2.0           # Revenue - Cost


def test_database_round_trip(tmp_path):
    products = pd.DataFrame({"Product_ID": ["P1"], "Product_Name": ["Pen"], "Category": ["Office"],
                             "Sub_Category": ["Writing"], "Price": [10.0], "Unit_Cost": [6.0]})
    customers = pd.DataFrame({"Customer_ID": ["C1"], "Customer_Name": ["A"], "City": ["X"],
                              "Segment": ["Consumer"], "Region": ["East"]})
    raw = pd.DataFrame({"Transaction_ID": ["T1"], "Order_ID": ["O1"], "Customer_ID": ["C1"],
                        "Product_ID": ["P1"], "Order_Date": ["2025-01-01 10:00:00"],
                        "Quantity": [3], "Discount": [0.0]})
    clean, report = clean_transactions(raw, products)
    db = build_database(clean, customers, products, report, tmp_path / "t.db")
    master = load_master_from_db(db)
    assert master.loc[0, "Revenue"] == 30.0 and master.loc[0, "Region"] == "East"
    assert len(build_master_dataset(clean, customers, products)) == 1
    for name in REPORT_QUERIES:
        assert isinstance(run_report(name, db), pd.DataFrame)
