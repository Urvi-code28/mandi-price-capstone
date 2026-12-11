from __future__ import annotations

import logging
from datetime import datetime, timedelta
from pathlib import Path

import duckdb
from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path("/opt/airflow/project")
DUCKDB_PATH = PROJECT_ROOT / "data" / "mandi_warehouse.duckdb"
MIN_EXPECTED_ROWS = 100


def failure_notification(context: dict) -> None:
    dag_id = context["dag"].dag_id
    task_id = context["task_instance"].task_id
    interval_start = context.get("data_interval_start")
    exc = context.get("exception")
    logger.error(
        "[ALERT - PIPELINE FAILURE] DAG=%s | Task=%s | DataInterval=%s | Error=%s",
        dag_id,
        task_id,
        interval_start,
        exc,
    )


def check_row_volume(**context) -> int:
    if not DUCKDB_PATH.exists():
        raise FileNotFoundError(f"DuckDB database not found at {DUCKDB_PATH}")

    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    row_count = con.execute("SELECT COUNT(*) FROM main.stg_mandi_prices").fetchone()[0]
    con.close()

    logger.info("Volume check passed: main.stg_mandi_prices has %d rows.", row_count)
    if row_count < MIN_EXPECTED_ROWS:
        raise ValueError(
            f"Volume check failed: expected at least {MIN_EXPECTED_ROWS} rows, found {row_count}."
        )
    return row_count


def send_pipeline_alert(**context) -> None:
    ti = context["ti"]
    row_count = ti.xcom_pull(task_ids="volume_check")
    interval_start = context["data_interval_start"].strftime("%Y-%m-%d")
    logger.info(
        "[PIPELINE ALERT / SUMMARY] Mandi price pipeline succeeded for data_interval=%s with %s validated rows.",
        interval_start,
        row_count,
    )


default_args = {
    "owner": "urvi-mhatre",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
    "execution_timeout": timedelta(minutes=15),
    "on_failure_callback": failure_notification,
}

with DAG(
    dag_id="mandi_price_daily_pipeline",
    description="Orchestrated Agmarknet mandi price ingestion, DuckDB load, dbt build, volume check, and alert",
    default_args=default_args,
    start_date=datetime(2026, 12, 1),
    schedule="@daily",
    catchup=True,
    max_active_runs=1,
    tags=["capstone", "mandi", "dbt", "duckdb"],
) as dag:

    ingest_task = BashOperator(
        task_id="ingest_mandi_prices",
        bash_command=(
            "cd /opt/airflow/project && "
            "python src/ingest_mandi.py "
            "--run-date {{ data_interval_start.strftime('%Y-%m-%d') }} "
            "--page-size 500"
        ),
    )

    load_task = BashOperator(
        task_id="load_to_duckdb",
        bash_command="cd /opt/airflow/project && python src/load_duckdb.py",
    )

    dbt_build_task = BashOperator(
        task_id="dbt_build",
        bash_command="cd /opt/airflow/project/dbt_project && dbt build --profiles-dir .",
    )

    volume_check_task = PythonOperator(
        task_id="volume_check",
        python_callable=check_row_volume,
    )

    alert_task = PythonOperator(
        task_id="send_alert",
        python_callable=send_pipeline_alert,
    )

    ingest_task >> load_task >> dbt_build_task >> volume_check_task >> alert_task
