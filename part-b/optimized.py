"""optimized.py: Cost-optimized Brew Buddy assistant.

Implements three Step 4 optimizations on top of baseline.py:
1. Skip LLM for deterministic order-status / tracking queries.
2. Normalized question caching (exact + punctuation/whitespace-insensitive).
3. BM25 retrieval (with Hinglish-to-English query expansion) sending only top-3 KB entries.
"""

import glob
import json
import math
import os
import re
import time
from collections import Counter
from pathlib import Path

from baseline import BASE_DIR, call_llm

CONFIG_PATH = BASE_DIR / "country_config.json"

# Lightweight Hinglish -> English expansion for retrieval without extra LLM calls
HINGLISH_SYNONYMS = {
    "kitne": "how many",
    "kitna": "how much",
    "din": "days",
    "chalega": "last shelf life days",
    "kholne": "opening opened",
    "baad": "after",
    "mein": "in",
    "hota": "has contains",
    "hai": "is",
    "kaha": "where",
    "mera": "my",
    "sasta": "discount offer",
    "choot": "discount offer",
    "paani": "water",
    "doodh": "milk",
    "fridge": "refrigerated",
}

ORDER_STATUS_PATTERNS = [
    r"\bwhere is my order\b",
    r"\border\s*(status|tracking|update|number)\b",
    r"\bhasn'?t arrived\b",
    r"\bnot arrived\b",
    r"\bstill nothing\b",
    r"\bmera order\b",
    r"\bDB\d{4,}\b",
]

# Do not skip LLM when the customer is reporting a damaged/leaking item or asking about cancellation policy
ORDER_SKIP_EXCLUSIONS = [
    r"\bleaking\b",
    r"\bdamaged\b",
    r"\bbroken\b",
    r"\bcancel\b",
    r"\bmodify\b",
]

OPTIMIZED_SYSTEM_PROMPT = """You are Brew Buddy for {brand} ({currency}, delivery {delivery_window}).
Answer concisely using ONLY the KB snippets below. If not covered, say you are not sure and offer to connect to {support_contact}.
Never give medical advice; for pregnancy/heart/medication questions, advise consulting a doctor.

KB SNIPPETS:
{kb}
"""


def load_country_config(country_code=None):
    code = (country_code or os.environ.get("COUNTRY", "IN")).upper()
    with open(CONFIG_PATH, encoding="utf-8") as f:
        configs = json.load(f)
    return configs.get(code, configs["IN"])


def load_kb_entries():
    entries = []
    for path in sorted(glob.glob(str(BASE_DIR / "kb" / "*"))):
        with open(path, encoding="utf-8") as f:
            entries.append({"id": Path(path).stem, "text": f.read().strip()})
    return entries


def _tokenize(text, expand_hinglish=False):
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    if not expand_hinglish:
        return tokens
    expanded = list(tokens)
    for tok in tokens:
        if tok in HINGLISH_SYNONYMS:
            expanded.extend(HINGLISH_SYNONYMS[tok].split())
    return expanded


def retrieve_top_k(question, entries, k=3):
    """Rank KB entries using BM25 and return the top-k entries."""
    if not entries:
        return []
    docs = [_tokenize(e["text"]) for e in entries]
    n_docs = len(docs)
    avgdl = sum(len(d) for d in docs) / n_docs if n_docs else 1.0
    df = Counter()
    for doc in docs:
        df.update(set(doc))

    query_tokens = _tokenize(question, expand_hinglish=True)
    k1, b = 1.5, 0.75
    scored = []
    for entry, doc in zip(entries, docs):
        tf = Counter(doc)
        doc_len = len(doc)
        score = 0.0
        for term in query_tokens:
            if term not in tf:
                continue
            idf = math.log((n_docs - df[term] + 0.5) / (df[term] + 0.5) + 1.0)
            freq = tf[term]
            denom = freq + k1 * (1.0 - b + b * (doc_len / avgdl))
            score += idf * (freq * (k1 + 1.0)) / denom
        scored.append((score, entry))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [entry for _, entry in scored[:k]]


def is_order_status_query(question):
    q = question.lower()
    if any(re.search(pat, q, re.IGNORECASE) for pat in ORDER_SKIP_EXCLUSIONS):
        return False
    return any(re.search(pat, question, re.IGNORECASE) for pat in ORDER_STATUS_PATTERNS)


def build_order_handover_reply(question, cfg):
    match = re.search(r"\b(DB\d{4,})\b", question, re.IGNORECASE)
    order_ref = f" for order {match.group(1).upper()}" if match else ""
    return (
        f"I'm sorry for the wait! Orders typically ship in {cfg['ship_window']} and "
        f"deliver within {cfg['delivery_window']}. I'm handing your request{order_ref} "
        f"over to our support team ({cfg['support_contact']}, {cfg['support_hours']}). "
        "Please share your order number and registered phone number so they can check it right away."
    )


def normalize_question(question):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", question.lower())).strip()


class BrewBuddyOptimized:
    """Stateful assistant with retrieval, order-status skip-LLM, and response cache."""

    def __init__(self, country_code=None, top_k=3):
        self.cfg = load_country_config(country_code)
        self.entries = load_kb_entries()
        self.top_k = top_k
        self.cache = {}

    def answer(self, question):
        start = time.time()
        norm_q = normalize_question(question)

        # 1. Cache lookup
        if norm_q in self.cache:
            cached = self.cache[norm_q]
            return {
                "question": question,
                "answer": cached,
                "input_tokens": 0,
                "output_tokens": 0,
                "latency_s": round(time.time() - start, 4),
                "route": "cache",
            }

        # 2. Skip-LLM for order status
        if is_order_status_query(question):
            reply = build_order_handover_reply(question, self.cfg)
            self.cache[norm_q] = reply
            return {
                "question": question,
                "answer": reply,
                "input_tokens": 0,
                "output_tokens": 0,
                "latency_s": round(time.time() - start, 4),
                "route": "skip_llm_order",
            }

        # 3. BM25 retrieval (top-k KB entries) + LLM
        top_entries = retrieve_top_k(question, self.entries, k=self.top_k)
        kb_snippet = "\n".join(e["text"] for e in top_entries)
        system = OPTIMIZED_SYSTEM_PROMPT.format(
            brand=self.cfg["brand"],
            currency=self.cfg["currency"],
            delivery_window=self.cfg["delivery_window"],
            support_contact=self.cfg["support_contact"],
            kb=kb_snippet,
        )
        text, tok_in, tok_out = call_llm(system, question)
        self.cache[norm_q] = text
        return {
            "question": question,
            "answer": text,
            "input_tokens": tok_in,
            "output_tokens": tok_out,
            "latency_s": round(time.time() - start, 2),
            "route": "retrieval_llm",
            "retrieved_ids": [e["id"] for e in top_entries],
        }


def answer(question):
    return _DEFAULT_BOT.answer(question)


_DEFAULT_BOT = BrewBuddyOptimized()


if __name__ == "__main__":
    questions_path = BASE_DIR / "eval" / "questions.txt"
    with open(questions_path, encoding="utf-8") as f:
        questions = [q.strip() for q in f if q.strip()]
    bot = BrewBuddyOptimized()
    results = [bot.answer(q) for q in questions]
    out_path = BASE_DIR / "results_optimized.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print("done:", len(results), "questions")
