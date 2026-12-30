# Local Airflow without Docker

This learning setup runs Airflow on your Mac using SQLite, separate from the
existing dbt environment. The `zomato_batch` DAG is manual: it does not start
on a schedule. It loads the seven existing staged CSV files into RAW tables,
then runs `dbt build` for non-AI models, including configured tests. It does
not upload CSVs or run AI enrichment.

The DAG uses `ZOMATO_DB.RAW.ZOMATO_STAGE` and the existing file format
`ZOMATO_DB.RAW.ZOMATO_CSV_FORMAT` (including `ESCAPE_UNENCLOSED_FIELD=NONE`).
The files must already exist in the stage. Snowflake normally skips files
already recorded as loaded; this is not a full refresh or an upload mechanism.
COPY statements commit separately; if one fails, earlier loads may have
succeeded, and dbt will not run. Review the task logs before retrying.

The DAG assumes dbt is installed in the project's `.venv-1` and uses the
existing `~/.dbt/profiles.yml`. A dbt build writes models to Snowflake and
consumes Snowflake credits; incremental models use their configured logic.
Running `dbt build` from the terminal first is useful for diagnosing dbt
failures, but is not required for starting Airflow.

## Install

Run these commands in the VS Code terminal. Use Python 3.12, the version
already used by the dbt environment. The second command creates a new,
separate Airflow virtual environment; it does not replace `.venv-1`.

```bash
cd /Users/lavanya/Downloads/Projects/ZOMATO-DATA-PIPELINE
.venv-1/bin/python -m venv .venv-airflow
source .venv-airflow/bin/activate
export AIRFLOW_HOME="$PWD/airflow"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
python -m pip install "apache-airflow==3.0.3" \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.0.3/constraints-3.12.txt"
python -m pip install "apache-airflow==3.0.3" "apache-airflow-providers-snowflake" \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.0.3/constraints-3.12.txt"
```

The first install downloads packages from the internet. This setup is for
local learning, not production. Do not copy passwords or `.env` files into
DAG code or Git.

## Start, connect, and run

Each time you open a new terminal, set the environment again:

```bash
cd /Users/lavanya/Downloads/Projects/ZOMATO-DATA-PIPELINE
source .venv-airflow/bin/activate
export AIRFLOW_HOME="$PWD/airflow"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
airflow standalone
```

Keep the terminal open. Open http://localhost:8080 and log in with the details
shown by Airflow. Under Admin > Connections, create a Snowflake connection
named `snowflake_default` with your Snowflake login, password, schema `RAW`,
account identifier, database `ZOMATO_DB`, warehouse `ZOMATO_WH`, and role
`DBT_ROLE`. This is separate from the dbt profile; use your current password
and never share it. The role needs permission to use the warehouse, database,
schema, file format, and stage, and to insert into the RAW tables.

Find `zomato_batch` and confirm its schedule is manual; pause any old scheduled
version while the updated DAG loads. Trigger it manually. You can inspect task
logs in the Airflow UI. To stop Airflow, press Control+C in its terminal.

If the DAG is missing, check for import errors:

```bash
airflow dags list-import-errors
```

Never share Snowflake credentials, Airflow login details, or the contents of
`~/.dbt/profiles.yml` when sharing logs.
