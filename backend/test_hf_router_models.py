"""Find all working models on router.huggingface.co/v1."""
import sys, httpx, asyncio
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, ".")
from app.core.config import get_settings
s = get_settings()

HF_ROUTER = "https://router.huggingface.co/v1/chat/completions"
SIMPLE = [{"role": "user", "content": "Reply with exactly: OK"}]

CANDIDATES = [
    "meta-llama/Llama-3.1-8B-Instruct",
    "meta-llama/Llama-3.2-3B-Instruct",
    "meta-llama/Llama-3.3-70B-Instruct",
    "Qwen/Qwen2.5-7B-Instruct",
    "Qwen/Qwen2.5-72B-Instruct",
    "Qwen/Qwen3-8B",
    "Qwen/Qwen3-14B",
    "microsoft/Phi-3-mini-4k-instruct",
    "microsoft/Phi-3.5-mini-instruct",
    "mistralai/Mistral-7B-Instruct-v0.3",
    "mistralai/Mistral-Nemo-Instruct-2407",
    "google/gemma-2-9b-it",
    "google/gemma-2-2b-it",
    "HuggingFaceH4/zephyr-7b-beta",
    "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B",
    "deepseek-ai/DeepSeek-R1-Distill-Llama-8B",
]

async def probe():
    working = []
    async with httpx.AsyncClient(timeout=20) as c:
        tasks = [
            c.post(HF_ROUTER,
                   headers={"Authorization": f"Bearer {s.HF_API_TOKEN}", "Content-Type": "application/json"},
                   json={"model": m, "messages": SIMPLE, "max_tokens": 10})
            for m in CANDIDATES
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
    for model, r in zip(CANDIDATES, results):
        if isinstance(r, Exception):
            print(f"  ERR  {model}: {type(r).__name__}")
        elif r.status_code == 200:
            content = (r.json().get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
            print(f"  OK   {model}: {content!r}")
            working.append(model)
        else:
            err = r.text[:60].replace("\n", " ")
            print(f"  {r.status_code}  {model}: {err}")
    print(f"\nWorking: {working}")

asyncio.run(probe())
