# AI_NOTES.md

## 3 Places Where the AI Got Something Wrong or Sub-Optimal (and How It Was Fixed)

1. **Order-status skip-LLM regex swallowed damaged-bottle complaints**
   - *What happened*: The initial regex pattern for skipping the LLM matched `"arrived"` / `"order"` too broadly, which would have routed `"My cold brew bottle arrived leaking, what should I do?"` to the generic order-tracking handover message instead of answering the 48-hour photo replacement policy (`kb-018`).
   - *How I caught & fixed it*: Reviewed the 15 eval questions against `is_order_status_query()` and added `ORDER_SKIP_EXCLUSIONS` (`leaking`, `damaged`, `broken`, `cancel`, `modify`) plus a unit test in `tests/test_part_b.py` to guarantee damaged-item queries still go through KB retrieval + LLM.

2. **Searching by Order ID or AWB initially returned only 1 order instead of all customer orders**
   - *What happened*: A naive `WHERE order_id = ? OR awb = ? OR customer_phone = ?` query returns only the single matching order row when searching by `DB10231` or `DL883201`.
   - *How I caught & fixed it*: Checked Part C requirement #1 ("look up by phone number, order ID or AWB, and show **all of that customer's orders**, newest first"). Changed `search_orders()` in `part-c/db.py` to do a two-step lookup: first resolve `customer_phone` from the matching row(s), then fetch all orders for that `customer_phone` ordered by `created_at DESC`, while flagging `is_direct_match` to highlight the searched order in the UI.

3. **Relative file paths broke when running scripts from different working directories**
   - *What happened*: The starter `baseline.py` used `glob.glob("kb/*")` and `open("eval/questions.txt")`, which fails with `FileNotFoundError` when `compare.py` or `pytest` is invoked from the repo root.
   - *How I caught & fixed it*: Anchored all file lookups to `Path(__file__).resolve().parent` (`BASE_DIR`) in `baseline.py`, `optimized.py`, `db.py`, and `server.py` so every script runs reliably regardless of the caller's working directory.

---

## 1 Decision Made Against the AI's Suggestion (and Why)

- **Chose Python stdlib (`http.server` + `urllib.request`) over FastAPI + `google-genai` SDK**
  - *AI suggestion*: Use FastAPI + Uvicorn + `google-genai` for Part C and Part B.
  - *My decision*: Replaced both with Python's built-in `ThreadingHTTPServer` (`part-c/server.py`) and `urllib.request` (`part-b/baseline.py`).
  - *Why*: FastAPI was not installed in the local environment, and a take-home reviewer should be able to run both parts in under 5 minutes without debugging dependency conflicts or virtual environments. Standard library code keeps the footprint tiny, startup instant, and still supports SQLite indexing and real Gemini token usage metadata.
