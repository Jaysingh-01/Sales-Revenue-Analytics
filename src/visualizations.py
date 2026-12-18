"""Dashboard visualization utilities."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


def create_dashboard(
    df_master: pd.DataFrame,
    monthly_perf: pd.DataFrame,
    category_perf: pd.DataFrame,
    regional_perf: pd.DataFrame,
    output_path: Path,
) -> Path:
    """Generate and save the executive analytics dashboard."""
    plt.style.use("seaborn-v0_8-whitegrid")
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["axes.edgecolor"] = "#cccccc"
    plt.rcParams["axes.linewidth"] = 0.8

    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    fig.suptitle(
        "Sales & Revenue Analytics Dashboard",
        fontsize=22,
        fontweight="bold",
        color="#1a1a1a",
        y=0.98,
    )

    axes[0, 0].fill_between(
        monthly_perf["Year_Month"],
        monthly_perf["Revenue"],
        color="#457b9d",
        alpha=0.3,
        label="Gross Revenue",
    )
    axes[0, 0].plot(
        monthly_perf["Year_Month"],
        monthly_perf["Revenue"],
        color="#1d3557",
        linewidth=2,
        marker="o",
    )
    axes[0, 0].plot(
        monthly_perf["Year_Month"],
        monthly_perf["Profit"],
        color="#e63946",
        linewidth=2,
        marker="s",
        label="Net Profit",
    )
    axes[0, 0].set_title(
        "Month-over-Month Revenue & Profit Trends",
        fontsize=14,
        fontweight="bold",
        pad=12,
    )
    step = max(1, len(monthly_perf) // 12)
    tick_pos = list(range(0, len(monthly_perf), step))
    axes[0, 0].set_xticks(tick_pos)
    axes[0, 0].set_xticklabels(monthly_perf["Year_Month"].iloc[tick_pos], rotation=45, ha="right")
    axes[0, 0].set_ylabel("Financial Volume ($)")
    axes[0, 0].legend(loc="upper left")

    sns.barplot(
        x="Revenue",
        y="Category",
        data=category_perf,
        ax=axes[0, 1],
        palette="Blues_r",
        hue="Category",
        legend=False,
    )
    axes[0, 1].set_title(
        "Revenue Generation by Product Category",
        fontsize=14,
        fontweight="bold",
        pad=12,
    )
    axes[0, 1].set_xlabel("Aggregated Revenue ($)")
    axes[0, 1].set_ylabel("")

    donut_colors = ["#1d3557", "#457b9d", "#a8dadc", "#f1faee"]
    axes[1, 0].pie(
        regional_perf["Revenue"],
        labels=regional_perf["Region"],
        autopct="%1.1f%%",
        startangle=140,
        colors=donut_colors,
        textprops={"color": "#222222"},
        wedgeprops={"width": 0.4, "edgecolor": "w"},
    )
    axes[1, 0].set_title(
        "Geographic Regional Market Share",
        fontsize=14,
        fontweight="bold",
        pad=12,
    )

    axes[1, 1].scatter(
        df_master["Quantity"],
        df_master["Revenue"],
        alpha=0.4,
        color="#457b9d",
        edgecolors="none",
    )
    axes[1, 1].set_title(
        "Transactional Densities: Quantity Volume vs Revenue",
        fontsize=14,
        fontweight="bold",
        pad=12,
    )
    axes[1, 1].set_xlabel("Quantity Items Sold Per Ticket")
    axes[1, 1].set_ylabel("Net Transaction Value ($)")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    plt.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return output_path
