"""
LLM Diagnostic Script — runs live checks against OpenRouter and HuggingFace.
Run: python test_llm_diag.py
"""
import sys, os, json, time
sys.path.insert(0, ".")

print("=" * 65)
print("LLM PROVIDER DIAGNOSTIC")
print("=" * 65)

# ── 1. Config check ────────────────────────────────────────────
from app.core.config import get_settings
s = get_settings()

print("\n[1] API Keys loaded from .env")
or_key = s.OPENROUTER_API_KEY
hf_key = s.HF_API_TOKEN
print(f"  OPENROUTER_API_KEY : {'SET  (len=' + str(len(or_key)) + ')' if or_key else 'EMPTY ← problem!'}")
print(f"  HF_API_TOKEN       : {'SET  (len=' + str(len(hf_key)) + ')' if hf_key else 'EMPTY ← problem!'}")
print(f"  OPENROUTER_BASE_URL: {s.OPENROUTER_BASE_URL}")
print(f"  Primary provider   : {s.LLM_PRIMARY_PROVIDER}")
print(f"  Fallback provider  : {s.LLM_FALLBACK_PROVIDER}")

if not or_key:
    print("\n  !! OPENROUTER_API_KEY is empty. OpenRouter will always fail.")
if not hf_key:
    print("\n  !! HF_API_TOKEN is empty. HuggingFace will always fail.")

# ── 2. Network reachability ────────────────────────────────────
print("\n[2] Network reachability")
import httpx

def check_url(label, url, timeout=8):
    try:
        r = httpx.get(url, timeout=timeout, follow_redirects=True)
        print(f"  {label:40s} HTTP {r.status_code}")
        return r.status_code
    except httpx.ConnectError as e:
        print(f"  {label:40s} ConnectError: {e}")
        return None
    except httpx.TimeoutException:
        print(f"  {label:40s} Timeout")
        return None
    except Exception as e:
        print(f"  {label:40s} {type(e).__name__}: {e}")
        return None

check_url("OpenRouter (base)", "https://openrouter.ai")
check_url("OpenRouter API", "https://openrouter.ai/api/v1/models")
check_url("HuggingFace API", "https://api-inference.huggingface.co")
check_url("HuggingFace status", "https://status.huggingface.co")
check_url("IndiaCode eCourts", "https://indiacode.ecourtsindia.com/api/v1/meta")

# ── 3. OpenRouter live test ────────────────────────────────────
print("\n[3] OpenRouter live call")
if not or_key:
    print("  SKIPPED — OPENROUTER_API_KEY not set")
else:
    MODELS_TO_TRY = [
        "google/gemini-2.0-flash-exp:free",
        "meta-llama/llama-3.1-8b-instruct:free",
        "qwen/qwen3-8b:free",
        "mistralai/mistral-7b-instruct:free",
    ]
    simple_messages = [{"role": "user", "content": "Reply with just: OK"}]
    for model in MODELS_TO_TRY:
        try:
            t0 = time.time()
            r = httpx.post(
                f"{s.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {or_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "http://localhost:8000",
                    "X-Title": "NyaySahayak-Diag",
                },
                json={"model": model, "messages": simple_messages, "max_tokens": 10},
                timeout=30,
            )
            elapsed = time.time() - t0
            if r.status_code == 200:
                payload = r.json()
                content = (payload.get("choices") or [{}])[0].get("message", {}).get("content", "")
                print(f"  {model:50s} → OK  ({elapsed:.1f}s) reply={content[:30]!r}")
                break  # found one that works
            else:
                body = r.text[:120]
                print(f"  {model:50s} → HTTP {r.status_code}: {body}")
        except httpx.TimeoutException:
            print(f"  {model:50s} → Timeout (30s)")
        except Exception as e:
            print(f"  {model:50s} → {type(e).__name__}: {e}")

# ── 4. HuggingFace live test ───────────────────────────────────
print("\n[4] HuggingFace Inference API live call")
if not hf_key:
    print("  SKIPPED — HF_API_TOKEN not set")
else:
    HF_MODELS = [
        "Qwen/Qwen2.5-7B-Instruct",
        "meta-llama/Meta-Llama-3.1-8B-Instruct",
    ]
    simple_messages = [{"role": "user", "content": "Reply with just: OK"}]
    for model in HF_MODELS:
        url = f"https://api-inference.huggingface.co/models/{model}/v1/chat/completions"
        try:
            t0 = time.time()
            r = httpx.post(
                url,
                headers={"Authorization": f"Bearer {hf_key}", "Content-Type": "application/json"},
                json={"model": model, "messages": simple_messages, "max_tokens": 10, "stream": False},
                timeout=30,
            )
            elapsed = time.time() - t0
            if r.status_code == 200:
                content = (r.json().get("choices") or [{}])[0].get("message", {}).get("content", "")
                print(f"  {model:50s} → OK  ({elapsed:.1f}s) reply={content[:20]!r}")
                break
            else:
                print(f"  {model:50s} → HTTP {r.status_code}: {r.text[:120]}")
        except httpx.ConnectError as e:
            print(f"  {model:50s} → ConnectError: {str(e)[:80]}")
            print("    ^ This usually means a firewall, proxy, or VPN is blocking HuggingFace.")
        except httpx.TimeoutException:
            print(f"  {model:50s} → Timeout (30s)")
        except Exception as e:
            print(f"  {model:50s} → {type(e).__name__}: {e}")

# ── 5. Summary & fix instructions ─────────────────────────────
print("\n" + "=" * 65)
print("SUMMARY & FIXES")
print("=" * 65)
if not or_key:
    print("""
  FIX 1 — Add OPENROUTER_API_KEY to your .env file:
    OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxxxxxxxxxx
  Get a free key at: https://openrouter.ai/keys
""")
if not hf_key:
    print("""
  FIX 2 — Add HF_API_TOKEN to your .env file:
    HF_API_TOKEN=hf_xxxxxxxxxxxxxxxxxxxx
  Get a free token at: https://huggingface.co/settings/tokens
""")
if or_key and hf_key:
    print("""
  Both keys are set. If tests above show ConnectError for HuggingFace:
    - You may be behind a corporate firewall or VPN that blocks HF.
    - Try disabling VPN and running again.
  If OpenRouter returns HTTP 4xx for all models:
    - Your key may be invalid or rate-limited. Check: https://openrouter.ai/keys
    - Free-tier models may have queue delays — the 90s timeout should handle this.
""")
