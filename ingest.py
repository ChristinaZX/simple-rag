from llama_index.core import Settings
from llama_index.readers.file import PyMuPDFReader
from llama_index.core.node_parser import SentenceSplitter
from llama_index.vector_stores.milvus import MilvusVectorStore
from llama_index.core import StorageContext, VectorStoreIndex
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.llms.openai_like import OpenAILike
from pymilvus import MilvusClient, DataType
from pymilvus.model.sparse import BM25EmbeddingFunction
from pymilvus.model.sparse.bm25.tokenizers import build_default_analyzer
from config import *
from llama_index.vector_stores.milvus.utils import BaseSparseEmbeddingFunction
# 如果上面的导入报错，请改为：
# from llama_index.core.embeddings import BaseEmbedding (具体取决于版本，建议先试下面的类定义)


def setup_settings():
    Settings.llm = OpenAILike(
        model=LLM_MODEL,
        api_key=DASHSCOPE_API_KEY,
        api_base=DASHSCOPE_BASE_URL,
        context_window=32768,
        is_chat_model=True,
    )
    Settings.embed_model = OpenAIEmbedding(
        model_name=EMBED_MODEL,
        api_key=DASHSCOPE_API_KEY,
        api_base=DASHSCOPE_BASE_URL,
        embed_batch_size=10
    )


def create_collection(client: MilvusClient):
    """手动创建集合，确保稀疏索引使用IP metric"""
    if client.has_collection(COLLECTION_NAME):
        client.drop_collection(COLLECTION_NAME)

    schema = client.create_schema(auto_id=True, enable_dynamic_field=True)

        # ✅ 必须有主键，但让 Milvus 自动生成
    schema.add_field(
        "pk",
        DataType.INT64,
        is_primary=True,
        auto_id=True
    )

    
    schema.add_field("embedding", DataType.FLOAT_VECTOR, dim=1024)
    schema.add_field("sparse_embedding", DataType.SPARSE_FLOAT_VECTOR)
    schema.add_field("text", DataType.VARCHAR, max_length=65535)

    index_params = client.prepare_index_params()
    index_params.add_index("embedding", metric_type="COSINE", index_type="HNSW", params={"M": 16, "efConstruction": 200})
    index_params.add_index("sparse_embedding", metric_type="IP", index_type="SPARSE_INVERTED_INDEX")

    client.create_collection(COLLECTION_NAME, schema=schema, index_params=index_params)
    print(f"集合 {COLLECTION_NAME} 创建成功")


class MySparseAdapter(BaseSparseEmbeddingFunction):
    def __init__(self, bm25_ef):
        self._bm25_ef = bm25_ef

    def _to_list(self, mat):
        result = []
        for i in range(mat.shape[0]):
            row = mat[i:i+1]
            if row.nnz == 0:
                # Milvus rejects empty sparse vectors; insert a dummy entry
                row = row.copy()
                row[0, 0] = 1e-9
            result.append(row)
        return result

    def encode_queries(self, queries):
        return self._to_list(self._bm25_ef.encode_queries(queries))

    def encode_documents(self, documents):
        return self._to_list(self._bm25_ef.encode_documents(documents))

    def __call__(self, texts):
        return self._to_list(self._bm25_ef(texts))

def ingest(pdf_dir: str):
    setup_settings()

    # 手动创建集合
    client = MilvusClient(uri=MILVUS_URI)
    create_collection(client)

    # 读取PDF
    reader = PyMuPDFReader()
    documents = []
    for f in os.listdir(pdf_dir):
        if f.endswith(".pdf"):
            documents.extend(reader.load(os.path.join(pdf_dir, f)))

    # 分块
    splitter = SentenceSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    nodes = splitter.get_nodes_from_documents(documents)
    print(f"共切分为 {len(nodes)} 个chunk")

    # 初始化BM25稀疏嵌入（用所有文本训练）
    analyzer = build_default_analyzer(language="zh")
    bm25 = BM25EmbeddingFunction(analyzer)
    bm25.fit([n.get_content() for n in nodes])

    # --- 关键修改：使用我们自定义的适配器 ---
    sparse_obj = MySparseAdapter(bm25)

    # 存入Milvus
    vector_store = MilvusVectorStore(
        uri=MILVUS_URI,
        collection_name=COLLECTION_NAME,
        dim=1024,
        enable_sparse=True,
        sparse_embedding_function=sparse_obj,
        hybrid_ranker_type="RRF",
        overwrite=False,
        auto_id=True,  # ✅ 关键
    )
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    # 修改这里：显式传入 embed_model
    VectorStoreIndex(
        nodes, 
        storage_context=storage_context, 
        embed_model=Settings.embed_model, # 显式传递
        show_progress=True                # 顺便开启进度条，方便观察
    )
    print("向量化完成，已存入Milvus")


if __name__ == "__main__":
    import sys
    pdf_dir = sys.argv[1] if len(sys.argv) > 1 else "./docs"
    ingest(pdf_dir)
