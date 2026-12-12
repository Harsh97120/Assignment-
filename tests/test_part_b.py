import sys
import unittest
from pathlib import Path

PART_B_DIR = Path(__file__).resolve().parent.parent / "part-b"
sys.path.insert(0, str(PART_B_DIR))

import baseline  # noqa: E402
import optimized  # noqa: E402


class TestPartB(unittest.TestCase):
    def test_kb_has_at_least_15_entries(self):
        entries = optimized.load_kb_entries()
        self.assertGreaterEqual(len(entries), 15)
        ids = {e["id"] for e in entries}
        self.assertTrue({"kb-001", "kb-002", "kb-003", "kb-004", "kb-005"}.issubset(ids))

    def test_bm25_retrieval_returns_relevant_entries(self):
        entries = optimized.load_kb_entries()
        top = optimized.retrieve_top_k("Cold brew kitne din chalega kholne ke baad?", entries, k=3)
        top_ids = [e["id"] for e in top]
        self.assertIn("kb-001", top_ids)

    def test_order_status_skips_llm_but_not_damaged_item(self):
        self.assertTrue(optimized.is_order_status_query("Where is my order?!"))
        self.assertTrue(optimized.is_order_status_query("My order DB10231 hasn't arrived yet"))
        self.assertFalse(optimized.is_order_status_query("My cold brew bottle arrived leaking, what should I do?"))
        self.assertFalse(optimized.is_order_status_query("How do I make cold brew at home?"))

    def test_skip_llm_and_cache_use_zero_tokens(self):
        bot = optimized.BrewBuddyOptimized()
        r1 = bot.answer("Where is my order DB10231?")
        self.assertEqual(r1["input_tokens"], 0)
        self.assertEqual(r1["output_tokens"], 0)
        self.assertEqual(r1["route"], "skip_llm_order")
        self.assertIn("DB10231", r1["answer"])

        r2 = bot.answer("where is my order db10231")
        self.assertEqual(r2["route"], "cache")
        self.assertEqual(r2["input_tokens"], 0)

    def test_country_config_supports_dubai(self):
        ae = optimized.load_country_config("AE")
        self.assertEqual(ae["currency"], "AED")
        self.assertIn("Arabic", ae["languages"])


if __name__ == "__main__":
    unittest.main()
