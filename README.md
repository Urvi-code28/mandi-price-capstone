# Indian Agricultural Mandi Price Data Engineering Pipeline

An end-to-end, idempotent batch data engineering pipeline that ingests Indian wholesale agricultural market (Agmarknet) prices from data.gov.in, loads raw snapshots into DuckDB, transforms and tests daily/weekly price models in dbt, orchestrates runs via Apache Airflow, and outputs executive pricing visuals.

## 1. Architecture Overview

data.gov.in API / Agmarknet Snapshot -> src/ingest_mandi.py -> data/raw/mandi_prices_YYYY-MM-DD.json -> src/load_duckdb.py -> data/mandi_warehouse.duckdb -> dbt_project/ (stg_mandi_prices, mart_commodity_weekly_prices, 10 dbt tests) -> docs/mandi_price_dashboard.png & docs/weekly_mandi_summary.csv, orchestrated by airflow/dags/mandi_price_dag.py.

## 2. Quickstart

    python -m venv venv
    .\venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python src\ingest_mandi.py --run-date 2026-12-11 --page-size 500 --seed-dir D:\india-mandi-star-warehouse\data\raw
    python src\load_duckdb.py
    cd dbt_project; dbt build --profiles-dir .; cd ..
    python src\build_dashboard.py

## 3. Key Insights (4,430 Records)

* Top Average Wholesale Prices (Rs/Quintal): Apple (Rs 17,652.50), Sesamum/Til (Rs 14,453.48), Ground Nut Seed (Rs 13,984.78), Garlic (Rs 13,279.30), and Coriander Seed (Rs 11,529.64).
* Largest Inter-Market Spreads: Ground Nut Seed (Rs 1,36,800) and Coriander Seed (Rs 25,000) show sharp price dispersion across Indian APMCs.

## 4. Estimated Monthly Cloud Cost (INR)

| Deployment Tier | Stack | Estimated Monthly Cost |
| :--- | :--- | :--- |
| Local / Open-Source (Current) | DuckDB + dbt Core + Docker Airflow on local PC | Rs 0 / month |
| Lightweight Cloud VM | AWS EC2 t4g.small + 20 GB EBS + S3 (ap-south-1) | ~Rs 1,150 - Rs 1,450 / month |
| Managed Cloud Stack | Managed Airflow + BigQuery / Snowflake + Cloud Storage | ~Rs 22,000 - Rs 30,000 / month |
