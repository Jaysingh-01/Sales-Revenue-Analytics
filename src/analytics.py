"""KPI calculations, aggregations and the rule-based insights engine.

All functions are pure Pandas/NumPy so they can be unit tested without
Streamlit. Formulas used throughout the project:

    Revenue           = sum(Revenue)
    Cost              = sum(Cost)
    Profit            = Revenue - Cost
    Orders            = count of distinct Order_ID
    AOV               = Revenue / Orders
    Profit margin (%) = Profit / Revenue x 100
    Growth (%)        = (Current - Previous) / Previous x 100
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd

FREQ_ALIASES = {"Daily": "D", "Weekly": "W-MON", "Monthly": "MS", "Quarterly": "QS", "Yearly": "YS"}


# --------------------------------------------------------------------------- #
# Safe maths helpers
# --------------------------------------------------------------------------- #
def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Divide, returning ``default`` when the denominator is 0 or missing."""
    if denominator is None or pd.isna(denominator) or denominator == 0:
        return default
    if numerator is None or pd.isna(numerator):
        return default
    return float(numerator) / float(denominator)


def pct_change(current: float, previous: float) -> float | None:
    """Percentage growth. Returns None when there is no valid previous value."""
    if previous is None or pd.isna(previous) or previous == 0:
        return None
    if current is None or pd.isna(current):
        return None
    return (float(current) - float(previous)) / abs(float(previous)) * 100


# --------------------------------------------------------------------------- #
# Filtering and periods
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Filters:
    start: date
    end: date
    regions: tuple[str, ...] = ()
    segments: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()


def apply_dimension_filters(df: pd.DataFrame, f: Filters) -> pd.DataFrame:
    """Filter by region, segment and category. Empty selection = all values."""
    mask = pd.Series(True, index=df.index)
    if f.regions:
        mask &= df["Region"].isin(f.regions)
    if f.segments:
        mask &= df["Segment"].isin(f.segments)
    if f.categories:
        mask &= df["Category"].isin(f.categories)
    return df[mask]


def filter_by_dates(df: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    """Keep rows with start <= Order_Date <= end (end date inclusive)."""
    start_ts = pd.Timestamp(start)
    end_ts = pd.Timestamp(end) + pd.Timedelta(days=1)
    return df[(df["Order_Date"] >= start_ts) & (df["Order_Date"] < end_ts)]


def previous_period(start: date, end: date) -> tuple[date, date]:
    """Window of equal length immediately before [start, end].

    Full calendar years/quarters/months map to the previous year/quarter/month
    so that e.g. Jan-Dec 2025 compares with Jan-Dec 2024 (not 365 days).
    """
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    for months in (12, 3, 1):
        is_full_block = (
            s.day == 1
            and (e + pd.Timedelta(days=1)).day == 1
            and (e.year - s.year) * 12 + e.month - s.month + 1 == months
        )
        if is_full_block:
            prev_start = (s - pd.DateOffset(months=months)).date()
            return prev_start, (s - pd.Timedelta(days=1)).date()
    length = (e - s).days + 1
    prev_end = s - pd.Timedelta(days=1)
    prev_start = prev_end - pd.Timedelta(days=length - 1)
    return prev_start.date(), prev_end.date()


def same_period_last_year(start: date, end: date) -> tuple[date, date]:
    s = pd.Timestamp(start) - pd.DateOffset(years=1)
    e = pd.Timestamp(end) - pd.DateOffset(years=1)
    return s.date(), e.date()


# --------------------------------------------------------------------------- #
# KPIs
# --------------------------------------------------------------------------- #
KPI_DEFINITIONS = {
    "revenue": ("Total revenue", "Sum of net sales after discounts."),
    "orders": ("Total orders", "Count of distinct orders."),
    "profit": ("Total profit", "Revenue minus cost of goods sold."),
    "aov": ("Average order value", "Total revenue / total orders."),
    "units": ("Units sold", "Sum of quantity sold."),
    "margin": ("Profit margin", "Total profit / total revenue x 100."),
}


def calculate_kpis(df: pd.DataFrame) -> dict[str, float]:
    """Core KPIs for a (filtered) master dataset. Safe on empty frames."""
    revenue = float(df["Revenue"].sum()) if len(df) else 0.0
    cost = float(df["Cost"].sum()) if len(df) and "Cost" in df else 0.0
    profit = float(df["Profit"].sum()) if len(df) else 0.0
    order_col = "Order_ID" if "Order_ID" in df.columns else "Transaction_ID"
    orders = int(df[order_col].nunique()) if len(df) else 0
    return {
        "revenue": revenue,
        "cost": cost,
        "profit": profit,
        "orders": orders,
        "aov": safe_divide(revenue, orders),
        "units": int(df["Quantity"].sum()) if len(df) else 0,
        "margin": safe_divide(profit, revenue) * 100,
        "customers": int(df["Customer_ID"].nunique()) if len(df) else 0,
    }


def compare_kpis(current: pd.DataFrame, previous: pd.DataFrame) -> pd.DataFrame:
    """Side-by-side KPI table with absolute and percentage change.

    For profit margin the change is reported in percentage points, which is
    the standard way to compare two ratios.
    """
    cur, prev = calculate_kpis(current), calculate_kpis(previous)
    rows = []
    for key in ("revenue", "orders", "profit", "aov", "units", "margin", "customers"):
        if key == "margin":
            change = cur[key] - prev[key] if prev["revenue"] else None
        else:
            change = pct_change(cur[key], prev[key])
        rows.append(
            {
                "key": key,
                "metric": KPI_DEFINITIONS.get(key, ("Active customers", ""))[0],
                "current": cur[key],
                "previous": prev[key],
                "change": change,
                "unit": "pp" if key == "margin" else "%",
            }
        )
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Time series
# --------------------------------------------------------------------------- #
def revenue_over_time(df: pd.DataFrame, granularity: str = "Monthly") -> pd.DataFrame:
    """Revenue, profit and orders per period, with growth vs previous period."""
    freq = FREQ_ALIASES[granularity]
    if df.empty:
        return pd.DataFrame(columns=["Period", "Revenue", "Profit", "Orders", "Units", "Growth"])
    out = (
        df.set_index("Order_Date")
        .resample(freq, label="left", closed="left")
        .agg({"Revenue": "sum", "Profit": "sum", "Order_ID": "nunique", "Quantity": "sum"})
        .rename(columns={"Order_ID": "Orders", "Quantity": "Units"})
        .reset_index()
        .rename(columns={"Order_Date": "Period"})
    )
    out["Margin"] = np.where(out["Revenue"] != 0, out["Profit"] / out["Revenue"] * 100, 0.0)
    prev = out["Revenue"].shift(1)
    out["Growth"] = np.where(prev > 0, (out["Revenue"] - prev) / prev * 100, np.nan)
    return out


def monthly_performance(df: pd.DataFrame) -> pd.DataFrame:
    """Backwards-compatible monthly table used by the static report."""
    out = revenue_over_time(df, "Monthly")
    out["Year_Month"] = out["Period"].dt.strftime("%Y-%m")
    return out[["Year_Month", "Revenue", "Profit"]]


def yearly_comparison(df: pd.DataFrame) -> pd.DataFrame:
    """Monthly revenue per year in long format (Year, Month_Num, Month, Revenue)."""
    if df.empty:
        return pd.DataFrame(columns=["Year", "Month_Num", "Month", "Revenue"])
    out = (
        df.assign(Year=df["Order_Date"].dt.year.astype(str), Month_Num=df["Order_Date"].dt.month)
        .groupby(["Year", "Month_Num"], as_index=False)["Revenue"]
        .sum()
    )
    out["Month"] = pd.to_datetime(out["Month_Num"], format="%m").dt.strftime("%b")
    return out.sort_values(["Year", "Month_Num"])


def yearly_summary(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["Year", "Revenue", "Profit", "Orders", "Margin", "Growth"])
    out = (
        df.assign(Year=df["Order_Date"].dt.year.astype(str))
        .groupby("Year", as_index=False)
        .agg(Revenue=("Revenue", "sum"), Profit=("Profit", "sum"), Orders=("Order_ID", "nunique"))
    )
    out["Margin"] = out["Profit"] / out["Revenue"].replace(0, np.nan) * 100
    prev = out["Revenue"].shift(1)
    out["Growth"] = (out["Revenue"] - prev) / prev.replace(0, np.nan) * 100
    return out


def quarterly_summary(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["Quarter", "Revenue", "Profit", "Orders", "Margin", "QoQ growth"])
    out = (
        df.assign(Quarter=df["Order_Date"].dt.to_period("Q").astype(str))
        .groupby("Quarter", as_index=False)
        .agg(Revenue=("Revenue", "sum"), Profit=("Profit", "sum"), Orders=("Order_ID", "nunique"))
    )
    out["Margin"] = out["Profit"] / out["Revenue"].replace(0, np.nan) * 100
    prev = out["Revenue"].shift(1)
    out["QoQ growth"] = (out["Revenue"] - prev) / prev.replace(0, np.nan) * 100
    return out


def weekday_month_heatmap(df: pd.DataFrame) -> pd.DataFrame:
    """Average daily revenue by weekday (rows) and month (columns)."""
    if df.empty:
        return pd.DataFrame()
    daily = df.groupby(df["Order_Date"].dt.normalize())["Revenue"].sum().reset_index()
    daily["Weekday"] = daily["Order_Date"].dt.day_name().str[:3]
    daily["Month"] = daily["Order_Date"].dt.strftime("%b")
    pivot = daily.pivot_table(index="Weekday", columns="Month", values="Revenue", aggfunc="mean")
    weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    months = pd.date_range("2000-01-01", periods=12, freq="MS").strftime("%b")
    return pivot.reindex(index=[w for w in weekdays if w in pivot.index],
                         columns=[m for m in months if m in pivot.columns])


# --------------------------------------------------------------------------- #
# Dimension breakdowns
# --------------------------------------------------------------------------- #
def performance_by(df: pd.DataFrame, dims: str | list[str]) -> pd.DataFrame:
    """Generic group-by with revenue, profit, units, orders, margin and share."""
    dims = [dims] if isinstance(dims, str) else list(dims)
    cols = dims + ["Revenue", "Profit", "Units", "Orders", "Customers", "Margin", "Share", "AOV"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    out = df.groupby(dims, as_index=False, observed=True).agg(
        Revenue=("Revenue", "sum"),
        Profit=("Profit", "sum"),
        Units=("Quantity", "sum"),
        Orders=("Order_ID", "nunique"),
        Customers=("Customer_ID", "nunique"),
    )
    total = out["Revenue"].sum()
    out["Margin"] = out["Profit"] / out["Revenue"].replace(0, np.nan) * 100
    out["Share"] = out["Revenue"] / total * 100 if total else 0.0
    out["AOV"] = out["Revenue"] / out["Orders"].replace(0, np.nan)
    return out.sort_values("Revenue", ascending=False).reset_index(drop=True)[cols]


def category_performance(df: pd.DataFrame) -> pd.DataFrame:
    return performance_by(df, "Category")


def regional_performance(df: pd.DataFrame) -> pd.DataFrame:
    return performance_by(df, "Region")


def segment_performance(df: pd.DataFrame) -> pd.DataFrame:
    return performance_by(df, "Segment")


def product_performance(df: pd.DataFrame) -> pd.DataFrame:
    return performance_by(df, ["Product_Name", "Category"])


def top_products(df: pd.DataFrame, n: int = 10, metric: str = "Revenue",
                 ascending: bool = False) -> pd.DataFrame:
    return product_performance(df).sort_values(metric, ascending=ascending).head(n)


def growth_by(current: pd.DataFrame, previous: pd.DataFrame, dim: str) -> pd.DataFrame:
    """Revenue per dimension value in two periods, with the change between them."""
    cur = current.groupby(dim)["Revenue"].sum().rename("Current")
    prev = previous.groupby(dim)["Revenue"].sum().rename("Previous")
    out = pd.concat([cur, prev], axis=1).fillna(0.0).reset_index()
    out["Change"] = out["Current"] - out["Previous"]
    out["Growth"] = [pct_change(c, p) for c, p in zip(out["Current"], out["Previous"])]
    out["Growth"] = out["Growth"].astype(float)
    return out.sort_values("Change", ascending=False).reset_index(drop=True)


def pareto_analysis(df: pd.DataFrame, dim: str = "Product_Name") -> pd.DataFrame:
    """Items sorted by revenue with cumulative share (for an 80/20 chart)."""
    if df.empty:
        return pd.DataFrame(columns=[dim, "Revenue", "Cumulative share"])
    out = df.groupby(dim, as_index=False)["Revenue"].sum().sort_values("Revenue", ascending=False)
    total = out["Revenue"].sum()
    out["Cumulative share"] = out["Revenue"].cumsum() / total * 100 if total else 0.0
    return out.reset_index(drop=True)


def discount_impact(df: pd.DataFrame) -> pd.DataFrame:
    """Margin and volume per discount level."""
    if df.empty:
        return pd.DataFrame(columns=["Discount", "Revenue", "Profit", "Lines", "Margin"])
    out = df.groupby("Discount", as_index=False).agg(
        Revenue=("Revenue", "sum"), Profit=("Profit", "sum"), Lines=("Transaction_ID", "count")
    )
    out["Margin"] = out["Profit"] / out["Revenue"].replace(0, np.nan) * 100
    out["Discount"] = (out["Discount"] * 100).round().astype(int).astype(str) + "%"
    return out


# --------------------------------------------------------------------------- #
# Customers
# --------------------------------------------------------------------------- #
def customer_summary(df: pd.DataFrame, as_of: date | None = None) -> pd.DataFrame:
    """One row per customer: lifetime revenue, orders, AOV and recency."""
    cols = ["Customer_ID", "Customer_Name", "Segment", "Region", "City", "Revenue", "Profit",
            "Orders", "AOV", "First order", "Last order", "Days since last order"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    out = df.groupby(["Customer_ID", "Customer_Name", "Segment", "Region", "City"], as_index=False).agg(
        Revenue=("Revenue", "sum"),
        Profit=("Profit", "sum"),
        Orders=("Order_ID", "nunique"),
        **{"First order": ("Order_Date", "min"), "Last order": ("Order_Date", "max")},
    )
    out["AOV"] = out["Revenue"] / out["Orders"]
    ref = pd.Timestamp(as_of) if as_of else df["Order_Date"].max()
    out["Days since last order"] = (ref.normalize() - out["Last order"].dt.normalize()).dt.days
    return out.sort_values("Revenue", ascending=False).reset_index(drop=True)[cols]


def new_vs_returning(df_filtered: pd.DataFrame, df_all: pd.DataFrame) -> pd.DataFrame:
    """Monthly count of new vs returning customers.

    A customer is "new" in the month of their first-ever order (using the full
    history in ``df_all``) and "returning" in every later month they buy.
    """
    if df_filtered.empty:
        return pd.DataFrame(columns=["Month", "Customer type", "Customers", "Revenue"])
    first = df_all.groupby("Customer_ID")["Order_Date"].min().dt.to_period("M").rename("First_Month")
    d = df_filtered.assign(Month=df_filtered["Order_Date"].dt.to_period("M")).join(first, on="Customer_ID")
    d["Customer type"] = np.where(d["Month"] == d["First_Month"], "New", "Returning")
    out = d.groupby(["Month", "Customer type"], as_index=False).agg(
        Customers=("Customer_ID", "nunique"), Revenue=("Revenue", "sum")
    )
    out["Month"] = out["Month"].dt.to_timestamp()
    return out


def repeat_rate(df: pd.DataFrame) -> float:
    """Share of customers with more than one order (%)."""
    if df.empty:
        return 0.0
    orders = df.groupby("Customer_ID")["Order_ID"].nunique()
    return safe_divide((orders > 1).sum(), orders.size) * 100


# --------------------------------------------------------------------------- #
# Insights engine
# --------------------------------------------------------------------------- #
@dataclass
class Insight:
    kind: str  # "positive", "negative", "info"
    title: str
    detail: str
    section: str = "Highlights"


def _money(value: float) -> str:
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1_000_000:
        return f"{sign}${value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"{sign}${value / 1_000:.1f}K"
    return f"{sign}${value:,.0f}"


def generate_insights(current: pd.DataFrame, previous: pd.DataFrame) -> list[Insight]:
    """Rule-based business insights comparing two periods.

    Each rule is simple and explainable: it looks at a single aggregation and
    writes a sentence when a threshold is crossed.
    """
    insights: list[Insight] = []
    if current.empty:
        return insights

    cur, prev = calculate_kpis(current), calculate_kpis(previous)
    has_prev = prev["revenue"] > 0

    # 1. Overall revenue and profit direction
    if has_prev:
        g = pct_change(cur["revenue"], prev["revenue"])
        kind = "positive" if g >= 0 else "negative"
        insights.append(Insight(
            kind, f"Revenue {'grew' if g >= 0 else 'fell'} {abs(g):.1f}% vs the previous period",
            f"{_money(cur['revenue'])} this period compared with {_money(prev['revenue'])}.",
        ))
        margin_delta = cur["margin"] - prev["margin"]
        if abs(margin_delta) >= 0.5:
            insights.append(Insight(
                "positive" if margin_delta > 0 else "negative",
                f"Profit margin {'improved' if margin_delta > 0 else 'declined'} by "
                f"{abs(margin_delta):.1f} percentage points",
                f"Margin moved from {prev['margin']:.1f}% to {cur['margin']:.1f}%.",
            ))
        aov_g = pct_change(cur["aov"], prev["aov"])
        if aov_g is not None and abs(aov_g) >= 3:
            insights.append(Insight(
                "positive" if aov_g > 0 else "negative",
                f"Average order value {'increased' if aov_g > 0 else 'decreased'} {abs(aov_g):.1f}%",
                f"Customers now spend {_money(cur['aov'])} per order on average.",
            ))

    # 2. Concentration: best category / product / region
    cat = category_performance(current)
    if not cat.empty:
        top = cat.iloc[0]
        insights.append(Insight(
            "info", f"{top['Category']} is the largest category",
            f"It generates {top['Share']:.1f}% of revenue ({_money(top['Revenue'])}) "
            f"at a {top['Margin']:.1f}% margin.",
        ))
        best_margin = cat.sort_values("Margin", ascending=False).iloc[0]
        if best_margin["Category"] != top["Category"]:
            insights.append(Insight(
                "positive", f"{best_margin['Category']} has the highest margin",
                f"{best_margin['Margin']:.1f}% margin on {_money(best_margin['Revenue'])} of revenue. "
                "Growing this category raises overall profitability.",
                "Opportunities",
            ))

    prod = product_performance(current)
    if len(prod) >= 3:
        p = prod.iloc[0]
        insights.append(Insight(
            "info", f"{p['Product_Name']} is the top product",
            f"{_money(p['Revenue'])} revenue from {int(p['Units']):,} units "
            f"({p['Share']:.1f}% of total).",
        ))
        pareto = pareto_analysis(current)
        n80 = int((pareto["Cumulative share"] < 80).sum()) + 1
        insights.append(Insight(
            "info", f"{n80} of {len(pareto)} products make up 80% of revenue",
            "Stock availability and pricing for these products have the biggest effect on results.",
        ))
    if not prod.empty:
        losers = prod[prod["Profit"] < 0]
        for _, row in losers.head(3).iterrows():
            insights.append(Insight(
                "negative", f"{row['Product_Name']} is losing money",
                f"Profit of {_money(row['Profit'])} on {_money(row['Revenue'])} revenue "
                f"({row['Margin']:.1f}% margin). Review pricing, cost or discounts.",
                "Risks",
            ))
        low_margin = prod[(prod["Profit"] >= 0) & (prod["Margin"] < 10)]
        if not low_margin.empty:
            names = ", ".join(low_margin["Product_Name"].head(4))
            insights.append(Insight(
                "negative", f"{len(low_margin)} product(s) earn under 10% margin",
                f"{names}.", "Risks",
            ))

    reg = regional_performance(current)
    if len(reg) >= 2:
        insights.append(Insight(
            "info", f"{reg.iloc[0]['Region']} leads regional sales",
            f"{reg.iloc[0]['Share']:.1f}% of revenue. {reg.iloc[-1]['Region']} is the smallest "
            f"region at {reg.iloc[-1]['Share']:.1f}%.",
        ))

    # 3. Movers vs the previous period
    if has_prev:
        for dim, label in (("Region", "region"), ("Product_Name", "product"), ("Category", "category")):
            g = growth_by(current, previous, dim)
            g = g[g["Previous"] > 0]
            if g.empty:
                continue
            worst = g.sort_values("Growth").iloc[0]
            if worst["Growth"] <= -10:
                insights.append(Insight(
                    "negative", f"{worst[dim]} {label} revenue dropped {abs(worst['Growth']):.1f}%",
                    f"Down from {_money(worst['Previous'])} to {_money(worst['Current'])}. "
                    "Investigate demand, pricing and sales coverage.",
                    "Risks",
                ))
            best = g.sort_values("Growth", ascending=False).iloc[0]
            if best["Growth"] >= 10:
                insights.append(Insight(
                    "positive", f"{best[dim]} {label} revenue grew {best['Growth']:.1f}%",
                    f"Up from {_money(best['Previous'])} to {_money(best['Current'])}.",
                    "Opportunities",
                ))

    # 4. Discounts
    disc = current.assign(Band=np.where(current["Discount"] >= 0.2, "high", "normal"))
    high = disc[disc["Band"] == "high"]
    if len(high) > 0:
        high_margin = safe_divide(high["Profit"].sum(), high["Revenue"].sum()) * 100
        normal = disc[disc["Band"] == "normal"]
        normal_margin = safe_divide(normal["Profit"].sum(), normal["Revenue"].sum()) * 100
        if normal_margin - high_margin > 5:
            insights.append(Insight(
                "negative", "Discounts of 20% or more erode profit",
                f"Orders with 20%+ discount earn {high_margin:.1f}% margin vs "
                f"{normal_margin:.1f}% for the rest. Consider capping discounts.",
                "Recommendations",
            ))

    # 5. Customers
    customers = customer_summary(current)
    if len(customers) >= 10:
        top_n = max(1, int(round(len(customers) * 0.2)))
        share = safe_divide(customers["Revenue"].head(top_n).sum(), customers["Revenue"].sum()) * 100
        insights.append(Insight(
            "info", f"Top 20% of customers drive {share:.1f}% of revenue",
            f"{top_n} key accounts. A loyalty or account-management programme protects this revenue.",
            "Recommendations",
        ))
        rr = repeat_rate(current)
        insights.append(Insight(
            "positive" if rr >= 50 else "negative",
            f"{rr:.1f}% of customers placed more than one order",
            "Repeat purchases lower acquisition cost. Follow-up campaigns can lift this rate.",
            "Recommendations",
        ))

    # 6. Seasonality / best month
    monthly = revenue_over_time(current, "Monthly")
    if len(monthly) >= 3:
        best_m = monthly.loc[monthly["Revenue"].idxmax()]
        worst_m = monthly.loc[monthly["Revenue"].idxmin()]
        insights.append(Insight(
            "info", f"Best month: {best_m['Period']:%B %Y}",
            f"{_money(best_m['Revenue'])} revenue. Weakest month was {worst_m['Period']:%B %Y} "
            f"with {_money(worst_m['Revenue'])}. Plan inventory and campaigns around this pattern.",
        ))
    return insights


def underperformers(current: pd.DataFrame, previous: pd.DataFrame, dim: str,
                    margin_threshold: float = 10.0) -> pd.DataFrame:
    """Items with declining revenue or a margin below the threshold."""
    perf = performance_by(current, dim)[[dim, "Revenue", "Profit", "Margin", "Share"]]
    growth = growth_by(current, previous, dim)[[dim, "Previous", "Growth"]]
    out = perf.merge(growth, on=dim, how="left")
    reasons = []
    for _, r in out.iterrows():
        why = []
        if pd.notna(r["Growth"]) and r["Growth"] < 0:
            why.append(f"revenue down {abs(r['Growth']):.1f}%")
        if pd.notna(r["Margin"]) and r["Margin"] < margin_threshold:
            why.append(f"margin {r['Margin']:.1f}%")
        reasons.append(", ".join(why))
    out["Issue"] = reasons
    out = out[out["Issue"] != ""]
    return out.sort_values(["Growth", "Margin"], na_position="last").reset_index(drop=True)
