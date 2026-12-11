from pathlib import Path
import duckdb
import matplotlib.pyplot as plt
import pandas as pd

DB_PATH = Path("data/mandi_warehouse.duckdb")
DOCS_DIR = Path("docs")
DOCS_DIR.mkdir(parents=True, exist_ok=True)


def generate_dashboard() -> None:
    con = duckdb.connect(str(DB_PATH), read_only=True)

    # Top 10 commodities by average modal price (Rs/quintal) across reported markets
    top_prices_df = con.execute("""
        SELECT
            commodity_name,
            COUNT(DISTINCT market_name) AS market_count,
            ROUND(AVG(avg_weekly_modal_price), 2) AS avg_modal_price_inr,
            ROUND(MAX(weekly_max_price) - MIN(weekly_min_price), 2) AS max_price_spread_inr
        FROM main.mart_commodity_weekly_prices
        GROUP BY commodity_name
        HAVING COUNT(*) >= 1
        ORDER BY avg_modal_price_inr DESC
        LIMIT 10
    """).df()

    # Check if multi-week LAG changes exist; if single-week snapshot, rank by market price dispersion
    weekly_jump_df = con.execute("""
        SELECT
            commodity_name,
            market_name,
            state_name,
            price_week,
            avg_weekly_modal_price,
            weekly_price_change_inr,
            weekly_pct_change
        FROM main.mart_commodity_weekly_prices
        WHERE weekly_price_change_inr IS NOT NULL
        ORDER BY ABS(weekly_price_change_inr) DESC
        LIMIT 10
    """).df()

    # Export full mart summary for BI tools (Looker Studio / Metabase)
    mart_export = con.execute("SELECT * FROM main.mart_commodity_weekly_prices").df()
    mart_export.to_csv(DOCS_DIR / "weekly_mandi_summary.csv", index=False)
    con.close()

    plt.style.use("seaborn-v0_8-whitegrid")
    fig, axes = plt.subplots(1, 2, figsize=(15, 6), dpi=150)

    # Panel 1: Top 10 Commodities by Average Modal Price
    p1 = top_prices_df.sort_values("avg_modal_price_inr", ascending=True)
    axes[0].barh(p1["commodity_name"], p1["avg_modal_price_inr"], color="#1f77b4")
    axes[0].set_title("Top 10 Commodities by Avg Modal Price (₹ / Quintal)", fontsize=11, fontweight="bold")
    axes[0].set_xlabel("Average Modal Price (₹)")
    for idx, val in enumerate(p1["avg_modal_price_inr"]):
        axes[0].text(val + 50, idx, f"₹{val:,.0f}", va="center", fontsize=8)

    # Panel 2: Weekly Price Jumps (or Inter-Market Price Spread if single-week ingestion)
    if not weekly_jump_df.empty:
        p2 = weekly_jump_df.head(10).iloc[::-1]
        labels = p2["commodity_name"] + " (" + p2["market_name"] + ")"
        colors = ["#d62728" if x > 0 else "#2ca02c" for x in p2["weekly_price_change_inr"]]
        axes[1].barh(labels, p2["weekly_price_change_inr"], color=colors)
        axes[1].set_title("Largest Week-over-Week Price Jumps (₹ / Quintal)", fontsize=11, fontweight="bold")
        axes[1].set_xlabel("Weekly Change (₹)")
    else:
        p2 = top_prices_df.sort_values("max_price_spread_inr", ascending=True)
        axes[1].barh(p2["commodity_name"], p2["max_price_spread_inr"], color="#ff7f0e")
        axes[1].set_title("Inter-Market Price Spread: Max vs Min (₹ / Quintal)", fontsize=11, fontweight="bold")
        axes[1].set_xlabel("Price Spread Across Mandis (₹)")
        for idx, val in enumerate(p2["max_price_spread_inr"]):
            axes[1].text(val + 50, idx, f"₹{val:,.0f}", va="center", fontsize=8)

    plt.suptitle("Agmarknet Wholesale Mandi Price Analytics (DuckDB + dbt Mart)", fontsize=13, fontweight="bold", y=1.02)
    plt.tight_layout()
    chart_path = DOCS_DIR / "mandi_price_dashboard.png"
    plt.savefig(chart_path, bbox_inches="tight")
    plt.close()

    print("\n--- TOP COMMODITIES SUMMARY ---")
    print(top_prices_df.to_string(index=False))
    print(f"\nSaved dashboard chart to {chart_path}")
    print(f"Saved BI summary CSV to {DOCS_DIR / 'weekly_mandi_summary.csv'}")


if __name__ == "__main__":
    generate_dashboard()
