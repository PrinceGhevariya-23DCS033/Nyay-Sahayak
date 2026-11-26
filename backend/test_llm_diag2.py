"""LLM Diagnostic — OpenRouter only (unicode-safe for Windows cp1252)."""
import sys, time
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.core.config import get_settings
import httpx

s = get_settings()
or_key = s.OPENROUTER_API_KEY
hf_key = s.HF_API_TOKEN

print("OPENROUTER_API_KEY len:", len(or_key) if or_key else "EMPTY")
print("HF_API_TOKEN len:", len(hf_key) if hf_key else "EMPTY")

MODELS = [
    "google/gemini-2.0-flash-exp:free",
    "meta-llama/llama-3.1-8b-instruct:free",
    "qwen/qwen3-8b:free",
    "deepseek/deepseek-chat-v3-0324:free",
    "mistralai/mistral-7b-instruct:free",
    "deepseek/deepseek-r1-0528:free",
]

simple_msg = [{"role": "user", "content": "Reply with exactly: OK"}]

print("\n--- OpenRouter model probe ---")
for model in MODELS:
    try:
        t0 = time.time()
        r = httpx.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {or_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost:8000",
                "X-Title": "NyaySahayak-Diag",
            },
            json={"model": model, "messages": simple_msg, "max_tokens": 15},
            timeout=40,
        )
        elapsed = time.time() - t0
        if r.status_code == 200:
            choices = r.json().get("choices") or [{}]
            content = choices[0].get("message", {}).get("content", "").strip()
            print(f"  OK   {model} ({elapsed:.1f}s) reply={content!r}")
        else:
            err = r.text[:150].replace("\n", " ")
            print(f"  {r.status_code}  {model}: {err}")
    except httpx.TimeoutException:
        print(f"  TIMEOUT  {model}")
    except Exception as e:
        print(f"  ERR  {model}: {type(e).__name__}: {str(e)[:80]}")

print("\n--- HuggingFace URL connectivity ---")
try:
    r2 = httpx.get("https://api-inference.huggingface.co", timeout=8)
    print(f"  api-inference.huggingface.co: HTTP {r2.status_code}")
except Exception as e:
    print(f"  api-inference.huggingface.co: {type(e).__name__}: {str(e)[:100]}")

print("\nDone.")
