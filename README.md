# Indian Agricultural Mandi Price Data Engineering Pipeline

## 1. Analytical Question & Result

* **Question:** Which wholesale agricultural commodities and vegetables show the highest average modal prices and sharpest price dispersion across Indian mandis (APMCs), and how do weekly prices shift across reporting intervals?
* **Key Result (4,430 Records):** Apple (Rs 17,652.50/quintal), Sesamum/Til (Rs 14,453.48/quintal), Ground Nut Seed (Rs 13,984.78/quintal), Garlic (Rs 13,279.30/quintal), and Coriander Seed (Rs 11,529.64/quintal) recorded the highest average modal rates, while Ground Nut Seed showed the widest inter-market spread (Rs 1,36,800/quintal).

![Mandi Price Dashboard](docs/mandi_price_dashboard.png)

## 2. Architecture Overview

data.gov.in API / Agmarknet Snapshot -> src/ingest_mandi.py (paginated limit/offset + exponential backoff + atomic daily JSON) -> src/load_duckdb.py (raw.mandi_prices in DuckDB) -> dbt_project/ (stg_mandi_prices, mart_commodity_weekly_prices, 10 dbt tests) -> docs/mandi_price_dashboard.png & docs/weekly_mandi_summary.csv, orchestrated by airflow/dags/mandi_price_dag.py.

## 3. How to Run It

    python -m venv venv
    .\venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python src\ingest_mandi.py --run-date 2026-12-11 --page-size 500 --seed-dir D:\india-mandi-star-warehouse\data\raw
    python src\load_duckdb.py
    cd dbt_project; dbt build --profiles-dir .; cd ..
    python src\build_dashboard.py

To run Airflow via Docker: cd airflow && docker compose up -d

## 4. Data Quality Tests (dbt)

* All 12 dbt build steps pass (2 models + 10 tests, ERROR=0): unique and not_null checks on price_record_id and weekly_price_id, not_null checks on commodity_name, market_name, arrival_date, and modal_price, plus a custom singular SQL test (tests/assert_no_bad_price_rows.sql) verifying modal_price > 0 and min_price <= max_price.

## 5. Checkable Monthly Cost Estimate (INR)

* **Assumed Usage (Monthly):** ~4,500 rows/day x 30 days = 135,000 rows/month (~45 MB/month raw JSON + ~30 MB DuckDB warehouse = ~0.075 GB storage); 1 daily Airflow + dbt batch run taking ~2 minutes/day (~1 compute hour/month).
* **Assumed Unit Prices (AWS ap-south-1 Mumbai, 1 USD = Rs 85):**
  * Local / Open-Source Stack (DuckDB + dbt Core + Docker Airflow on existing PC): Rs 0 compute, Rs 0 storage.
  * Cloud VM Option (AWS EC2 t4g.small on-demand at .0184/hr = Rs 1.56/hr; gp3 EBS storage at .0912/GB-month = Rs 7.75/GB-month; S3 Standard storage at .025/GB-month = Rs 2.13/GB-month).
* **Arithmetic:**
  * **Current Local Setup:** Rs 0 + Rs 0 = **Rs 0 / month**.
  * **Always-On Cloud VM (24x7):** (730 hrs x Rs 1.56/hr = Rs 1,138.80) + (20 GB EBS x Rs 7.75 = Rs 155.00) + (1 GB S3 x Rs 2.13 = Rs 2.13) = **Rs 1,295.93 / month**.
  * **Scheduled Serverless / Spot Run (1 hr/month compute):** (1 hr x Rs 1.56/hr = Rs 1.56) + (1 GB S3 x Rs 2.13 = Rs 2.13) = **Rs 3.69 / month**.

## 6. What I Would Do Next

* Add automated daily historical backfills across 30+ days of live data.gov.in snapshots to populate multi-week LAG() trends for every vegetable commodity.
* Connect docs/weekly_mandi_summary.csv or DuckDB directly to an interactive Metabase or Looker Studio filter dashboard by state and APMC market.
* Add Slack/email webhook alerts to the Airflow on_failure_callback and volume_check tasks.
