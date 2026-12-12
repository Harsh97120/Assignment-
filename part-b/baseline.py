# baseline.py: the naive version. Sends the WHOLE knowledge base every time.
import glob
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

try:
    import httpx
    _HTTP_CLIENT = httpx.Client(timeout=30.0)
except ImportError:
    httpx = None
    _HTTP_CLIENT = None

BASE_DIR = Path(__file__).resolve().parent


def _load_env():
    """Load .env from repo root or part-b if present, without requiring python-dotenv."""
    for candidate in (BASE_DIR.parent / ".env", BASE_DIR / ".env"):
        if candidate.exists():
            for line in candidate.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


_load_env()


def load_kb():
    text = ""
    for path in sorted(glob.glob(str(BASE_DIR / "kb" / "*"))):
        with open(path, encoding="utf-8") as f:
            text += f.read() + "\n"
    return text


SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew coffee.
Answer ONLY using the knowledge base below. If the answer is not in it, say you are not sure and offer to connect the customer to the support team.
Never give medical advice.

KNOWLEDGE BASE:
{kb}
"""


def call_llm(system, user, model=None):
    """Call Gemini generateContent REST API and return (answer_text, input_tokens, output_tokens)."""
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError(
            "Missing GEMINI_API_KEY. Copy .env.example to .env and set your Gemini API key."
        )

    model_name = model or os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model_name}:generateContent?key={api_key}"
    )
    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {"temperature": 0.2},
    }
    last_err = None
    for attempt in range(5):
        try:
            if _HTTP_CLIENT is not None:
                resp = _HTTP_CLIENT.post(url, json=payload)
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < 4:
                    delay = 15 if resp.status_code == 429 else (2 ** attempt)
                    time.sleep(delay)
                    continue
                if resp.status_code >= 400:
                    raise RuntimeError(f"Gemini API error ({resp.status_code}): {resp.text}")
                data = resp.json()
            else:
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
            break
        except RuntimeError:
            raise
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if exc.code in (429, 500, 502, 503, 504) and attempt < 4:
                time.sleep(2 ** attempt)
                last_err = exc
                continue
            raise RuntimeError(f"Gemini API error ({exc.code}): {body}") from exc
        except Exception as exc:
            if attempt < 4:
                time.sleep(2 ** attempt)
                last_err = exc
                continue
            raise RuntimeError(f"Gemini connection error after retries: {exc}") from exc
    else:
        raise RuntimeError(f"Gemini API failed: {last_err}")

    candidates = data.get("candidates", [])
    if not candidates:
        raise RuntimeError(f"Gemini returned no candidates: {data}")

    parts = candidates[0].get("content", {}).get("parts", [])
    answer_text = "".join(p.get("text", "") for p in parts).strip()
    usage = data.get("usageMetadata", {})
    tok_in = int(usage.get("promptTokenCount", 0))
    tok_out = int(usage.get("candidatesTokenCount", 0))
    return answer_text, tok_in, tok_out


def answer(question):
    kb = load_kb()
    start = time.time()
    text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=kb), question)
    return {
        "question": question,
        "answer": text,
        "input_tokens": tok_in,
        "output_tokens": tok_out,
        "latency_s": round(time.time() - start, 2),
    }


if __name__ == "__main__":
    questions_path = BASE_DIR / "eval" / "questions.txt"
    with open(questions_path, encoding="utf-8") as f:
        questions = [q.strip() for q in f if q.strip()]
    results = [answer(q) for q in questions]
    out_path = BASE_DIR / "results_baseline.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print("done:", len(results), "questions")
