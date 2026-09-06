from functools import lru_cache

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from config import API_TOKEN, COLLECTION_NAME, DASHSCOPE_API_KEY
from ingest import setup_settings
from retriever import get_query_engine


app = FastAPI(title="Simple RAG API")


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, description="User question")
    top_k: int = Field(5, ge=1, le=20, description="Number of chunks to retrieve")


class QueryResponse(BaseModel):
    question: str
    answer: str


@lru_cache(maxsize=8)
def _cached_query_engine(top_k: int):
    setup_settings()
    return get_query_engine(top_k=top_k)


@app.get("/health")
def health():
    return {"status": "ok", "collection": COLLECTION_NAME}


@app.post("/query", response_model=QueryResponse)
def query(request: QueryRequest, authorization: str | None = Header(default=None)):
    if API_TOKEN and authorization != f"Bearer {API_TOKEN}":
        raise HTTPException(status_code=401, detail="Invalid API token.")

    if not DASHSCOPE_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="DASHSCOPE_API_KEY is not configured on the server.",
        )

    try:
        query_engine = _cached_query_engine(request.top_k)
        response = query_engine.query(request.question)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return QueryResponse(question=request.question, answer=str(response))
