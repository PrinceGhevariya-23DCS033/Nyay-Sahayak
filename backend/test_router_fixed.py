"""
End-to-end verification: model_router now uses HuggingFace with new API.
"""
import os, sys
sys.path.insert(0, '.')
from dotenv import load_dotenv
load_dotenv('d:/ai-legal-assistant-repaired-working/ai-legal-assistant/backend/.env')

from langchain_core.messages import HumanMessage, SystemMessage

# Reload modules fresh
import importlib
import app.ai.models.provider_registry as pr_mod
import app.ai.models.model_router as mr_mod

importlib.reload(pr_mod)
importlib.reload(mr_mod)

from app.ai.models.model_router import model_router
from app.ai.models.provider_registry import provider_registry

print("=== Provider Registry ===")
primary = provider_registry.get_primary_llm_provider()
fallback = provider_registry.get_fallback_llm_provider()
print(f"Primary: {primary.name if primary else None} (enabled={primary.enabled if primary else None})")
print(f"  models: {primary.models if primary else None}")
print(f"Fallback: {fallback.name if fallback else None} (enabled={fallback.enabled if fallback else None})")

print("\n=== Model Router Test: task_type=routing ===")
messages = [
    SystemMessage(content="You are a helpful legal AI assistant."),
    HumanMessage(content="What is a landlord's duty regarding deposit deductions? Answer in 2 sentences.")
]
result = model_router.invoke(messages, task_type="routing")
print(f"Provider: {result.get('provider')}")
print(f"Model: {result.get('model')}")
print(f"Latency: {result.get('latency_ms')}ms")
print(f"Error: {result.get('error')}")
print(f"Content: {result.get('content', '')[:300]}")
