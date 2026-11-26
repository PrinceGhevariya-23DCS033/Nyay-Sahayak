"""
Module 2 — Multilingual Embeddings
Supports English, Hindi, Gujarati via BAAI/bge-m3 (configurable).
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional

from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

try:
    from sentence_transformers import SentenceTransformer
    from huggingface_hub import snapshot_download
except ImportError:
    SentenceTransformer = None
    snapshot_download = None

class EmbeddingService:
    """
    Multilingual embedding service.
    Loads only the configured local embedding model. No remote inference fallback.
    """

    def __init__(self):
        self.model_id = settings.EMBEDDING_MODEL
        self.local_path = Path(settings.EMBEDDING_LOCAL_PATH)
        self._local_model: Optional[object] = None
        self.last_status = "READY"
        self.last_error = None
        self.load_status = "NOT_LOADED"
        logger.info("[EMBEDDING] local %s -> %s", self.model_id, self.local_path)

    def _load_local(self) -> bool:
        if self._local_model is not None:
            return True
        if SentenceTransformer is None or snapshot_download is None:
            self.last_status = "EMBEDDING_ERROR"
            self.last_error = "sentence-transformers or huggingface-hub is unavailable"
            self.load_status = "ERROR"
            return False
        try:
            self.local_path.mkdir(parents=True, exist_ok=True)
            model_files = list(self.local_path.glob("config.json"))
            if model_files:
                logger.info("[EMBEDDING] local BAAI/bge-m3 -> loaded from cache %s", self.local_path)
            else:
                snapshot_download(
                    repo_id=self.model_id,
                    local_dir=str(self.local_path),
                    local_dir_use_symlinks=False,
                    token=settings.HF_API_TOKEN or None,
                )
                logger.info("[EMBEDDING] local BAAI/bge-m3 -> downloaded to %s", self.local_path)
            self._local_model = SentenceTransformer(str(self.local_path), local_files_only=True)
            self.load_status = "LOADED_FROM_CACHE" if model_files else "DOWNLOADED"
            return True
        except Exception as exc:
            self.last_status = "EMBEDDING_ERROR"
            self.last_error = f"{type(exc).__name__}: {exc}"
            self.load_status = "ERROR"
            logger.error("[EMBEDDING] local %s -> failure (%s: %s)", self.local_path, type(exc).__name__, exc)
            return False

    def embed(self, texts: List[str]) -> List[List[float]]:
        """Return list of embedding vectors for given texts."""
        if not texts:
            return []

        if not self._load_local():
            return [[] for _ in texts]
        try:
            vectors = self._local_model.encode(texts, normalize_embeddings=True)
            self.last_status = "SUCCESS"
            self.last_error = None
            logger.info("[EMBEDDING] local %s -> success", self.local_path)
            return vectors.tolist() if hasattr(vectors, "tolist") else vectors
        except Exception as exc:
            self.last_status = "EMBEDDING_ERROR"
            self.last_error = f"{type(exc).__name__}: {exc}"
            logger.error("[EMBEDDING] local %s -> failure (%s: %s)", self.local_path, type(exc).__name__, exc)
            return [[] for _ in texts]

    def embed_single(self, text: str) -> List[float]:
        result = self.embed([text])
        return result[0] if result else []


# Singleton
embedding_service = EmbeddingService()
