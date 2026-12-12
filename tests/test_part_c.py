import sys
import unittest
from datetime import datetime
from pathlib import Path

PART_C_DIR = Path(__file__).resolve().parent.parent / "part-c"
sys.path.insert(0, str(PART_C_DIR))

import db  # noqa: E402


class TestPartC(unittest.TestCase):
    def _make_mem_db(self):
        conn = db.get_connection(":memory:")
        db.init_db(conn, force_reload=True)
        return conn

    def test_orders_loaded_with_1000_rows(self):
        conn = self._make_mem_db()
        count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        self.assertEqual(count, 1000)

    def test_search_by_phone_order_id_and_awb_returns_all_customer_orders_newest_first(self):
        conn = self._make_mem_db()
        by_phone = db.search_orders(conn, "9876500011")
        self.assertGreaterEqual(len(by_phone["orders"]), 2)
        dates = [o["created_at"] for o in by_phone["orders"]]
        self.assertEqual(dates, sorted(dates, reverse=True))

        by_oid = db.search_orders(conn, "DB10231")
        self.assertEqual(len(by_oid["orders"]), len(by_phone["orders"]))
        self.assertTrue(any(o["order_id"] == "DB10233" for o in by_oid["orders"]))

        by_awb = db.search_orders(conn, "DL883355")
        self.assertEqual(by_awb["matched_phones"], ["9876500033"])

    def test_flags_delayed_shipments_and_multi_tickets(self):
        conn = self._make_mem_db()
        flags = db.get_flags(conn, as_of=datetime(2026, 12, 12, 18, 0, 0))
        self.assertGreater(flags["delayed_shipments_count"], 0)
        self.assertGreater(flags["multi_ticket_customers_count"], 0)
        self.assertTrue(any(o["order_id"] == "DB10231" for o in flags["delayed_shipments"]))

    def test_open_tickets_and_resolve(self):
        conn = self._make_mem_db()
        tickets = db.get_open_tickets(conn)
        self.assertGreater(len(tickets), 0)
        t501 = next(t for t in tickets if t["ticket_id"] == "T501")
        self.assertEqual(t501["latest_order"]["order_id"], "DB10233")
        self.assertIn("packed", t501["suggested_reply"].lower())

        ok = db.resolve_ticket(conn, "T501", "Custom edited reply sent.")
        self.assertTrue(ok)
        after = db.get_open_tickets(conn)
        self.assertTrue(all(t["ticket_id"] != "T501" for t in after))


if __name__ == "__main__":
    unittest.main()
