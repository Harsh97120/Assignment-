# Daily Brew — Take-Home Assignment (Part B + Part C)

## Quick Start (< 5 Minutes)

### 1. Prerequisites
- Python 3.10+ (tested on Python 3.12.4)
- A Gemini API key (only needed to run the live Part B LLM evaluation; Part C and all unit tests run with zero external keys or dependencies)

### 2. Run Unit Tests
```powershell
pytest -v
```

### 3. Run Part C ("Where is my order?" Support Tool)
```powershell
python part-c/server.py
```
Open `http://127.0.0.1:8000` in your browser.
- `orders.csv` (1,000 rows) and `tickets.csv` (80 rows) are pre-generated in `part-c/` (and can be regenerated anytime with `python part-c/generate_data.py`).
- On startup, `part-c/db.py` loads both CSVs into `part-c/support.db` (SQLite) with B-tree indexes.

### 4. Run Part B (Brew Buddy Evaluation)
Copy `.env.example` to `.env` and add your `GEMINI_API_KEY`, then run:
```powershell
python part-b/eval/compare.py
```
This runs both `baseline.py` and `optimized.py` on all 15 questions in `part-b/eval/questions.txt`, saves `results_baseline.json` and `results_optimized.json`, and prints the comparison table.

---

## Part B: Brew Buddy Cost & Quality Results

### Optimizations Implemented
1. **Skip the LLM for order-status queries**: Regex + exclusion rules detect order tracking questions (e.g., `"Where is my order?"`, `"DB10231"`) and return a deterministic support handover message with **0 LLM tokens** and **<1 ms** latency (while excluding damaged/leaking item complaints so they still get KB answers).
2. **BM25 Retrieval + Hinglish Synonym Expansion**: Instead of pasting all 20 KB entries into every prompt, `retrieve_top_k()` ranks entries using BM25 (with a lightweight Hinglish-to-English map for queries like `"cold brew kitne din chalega?"`) and sends only the **top 3** entries.
3. **Normalized Response Cache**: Normalizes case/punctuation/whitespace so repeated or near-identical questions return immediately with **0 tokens**.

### Cost Formula
Using Gemini 2.5 Flash pricing (`$0.15` per 1M input tokens, `$0.60` per 1M output tokens, `1 USD = ₹85`):
$$\text{Cost per 1,000 queries (₹)} = \frac{(\text{avg\_in} \times 0.15 + \text{avg\_out} \times 0.60)}{1{,}000{,}000} \times 1000 \times 85$$

### Baseline vs. Optimized Table
Measured on all 15 questions in `part-b/eval/questions.txt` using `gemini-3.5-flash-lite` (`python part-b/eval/compare.py`):

| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s) | Good answers (out of 15) |
|---|---:|---:|---:|---:|---:|
| Baseline | 1239.9 | 34.2 | ₹17.55 | 1.86 | 15 / 15 |
| Mine (Optimized) | 229.9 | 30.0 | ₹4.46 | 1.71 | 15 / 15 |

- **81.5% fewer input tokens** (`1239.9` → `229.9`) and **74.6% lower cost** (`₹17.55` → `₹4.46` per 1,000 queries) with identical **15/15** answer quality against `part-b/eval/expected.md`.

### Bonus: Supporting Dubai (UAE) Without Copy-Pasting
Market-specific values (brand name, currency `AED`, `1–3 business days` delivery window, support contact/hours, and product prices) live in `part-b/country_config.json` keyed by country code (`IN`, `AE`). Setting `COUNTRY=AE` loads the Dubai configuration into the same `BrewBuddyOptimized` pipeline and prompt template, while KB entries can be tagged with a `market` field (or fallback to shared global entries) so only country-specific shipping/pricing entries differ.

---

## Part C: Scaling to 1 Lakh (100,000) Orders

**Would search still be fast at 1 lakh orders?**
Yes—because `part-c/db.py` loads the CSV data into **SQLite** with explicit **B-tree indexes** (`idx_orders_phone` on `(customer_phone, created_at DESC)`, `idx_orders_awb` on `(awb)`, and `order_id` as `PRIMARY KEY`).

- A linear CSV scan is $O(N)$ per query (reading 100,000 rows on every search).
- With SQLite B-tree indexes, lookups by `order_id`, `customer_phone`, or `awb` are $O(\log N)$ (~17 comparisons for 100,000 rows, taking **<1 ms**), and `(customer_phone, created_at DESC)` is a composite index that returns a customer's orders already sorted newest-first without an extra sort step.
- For an in-memory Python alternative without SQLite, three hash maps (`dict[phone -> list[Order]]`, `dict[order_id -> phone]`, `dict[awb -> phone]`) would give $O(1)$ average-case lookups.

---

## What I'd Do Next With Another Week
1. **LLM-as-a-Judge & CI Eval**: Automate grading of `results_optimized.json` against `eval/expected.md` in CI so prompt/KB changes never regress quality.
2. **Real Order Lookup Tool-Calling**: Connect Brew Buddy's order-status path directly to `part-c/db.py` so authenticated customers get live packed/shipped/AWB status in chat instead of a static handover.
3. **Arabic KB & Multilingual Embeddings**: Add Arabic KB translations and lightweight multilingual embeddings for Dubai (`COUNTRY=AE`) alongside Hinglish support.
