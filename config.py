import os
from dotenv import load_dotenv

load_dotenv()

# 阿里云百炼配置
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "sk-985c0ac8e3ab4e398588ca1b3cfa5d97")
DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
LLM_MODEL = "qwen-plus"
EMBED_MODEL = "text-embedding-v3"

# Milvus配置
MILVUS_URI = "http://localhost:19530"
COLLECTION_NAME = "rag_docs"

# 分块配置
CHUNK_SIZE = 512
CHUNK_OVERLAP = 50
