"""compare.py: Run baseline vs optimized Brew Buddy on eval/questions.txt and print metrics."""

import json
import sys
import time
from pathlib import Path

PART_B_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PART_B_DIR))

import baseline  # noqa: E402
import optimized  # noqa: E402

# Gemini 2.5 Flash standard pricing (USD per 1M tokens) converted at 1 USD = 85 INR
INPUT_USD_PER_1M = 0.15
OUTPUT_USD_PER_1M = 0.60
USD_TO_INR = 85.0


def est_cost_per_1k_inr(avg_in, avg_out):
    cost_usd_per_q = (avg_in * INPUT_USD_PER_1M + avg_out * OUTPUT_USD_PER_1M) / 1_000_000
    return round(cost_usd_per_q * 1000 * USD_TO_INR, 2)


def summarize(name, rows):
    n = len(rows)
    avg_in = round(sum(r["input_tokens"] for r in rows) / n, 1)
    avg_out = round(sum(r["output_tokens"] for r in rows) / n, 1)
    avg_lat = round(sum(r["latency_s"] for r in rows) / n, 2)
    cost_1k = est_cost_per_1k_inr(avg_in, avg_out)
    return {
        "version": name,
        "avg_in": avg_in,
        "avg_out": avg_out,
        "cost_1k_inr": cost_1k,
        "avg_lat": avg_lat,
    }


def main():
    questions_path = PART_B_DIR / "eval" / "questions.txt"
    with open(questions_path, encoding="utf-8") as f:
        questions = [q.strip() for q in f if q.strip()]

    print(f"Running baseline on {len(questions)} questions...")
    base_results = []
    for idx, q in enumerate(questions):
        base_results.append(baseline.answer(q))
        if idx < len(questions) - 1:
            time.sleep(4.2)  # Stay under Gemini free-tier 15 RPM limit
    with open(PART_B_DIR / "results_baseline.json", "w", encoding="utf-8") as f:
        json.dump(base_results, f, indent=2, ensure_ascii=False)

    print(f"Running optimized on {len(questions)} questions...")
    bot = optimized.BrewBuddyOptimized()
    opt_results = []
    for idx, q in enumerate(questions):
        res = bot.answer(q)
        opt_results.append(res)
        if res.get("route") == "retrieval_llm" and idx < len(questions) - 1:
            time.sleep(4.2)
    with open(PART_B_DIR / "results_optimized.json", "w", encoding="utf-8") as f:
        json.dump(opt_results, f, indent=2, ensure_ascii=False)

    b = summarize("Baseline", base_results)
    o = summarize("Mine (Optimized)", opt_results)

    print("\n| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s) |")
    print("|---|---:|---:|---:|---:|")
    for row in (b, o):
        print(
            f"| {row['version']} | {row['avg_in']} | {row['avg_out']} | ₹{row['cost_1k_inr']} | {row['avg_lat']} |"
        )


if __name__ == "__main__":
    main()
