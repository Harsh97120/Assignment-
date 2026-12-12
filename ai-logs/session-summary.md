# AI Session Log Summary

1. **Clarification & Architecture**: Reviewed assignment PDF; confirmed Part B (mandatory) + Part C ("Where is my order?" support tool), Gemini as LLM provider, combined Step 4 optimizations (Retrieval + Skip-LLM + Caching), and zero-dependency Python Web UI + SQLite.
2. **Part B Implementation**:
   - Created 20 KB entries (`kb-001`..`kb-020`) and 15-question eval suite (`eval/questions.txt`, `eval/expected.md`).
   - Wired Gemini REST API in `baseline.py` while preserving the starter interface.
   - Built `optimized.py` with BM25 + Hinglish synonym expansion, regex order-status skip-LLM (with damaged-item exclusions), response caching, and `country_config.json` for Dubai bonus.
3. **Part C Implementation**:
   - Generated 1,000 orders (`orders.csv`) and 80 tickets (`tickets.csv`) preserving all sample rows.
   - Built SQLite backend (`db.py`) with B-tree indexes, two-step customer order lookup, >7-day shipment delay flags, multi-ticket customer flags, and editable status-based suggested replies.
   - Built `server.py` + `static/index.html` support dashboard.
4. **Verification**: Wrote `tests/test_part_b.py` and `tests/test_part_c.py` and ran `pytest` + live HTTP endpoint checks.
