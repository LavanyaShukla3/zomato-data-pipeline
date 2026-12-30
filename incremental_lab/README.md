# Incremental loading practice

This is a local SQLite lab. It does not access Snowflake, dbt, Airflow, or your
CSV files. It simulates an append-only source change log with a reliable,
strictly increasing `change_id`; the real Zomato CSVs do not provide this.
This lab does not change or fix the main pipeline.

From the project directory, run:

```bash
.venv-1/bin/python incremental_lab/lab.py
```

The script creates `incremental_lab/practice.db` and refuses to overwrite an
existing nonempty demo. Batch 1 inserts two orders. Batch 2 updates order 101
and adds order 103, which was placed earlier but arrived as a later change.
The third run processes zero changes and leaves the target unchanged.

## What to look for

* `source_changes` is the input change log; each new change has a higher ID.
* `pipeline_state.last_change_id` is the watermark: the last applied change.
* `target_orders` contains one current row per order ID.
* `ON CONFLICT` inserts a new order or updates the existing order.
* Target updates and the watermark commit together; a failed batch rolls back.

The lab uses SQLite `ON CONFLICT`, which plays a similar role to a Snowflake
`MERGE`; it is not the same SQL syntax. Its watermark detects late orders only
because each arrival receives a new, increasing change ID. Real systems need a
reliable change sequence, CDC, or another explicitly defined change contract.
This demo does not cover deletions or a source that reuses/out-of-order IDs.

Run the isolated tests without contacting Snowflake:

```bash
.venv-1/bin/python -m unittest discover -s incremental_lab -p 'test_*.py' -v
```

They check new and updated orders, a late arrival, unchanged-input reruns,
rejected out-of-order IDs, and transaction rollback and retry.
