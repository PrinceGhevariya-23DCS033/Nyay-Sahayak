"""
Live probe: test both the correct HuggingFace router endpoint and
current OpenRouter free model, exactly as shown in official docs.
"""
import sys, time
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.core.config import get_settings
import httpx

s = get_settings()
or_key = s.OPENROUTER_API_KEY
hf_key = s.HF_API_TOKEN

SIMPLE = [{"role": "user", "content": "Reply with exactly: OK"}]

# ── 1. OpenRouter: test "openrouter/free" directly (the always-available meta-model) ──
print("[1] OpenRouter with model=openrouter/free")
try:
    r = httpx.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {or_key}", "Content-Type": "application/json",
                 "HTTP-Referer": "http://localhost:8000", "X-Title": "NyaySahayak"},
        json={"model": "openrouter/free", "messages": SIMPLE, "max_tokens": 10},
        timeout=60,
    )
    print(f"  Status: {r.status_code}")
    if r.status_code == 200:
        d = r.json()
        content = (d.get("choices") or [{}])[0].get("message", {}).get("content", "")
        actual_model = d.get("model", "?")
        print(f"  Routed to model: {actual_model}")
        print(f"  Content: {content!r}")
    else:
        print(f"  Error: {r.text[:200]}")
except Exception as e:
    print(f"  Exception: {type(e).__name__}: {e}")

# ── 2. HF router endpoint (from official docs: router.huggingface.co) ──
print("\n[2] HuggingFace router.huggingface.co (official SDK endpoint)")
HF_ROUTER = "https://router.huggingface.co/v1/chat/completions"
for model in ["Qwen/Qwen2.5-7B-Instruct", "meta-llama/Llama-3.1-8B-Instruct"]:
    try:
        r2 = httpx.post(
            HF_ROUTER,
            headers={"Authorization": f"Bearer {hf_key}", "Content-Type": "application/json"},
            json={"model": model, "messages": SIMPLE, "max_tokens": 10},
            timeout=30,
        )
        print(f"  {model[:40]:42s} HTTP {r2.status_code}", end="")
        if r2.status_code == 200:
            c = (r2.json().get("choices") or [{}])[0].get("message", {}).get("content", "")
            print(f" -> {c!r}")
        else:
            print(f" -> {r2.text[:80]}")
    except Exception as e:
        print(f"\n  {model[:40]:42s} {type(e).__name__}: {str(e)[:80]}")

# ── 3. HF featherless endpoint (shown in your snippet) ──
print("\n[3] HuggingFace featherless via InferenceClient-style URL")
HF_FEATHERLESS = "https://router.huggingface.co/featherless-ai/v1/chat/completions"
try:
    r3 = httpx.post(
        HF_FEATHERLESS,
        headers={"Authorization": f"Bearer {hf_key}", "Content-Type": "application/json"},
        json={"model": "Qwen/Qwen2.5-7B-Instruct", "messages": SIMPLE, "max_tokens": 10},
        timeout=30,
    )
    print(f"  Status: {r3.status_code}")
    if r3.status_code == 200:
        c = (r3.json().get("choices") or [{}])[0].get("message", {}).get("content", "")
        print(f"  Content: {c!r}")
    else:
        print(f"  {r3.text[:120]}")
except Exception as e:
    print(f"  {type(e).__name__}: {str(e)[:80]}")

print("\nDone.")
