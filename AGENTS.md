# AGENTS.md — Daily Brew Take-Home Project

## Project Overview
This repository implements **Part B** (cost-optimized "Brew Buddy" AI assistant) and **Part C** ("Where is my order?" internal support tool) for the fictional D2C coffee brand **Daily Brew**.

## Repository Structure
- `part-b/` — Brew Buddy AI assistant
  - `kb/` — 20 knowledge base entries (`kb-001.txt` to `kb-020.txt`)
  - `baseline.py` — Starter naive baseline (sends full KB every request)
  - `optimized.py` — Optimized assistant (BM25 retrieval + Hinglish expansion, skip-LLM order router, normalized response cache)
  - `country_config.json` — Multi-country config (`IN`, `AE` for Dubai bonus)
  - `eval/questions.txt` & `eval/expected.md` — 15-question eval suite
  - `eval/compare.py` — Runs baseline vs optimized and prints metrics table
- `part-c/` — Internal Support Order & Ticket Tool
  - `generate_data.py` — Deterministic generator for 1,000 `orders.csv` rows and 80 `tickets.csv` rows
  - `db.py` — SQLite schema, B-tree indexes, search, SLA/multi-ticket flags, suggested replies
  - `server.py` & `static/index.html` — Zero-dependency web UI on port 8000
- `tests/` — Pytest unit tests for Part B and Part C

## Conventions & Rules
- **Keep dependencies minimal**: Use Python 3.12 standard library (`urllib.request`, `sqlite3`, `http.server`) for core runtime so the project runs in under 5 minutes.
- **Never hardcode API keys**: Always load `GEMINI_API_KEY` from `.env` or environment variables.
- **Preserve baseline**: Do not delete or overwrite `part-b/baseline.py`; build optimizations in `part-b/optimized.py` for honest comparison.
- **Sample data integrity**: `part-c/generate_data.py` must always preserve the exact 4 sample orders (`DB10231`–`DB10234`) and 2 sample tickets (`T501`, `T502`).
- **Search contract**: Searching by `order_id` or `awb` must resolve the `customer_phone` and return **all** orders for that customer, newest first.

## How to Run Tests
```powershell
pytest -v
```
