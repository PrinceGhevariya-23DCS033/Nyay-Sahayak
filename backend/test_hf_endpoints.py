"""Test HF Serverless Inference API - correct format."""
import os, httpx, json
from dotenv import load_dotenv
load_dotenv('.env')

tok = os.environ.get('HF_API_TOKEN')

# The correct HF Serverless Inference API endpoints
# Format: POST https://api-inference.huggingface.co/models/<model>
# Since api-inference.huggingface.co fails DNS, test alternative via router

# Test the HF Inference Providers API  
# List what providers are available
print("=== Testing HF Router API discovery ===")
try:
    resp = httpx.get(
        "https://router.huggingface.co/models/meta-llama/Llama-3.1-8B-Instruct",
        headers={"Authorization": f"Bearer {tok}"},
        timeout=10
    )
    print("Model info status:", resp.status_code)
    if resp.status_code == 200:
        data = resp.json()
        providers = data.get("providers", [])
        print("Available providers:", providers[:5])
except Exception as e:
    print("Model info failed:", e)

# Try the correct featherless format
print("\n=== Testing correct featherless endpoint ===")
try:
    resp = httpx.post(
        "https://router.huggingface.co/v1/chat/completions",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        json={
            "model": "meta-llama/Llama-3.1-8B-Instruct",
            "messages": [{"role": "user", "content": "Say hi"}],
            "max_tokens": 15,
            "provider": {"order": ["featherless-serverless", "cerebras", "together"]}
        },
        timeout=15
    )
    print("Status:", resp.status_code)
    print("Body:", resp.text[:200])
except Exception as e:
    print("Failed:", e)

# Try auto-router (no provider specified)
print("\n=== Testing auto-router ===")
try:
    resp = httpx.post(
        "https://router.huggingface.co/v1/chat/completions",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        json={
            "model": "meta-llama/Llama-3.1-8B-Instruct",
            "messages": [{"role": "user", "content": "Say hi"}],
            "max_tokens": 15
        },
        timeout=15
    )
    print("Status:", resp.status_code)
    if resp.text:
        try:
            d = resp.json()
            err = d.get("error")
            if err:
                print("Error:", err)
            else:
                content = (d.get("choices") or [{}])[0].get("message", {}).get("content", "")
                print("OK:", repr(content))
        except Exception:
            print("Body:", resp.text[:200])
except Exception as e:
    print("Failed:", e)
