"""Unit tests for database.py. Run from the project folder with:
    python -m unittest discover -s tests -v
Each test builds a throw-away in-memory database so nothing on disk is touched.
"""

import os
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import database as db  # noqa: E402  (import after the path tweak above)


class DatabaseTests(unittest.TestCase):
    """Checks insert, update, delete, join, aggregate and date-range behavior."""

    def setUp(self):
        """Create an empty in-memory database with one customer, device, ticket."""
        self.conn = db.connect(":memory:")
        db.create_tables(self.conn)
        self.cust = db.add_customer(self.conn, "Ana", "School", "ana@x.example")
        self.dev = db.add_device(self.conn, self.cust, "iPad", "iPadOS", "ser1")
        self.ticket = db.add_ticket(self.conn, self.dev, "Broken", "desc", "high",
                                    "2026-10-05 09:00:00")

    def tearDown(self):
        """Close the in-memory database."""
        self.conn.close()

    def test_insert_and_retrieve(self):
        """A new ticket can be read back through the three-table JOIN."""
        rows = db.find_tickets(self.conn)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["customer"], "Ana")
        self.assertEqual(rows[0]["model"], "iPad")

    def test_duplicate_email_rejected(self):
        """The UNIQUE constraint on e-mail blocks a second identical customer."""
        with self.assertRaises(sqlite3.IntegrityError):
            db.add_customer(self.conn, "Other", "", "ANA@x.example")

    def test_invalid_priority_rejected(self):
        """An unknown priority raises ValueError before reaching the database."""
        with self.assertRaises(ValueError):
            db.add_ticket(self.conn, self.dev, "t", "d", "urgent")

    def test_update_status_sets_resolved_at(self):
        """Resolving stamps resolved_at; reopening clears it."""
        db.update_ticket_status(self.conn, self.ticket, "resolved")
        row = db.find_tickets(self.conn, status="resolved")[0]
        self.assertEqual(row["status"], "resolved")
        db.update_ticket_status(self.conn, self.ticket, "open")
        stored = self.conn.execute("SELECT resolved_at FROM tickets").fetchone()
        self.assertIsNone(stored["resolved_at"])

    def test_log_hours_accumulates(self):
        """Logging hours twice adds them together; zero hours is rejected."""
        db.log_hours(self.conn, self.ticket, 1.5)
        db.log_hours(self.conn, self.ticket, 0.5)
        self.assertEqual(db.find_tickets(self.conn)[0]["hours_spent"], 2.0)
        with self.assertRaises(ValueError):
            db.log_hours(self.conn, self.ticket, 0)

    def test_date_range_filter(self):
        """Only tickets created inside the range are returned (inclusive)."""
        db.add_ticket(self.conn, self.dev, "Later", "d", "low", "2026-11-20 12:00:00")
        october = db.find_tickets(self.conn, start_date="2026-10-01",
                                  end_date="2026-10-31")
        self.assertEqual([r["title"] for r in october], ["Broken"])
        same_day = db.find_tickets(self.conn, start_date="2026-11-20",
                                   end_date="2026-11-20")
        self.assertEqual([r["title"] for r in same_day], ["Later"])
        with self.assertRaises(ValueError):
            db.find_tickets(self.conn, start_date="10/05/2026")

    def test_aggregates(self):
        """COUNT / SUM / AVG per status and per customer are correct."""
        db.log_hours(self.conn, self.ticket, 2)
        second = db.add_ticket(self.conn, self.dev, "Two", "d", "low")
        db.log_hours(self.conn, second, 4)
        status_row = db.summary_by_status(self.conn)[0]
        self.assertEqual(status_row["tickets"], 2)
        self.assertEqual(status_row["total_hours"], 6.0)
        self.assertEqual(status_row["avg_hours"], 3.0)
        cust_row = db.summary_by_customer(self.conn)[0]
        self.assertEqual(cust_row["longest_ticket"], 4)

    def test_average_resolution_hours(self):
        """Average resolution time is None until something is resolved."""
        self.assertIsNone(db.average_resolution_hours(self.conn))
        db.update_ticket_status(self.conn, self.ticket, "resolved",
                                "2026-10-05 21:00:00")
        self.assertEqual(db.average_resolution_hours(self.conn), 12.0)

    def test_delete_ticket(self):
        """Deleting a ticket removes exactly one row; a missing id removes none."""
        self.assertEqual(db.delete_ticket(self.conn, self.ticket), 1)
        self.assertEqual(db.delete_ticket(self.conn, self.ticket), 0)

    def test_cascade_delete(self):
        """Deleting a customer also removes their devices and tickets."""
        db.delete_customer(self.conn, self.cust)
        self.assertEqual(db.list_devices(self.conn), [])
        self.assertEqual(db.find_tickets(self.conn), [])

    def test_foreign_key_enforced(self):
        """A device cannot be created for a customer that does not exist."""
        with self.assertRaises(sqlite3.IntegrityError):
            db.add_device(self.conn, 999, "Mac", "macOS", "ser2")


if __name__ == "__main__":
    unittest.main()
