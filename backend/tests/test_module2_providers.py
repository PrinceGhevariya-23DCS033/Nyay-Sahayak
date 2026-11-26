from concurrent.futures import ThreadPoolExecutor
import importlib

from langchain_core.messages import HumanMessage

from app.ai.models.model_router import model_router
from app.ai.models.provider_registry import ProviderConfig
from app.ai.rag.legal_rag import LegalRAG


def test_openrouter_failure_falls_back_to_huggingface(monkeypatch):
    router_module = importlib.import_module("app.ai.models.model_router")
    primary = ProviderConfig(
        name="openrouter", enabled=True, api_key="router-key",
        models={"fast": "router-model"},
    )
    fallback = ProviderConfig(
        name="huggingface", enabled=True, api_key="hf-key",
        models={"fast": "hf-model"},
    )
    calls = []

    class Registry:
        def get_primary_llm_provider(self):
            return primary

        def get_fallback_llm_provider(self):
            return fallback

    monkeypatch.setattr(router_module, "provider_registry", Registry())
    monkeypatch.setattr(model_router, "_call_provider", lambda provider, tier, messages, max_tokens, task_type: (
        calls.append(provider.name) or (None if provider.name == "openrouter" else {"content": "HF response"})
    ))

    result = model_router.invoke([HumanMessage(content="unique fallback test")], task_type="routing")

    assert result["content"] == "HF response"
    assert calls == ["openrouter", "huggingface"]


def test_rag_sync_wrapper_works_from_worker_thread(monkeypatch):
    rag = LegalRAG()

    async def fake_retrieve(plan, db=None, limit_per_type=5):
        return {"acts": [], "constitutional_refs": [], "judgments": [], "total": 0}

    monkeypatch.setattr(rag, "retrieve", fake_retrieve)
    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(rag.retrieve_sync, {}).result()

    assert result["total"] == 0


def test_embedding_service_does_not_load_local_models(monkeypatch):
    from app.ai.models.embeddings import EmbeddingService

    service = EmbeddingService()
    assert service._local_model is None


def test_bge_m3_loads_from_local_cache(monkeypatch, tmp_path):
    import app.ai.models.embeddings as embedding_module

    class FakeModel:
        def encode(self, texts, normalize_embeddings=True):
            return [[0.1, 0.2] for _ in texts]

    local_path = tmp_path / "bge-m3"
    local_path.mkdir()
    (local_path / "config.json").write_text("{}")
    monkeypatch.setattr(embedding_module, "SentenceTransformer", lambda path, local_files_only: FakeModel())
    monkeypatch.setattr(embedding_module, "snapshot_download", lambda **kwargs: (_ for _ in ()).throw(AssertionError()))
    monkeypatch.setattr(embedding_module.settings, "EMBEDDING_MODEL", "BAAI/bge-m3")
    monkeypatch.setattr(embedding_module.settings, "EMBEDDING_LOCAL_PATH", str(local_path))

    result = embedding_module.EmbeddingService().embed(["deposit"])

    assert result == [[0.1, 0.2]]
    assert embedding_module.EmbeddingService().local_path == local_path


def test_embedding_failure_returns_vectors_without_raising(monkeypatch, tmp_path):
    import app.ai.models.embeddings as embedding_module

    monkeypatch.setattr(embedding_module, "SentenceTransformer", None)
    monkeypatch.setattr(embedding_module, "snapshot_download", None)
    monkeypatch.setattr(embedding_module.settings, "EMBEDDING_LOCAL_PATH", str(tmp_path / "missing"))

    service = embedding_module.EmbeddingService()
    assert service.embed(["deposit"]) == [[]]
    assert service.last_status == "EMBEDDING_ERROR"


def test_huggingface_fallback_does_not_use_openrouter_model():
    from app.ai.models.provider_registry import provider_registry

    fallback = provider_registry.get_llm_provider("huggingface")
    assert fallback.models["fast"] != "openrouter/free"
    assert fallback.models["reasoning"] != "openrouter/free"


def test_extract_final_answer_removes_think_and_preamble():
    from app.ai.models.model_router import extract_final_answer

    content = """<think>
I should search all the laws and plan the answer.
</think>
Here is my analysis.
## 1. Problem Summary
This is the final answer."""

    result = extract_final_answer(content)
    assert result.startswith("## 1. Problem Summary")
    assert "I should search" not in result
    assert "Here is my analysis" not in result


def test_guidance_uses_structured_fallback_when_provider_returns_thinking_only(monkeypatch):
    from langchain_core.messages import HumanMessage

    router_module = importlib.import_module("app.ai.models.model_router")
    primary = ProviderConfig(
        name="openrouter", enabled=True, api_key="router-key",
        models={"reasoning": "router-model"},
    )

    class Registry:
        def get_primary_llm_provider(self):
            return primary

        def get_fallback_llm_provider(self):
            return None

    monkeypatch.setattr(router_module, "provider_registry", Registry())
    monkeypatch.setattr(
        model_router,
        "_call_provider",
        lambda *args, **kwargs: {"content": "<think>My private reasoning</think>\nA generic answer without the required structure."},
    )

    result = model_router.invoke(
        [HumanMessage(content="<user_input>Salary dispute</user_input>")],
        task_type="guidance",
    )

    assert result["provider"] == "local_synthesizer"
    assert result["content"].startswith("## 1. Problem Summary")
