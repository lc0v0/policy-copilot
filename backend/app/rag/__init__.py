from langchain_milvus import BM25BuiltInFunction, Milvus
from langchain_community.embeddings import DashScopeEmbeddings

from app.core.config import settings
from app.rag.pipeline import RAGPipeline
from app.rag.retriever import ParentChunkRetriever


_vector_store: Milvus | None = None
_pipeline: RAGPipeline | None = None
_retriever: ParentChunkRetriever | None = None


def get_vector_store() -> Milvus:
    global _vector_store
    if _vector_store is None:
        embeddings = DashScopeEmbeddings(model="text-embedding-v4")
        _vector_store = Milvus(
            embedding_function=embeddings,
            collection_name="insurance_collection",
            builtin_function=BM25BuiltInFunction(
                analyzer_params={"type": "chinese"}
            ),
            vector_field=["dense", "sparse"],
            connection_args={"uri": settings.rag.milvus_url},
            auto_id=True,
        )
    return _vector_store


def get_pipeline() -> RAGPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = RAGPipeline(get_vector_store())
    return _pipeline


def get_retriever() -> ParentChunkRetriever:
    global _retriever
    if _retriever is None:
        _retriever = ParentChunkRetriever(get_vector_store())
    return _retriever


def close_rag() -> None:
    """关闭RAG组件"""
    global _vector_store, _pipeline, _retriever
    if _pipeline is not None:
        _pipeline.close()
    if _vector_store is not None:
        _vector_store.client.close()
    _pipeline = None
    _retriever = None
    _vector_store = None
