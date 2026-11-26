from langchain_community.vectorstores import Qdrant
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams
from app.core.config import get_settings
from app.ai.models.embeddings import embedding_service
import logging

logger = logging.getLogger(__name__)
settings = get_settings()


from langchain_core.embeddings import Embeddings

class LocalBGEEmbeddings(Embeddings):
    """LangChain adapter over the existing local BGE-M3 service."""

    def embed_documents(self, texts):
        return embedding_service.embed(list(texts))

    def embed_query(self, text):
        return embedding_service.embed_single(text)

class VectorStoreManager:
    def __init__(self):
        self._client = None
        self._client_checked = False
        self._embeddings = None
        self._embeddings_checked = False
        self._kb_store = None
        self._doc_store = None
    
    @property
    def client(self):
        if self._client_checked:
            return self._client
        self._client_checked = True
        try:
            # Use a short timeout so slow/dead Qdrant doesn't block processing
            self._client = QdrantClient(url=settings.QDRANT_URL, timeout=5)
            self._ensure_collections()
        except Exception as e:
            logger.warning(f"Qdrant unavailable (performance impact: vector search disabled): {e}")
            self._client = None
        return self._client
    
    @property
    def embeddings(self):
        if self._embeddings_checked:
            return self._embeddings
        self._embeddings_checked = True
        try:
            self._embeddings = LocalBGEEmbeddings()
        except Exception as e:
            logger.warning(f"Embeddings model unavailable (performance impact: vector search disabled): {e}")
            self._embeddings = None
        return self._embeddings
    
    def _ensure_collections(self):
        if self._client is None:
            return
        try:
            for coll in [settings.QDRANT_COLLECTION_KB, settings.QDRANT_COLLECTION_DOCS]:
                if not self._client.collection_exists(coll):
                    self._client.create_collection(
                        collection_name=coll,
                        vectors_config=VectorParams(size=1024, distance=Distance.COSINE)
                    )
        except Exception:
            pass
    
    def get_kb_store(self) -> Qdrant:
        if self.client is None or self.embeddings is None:
            return None
        if self._kb_store is None:
            self._kb_store = Qdrant(
                client=self.client,
                collection_name=settings.QDRANT_COLLECTION_KB,
                embeddings=self.embeddings
            )
        return self._kb_store
    
    def get_doc_store(self) -> Qdrant:
        if self.client is None or self.embeddings is None:
            return None
        if self._doc_store is None:
            self._doc_store = Qdrant(
                client=self.client,
                collection_name=settings.QDRANT_COLLECTION_DOCS,
                embeddings=self.embeddings
            )
        return self._doc_store
    
    def index_clauses(self, document_id: str, clauses: list):
        store = self.get_doc_store()
        if store is None:
            return
        texts = [c["clause_text"] for c in clauses]
        metas = [{"document_id": document_id, **{k: v for k, v in c.items() if k != "clause_text"}} for c in clauses]
        if texts:
            try:
                store.add_texts(texts, metadatas=metas)
            except Exception:
                pass

vector_manager = VectorStoreManager()
