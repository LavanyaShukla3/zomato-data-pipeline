"""Load staged CSVs and build the non-AI dbt project when triggered manually."""

from datetime import datetime, timezone
from pathlib import Path
from shlex import join

from airflow import DAG
from airflow.providers.common.sql.operators.sql import SQLExecuteQueryOperator
from airflow.providers.standard.operators.bash import BashOperator

project_root = Path(__file__).resolve().parents[2]
dbt_executable = project_root / ".venv-1" / "bin" / "dbt"
dbt_project = project_root / "zomato"
dbt_profiles = Path.home() / ".dbt"

files = {
    "restaurant": "restaurant.csv.gz",
    "users": "users.csv.gz",
    "food": "food.csv.gz",
    "menu": "menu.csv.gz",
    "orders": "orders.csv.gz",
    "order_items": "order_items.csv.gz",
    "reviews": "reviews.csv.gz",
}

copy_raw = [
    "USE WAREHOUSE ZOMATO_WH",
    *[
        f"COPY INTO ZOMATO_DB.RAW.{table} "
        "FROM @ZOMATO_DB.RAW.ZOMATO_STAGE "
        f"FILES = ('{filename}') "
        "FILE_FORMAT = (FORMAT_NAME = 'ZOMATO_DB.RAW.ZOMATO_CSV_FORMAT') "
        "ON_ERROR = 'ABORT_STATEMENT'"
        for table, filename in files.items()
    ],
]

with DAG(
    dag_id="zomato_batch",
    start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    tags=["zomato", "dbt", "snowflake"],
    doc_md=__doc__,
) as dag:
    reload_raw = SQLExecuteQueryOperator(
        task_id="reload_raw",
        conn_id="snowflake_default",
        sql=copy_raw,
        autocommit=True,
    )

    dbt_build_core = BashOperator(
        task_id="dbt_build_core",
        bash_command=join(
            [
                str(dbt_executable),
                "build",
                "--project-dir",
                str(dbt_project),
                "--profiles-dir",
                str(dbt_profiles),
                "--exclude",
                "tag:ai",
            ]
        ),
    )

    reload_raw >> dbt_build_core
