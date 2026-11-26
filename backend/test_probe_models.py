"""Probe which free OpenRouter models respond to a real chat completion."""
import sys, time
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.core.config import get_settings
import httpx

s = get_settings()
or_key = s.OPENROUTER_API_KEY

# Best candidates from the free list (good context, capable models)
CANDIDATES = [
    "google/gemma-4-27b-it:free",        # google gemma 4
    "google/gemma-4-31b-it:free",        # google gemma 4 31b
    "qwen/qwen3.8-27b:free",             # Qwen 3 27B
    "nvidia/nemotron-3-ultra-550b-a55b:free",  # Nvidia 550B
    "nvidia/nemotron-3-super-120b-a12b:free",  # Nvidia 120B
    "nvidia/nemotron-3.5-lightning:free",
    "nex-agi/nex-n2.5-pro:free",
    "thinkingmachines/inkling:free",
    "openrouter/free",
]

msg = [{"role": "user", "content": "Reply with exactly the word: OK"}]
print("Probing free OpenRouter models with a real completion call...\n")

working = []
for model in CANDIDATES:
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
            json={"model": model, "messages": msg, "max_tokens": 10},
            timeout=40,
        )
        elapsed = time.time() - t0
        if r.status_code == 200:
            choices = r.json().get("choices") or [{}]
            content = choices[0].get("message", {}).get("content", "").strip()
            if content:
                print(f"  WORKS  {model:55s} ({elapsed:.1f}s) -> {content!r}")
                working.append(model)
            else:
                print(f"  EMPTY  {model:55s} ({elapsed:.1f}s) (empty content)")
        else:
            err = r.json().get("error", {}).get("message", r.text[:80])
            print(f"  {r.status_code}    {model:55s} -> {err[:70]}")
    except httpx.TimeoutException:
        print(f"  TIMEOUT {model}")
    except Exception as e:
        print(f"  ERR    {model}: {type(e).__name__}: {str(e)[:60]}")

print(f"\n--- Working free models ({len(working)}) ---")
for m in working:
    print(f"  {m}")
