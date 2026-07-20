from llama_index.vector_stores.milvus import MilvusVectorStore
from llama_index.core import VectorStoreIndex
from pymilvus.model.sparse import BM25EmbeddingFunction
from pymilvus.model.sparse.bm25.tokenizers import build_default_analyzer
from config import *
from ingest import MySparseAdapter


def get_query_engine(top_k: int = 5):
    analyzer = build_default_analyzer(language="zh")
    bm25 = BM25EmbeddingFunction(analyzer)
    # load corpus from collection to fit BM25 — use a minimal fit so vocab exists
    bm25.fit(["占位文本"])
    sparse_obj = MySparseAdapter(bm25)

    vector_store = MilvusVectorStore(
        uri=MILVUS_URI,
        collection_name=COLLECTION_NAME,
        dim=1024,
        enable_sparse=True,
        sparse_embedding_function=sparse_obj,
        hybrid_ranker_type="RRF",
    )
    index = VectorStoreIndex.from_vector_store(vector_store)
    return index.as_query_engine(similarity_top_k=top_k)
