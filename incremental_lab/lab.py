"""Practice incremental loading locally with a versioned order change log."""

import sqlite3
from pathlib import Path

DATABASE = Path(__file__).with_name("practice.db")


def setup(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS source_changes (
            change_id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL,
            order_timestamp TEXT NOT NULL,
            order_status TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS target_orders (
            order_id INTEGER PRIMARY KEY,
            order_timestamp TEXT NOT NULL,
            order_status TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS pipeline_state (
            pipeline_name TEXT PRIMARY KEY,
            last_change_id INTEGER NOT NULL
        );
        INSERT OR IGNORE INTO pipeline_state VALUES ('orders', 0);
        """
    )


def add_change(
    connection: sqlite3.Connection,
    change_id: int,
    order_id: int,
    order_timestamp: str,
    order_status: str,
) -> None:
    with connection:
        latest = connection.execute(
            "SELECT COALESCE(MAX(change_id), 0) FROM source_changes"
        ).fetchone()[0]
        if change_id <= latest:
            raise ValueError("New change_id must be greater than all existing change IDs")
        connection.execute(
            "INSERT INTO source_changes VALUES (?, ?, ?, ?)",
            (change_id, order_id, order_timestamp, order_status),
        )


def run_batch(connection: sqlite3.Connection) -> int:
    """Apply unseen changes and update the watermark in the same transaction."""
    with connection:
        watermark = connection.execute(
            "SELECT last_change_id FROM pipeline_state WHERE pipeline_name = 'orders'"
        ).fetchone()[0]
        changes = connection.execute(
            """
            SELECT change_id, order_id, order_timestamp, order_status
            FROM source_changes
            WHERE change_id > ?
            ORDER BY change_id
            """,
            (watermark,),
        ).fetchall()
        for change_id, order_id, timestamp, status in changes:
            connection.execute(
                """
                INSERT INTO target_orders (order_id, order_timestamp, order_status)
                VALUES (?, ?, ?)
                ON CONFLICT(order_id) DO UPDATE SET
                    order_timestamp = excluded.order_timestamp,
                    order_status = excluded.order_status
                """,
                (order_id, timestamp, status),
            )
        if changes:
            connection.execute(
                "UPDATE pipeline_state SET last_change_id = ? WHERE pipeline_name = 'orders'",
                (changes[-1][0],),
            )
    return len(changes)


def show_state(connection: sqlite3.Connection) -> None:
    watermark = connection.execute(
        "SELECT last_change_id FROM pipeline_state WHERE pipeline_name = 'orders'"
    ).fetchone()[0]
    print(f"Watermark: {watermark}")
    for row in connection.execute(
        "SELECT order_id, order_timestamp, order_status FROM target_orders ORDER BY order_id"
    ):
        print(row)


def main() -> None:
    with sqlite3.connect(DATABASE) as connection:
        setup(connection)
        if connection.execute("SELECT COUNT(*) FROM source_changes").fetchone()[0]:
            raise SystemExit(
                f"Practice database already has data: {DATABASE}\n"
                "This demo will not overwrite it. Use a fresh copy to run it again."
            )

        add_change(connection, 1, 101, "2025-01-01 10:00:00", "Processing")
        add_change(connection, 2, 102, "2025-01-01 11:00:00", "Delivered")
        print("Batch 1:", run_batch(connection), "changes processed")
        show_state(connection)

        add_change(connection, 3, 101, "2025-01-01 10:00:00", "Delivered")
        add_change(connection, 4, 103, "2025-01-01 09:00:00", "Processing")
        print("\nBatch 2 (update and late-arriving order):", run_batch(connection), "changes processed")
        show_state(connection)

        print("\nRerun unchanged batch:", run_batch(connection), "changes processed")
        show_state(connection)


if __name__ == "__main__":
    main()
