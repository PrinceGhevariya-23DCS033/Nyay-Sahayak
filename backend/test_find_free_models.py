"""Find currently available free models on OpenRouter."""
import sys, time
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.core.config import get_settings
import httpx

s = get_settings()
or_key = s.OPENROUTER_API_KEY

print("Fetching OpenRouter free models...")
r = httpx.get(
    "https://openrouter.ai/api/v1/models",
    headers={"Authorization": f"Bearer {or_key}"},
    timeout=20,
)
print(f"Status: {r.status_code}")
if r.status_code == 200:
    models = r.json().get("data", [])
    free_models = []
    for m in models:
        pricing = m.get("pricing", {})
        prompt_cost = float(pricing.get("prompt", "1") or "1")
        completion_cost = float(pricing.get("completion", "1") or "1")
        is_free = (prompt_cost == 0 and completion_cost == 0)
        if is_free or ":free" in m.get("id", ""):
            ctx = m.get("context_length", 0)
            free_models.append((m["id"], ctx))
    free_models.sort(key=lambda x: -x[1])  # sort by context length desc
    print(f"\nFound {len(free_models)} free models:\n")
    for mid, ctx in free_models:
        print(f"  {mid:60s}  ctx={ctx}")
