
"""Compatibility entry point for the unified Module 2 model router."""
from typing import Any, Dict

from app.ai.models.model_router import model_router


class LLMRouter:
    def invoke(self, messages: list, task_type: str = "generic", max_tokens: int = None, temperature: float = 0.1) -> Dict[str, Any]:
        return model_router.invoke(messages, task_type=task_type)


llm_router = LLMRouter()
