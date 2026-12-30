import sqlite3
import unittest

from lab import add_change, run_batch, setup


class IncrementalLabTests(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(":memory:")
        setup(self.connection)
        self.addCleanup(self.connection.close)

    def rows(self):
        return self.connection.execute(
            "SELECT order_id, order_timestamp, order_status FROM target_orders ORDER BY order_id"
        ).fetchall()

    def test_new_update_late_and_repeat(self):
        add_change(self.connection, 1, 101, "2025-01-01 10:00:00", "Processing")
        add_change(self.connection, 2, 102, "2025-01-01 11:00:00", "Delivered")
        self.assertEqual(run_batch(self.connection), 2)
        add_change(self.connection, 3, 101, "2025-01-01 10:00:00", "Delivered")
        add_change(self.connection, 4, 103, "2025-01-01 09:00:00", "Processing")
        self.assertEqual(run_batch(self.connection), 2)
        expected = [
            (101, "2025-01-01 10:00:00", "Delivered"),
            (102, "2025-01-01 11:00:00", "Delivered"),
            (103, "2025-01-01 09:00:00", "Processing"),
        ]
        self.assertEqual(self.rows(), expected)
        self.assertEqual(run_batch(self.connection), 0)
        self.assertEqual(self.rows(), expected)

    def test_older_change_id_is_rejected(self):
        add_change(self.connection, 5, 101, "2025-01-01 10:00:00", "Delivered")
        with self.assertRaises(ValueError):
            add_change(self.connection, 4, 102, "2025-01-01 11:00:00", "Processing")

    def test_failed_batch_rolls_back_rows_and_watermark(self):
        add_change(self.connection, 1, 101, "2025-01-01 10:00:00", "Delivered")
        add_change(self.connection, 2, 102, "2025-01-01 11:00:00", "Delivered")
        self.connection.execute(
            """CREATE TRIGGER reject_order BEFORE INSERT ON target_orders
               WHEN NEW.order_id = 102
               BEGIN SELECT RAISE(ABORT, 'test failure'); END"""
        )
        with self.assertRaises(sqlite3.IntegrityError):
            run_batch(self.connection)
        self.assertEqual(self.rows(), [])
        watermark = self.connection.execute(
            "SELECT last_change_id FROM pipeline_state WHERE pipeline_name = 'orders'"
        ).fetchone()[0]
        self.assertEqual(watermark, 0)
        self.connection.execute("DROP TRIGGER reject_order")
        self.assertEqual(run_batch(self.connection), 2)
        self.assertEqual(len(self.rows()), 2)


if __name__ == "__main__":
    unittest.main()
