import os
import sqlite3
import time
from datetime import datetime, timezone
from typing import List

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
from pydantic import BaseModel, Field

load_dotenv()

CHROMA_DIR = "./chroma_db"
COLLECTION_NAME = "company_docs"
DB_PATH = "./chat.db"

LLM_API_KEY = os.getenv("LLM_API_KEY", "")
RAW_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
LLM_BASE_URL = (
    "https://api.groq.com/openai/v1"
    if RAW_BASE_URL == "https://groq.com"
    else RAW_BASE_URL
)
LLM_MODEL = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")
ALLOWED_ORIGINS_RAW = os.getenv("ALLOWED_ORIGINS", "*")
ALLOWED_ORIGINS: List[str] = [
    origin.strip() for origin in ALLOWED_ORIGINS_RAW.split(",") if origin.strip()
] or ["*"]


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                user_query TEXT NOT NULL,
                bot_response TEXT NOT NULL,
                latency_ms REAL NOT NULL
            )
            """
        )
        conn.commit()


def log_interaction(user_query: str, bot_response: str, latency_ms: float) -> None:
    timestamp = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO logs (timestamp, user_query, bot_response, latency_ms)
            VALUES (?, ?, ?, ?)
            """,
            (timestamp, user_query, bot_response, round(latency_ms, 2)),
        )
        conn.commit()


init_db()

chroma_client = chromadb.PersistentClient(path=CHROMA_DIR)
embedding_fn = DefaultEmbeddingFunction()
collection = chroma_client.get_or_create_collection(
    name=COLLECTION_NAME,
    embedding_function=embedding_fn,
)

llm_client = OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL) if LLM_API_KEY else None

app = FastAPI(title="Custom RAG Chatbot API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    reply: str


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    if not llm_client:
        raise HTTPException(status_code=500, detail="LLM_API_KEY is not configured.")

    start_time = time.perf_counter()
    user_message = request.message.strip()

    results = collection.query(query_texts=[user_message], n_results=4)
    documents = results.get("documents", [[]])[0]
    context = "\n\n---\n\n".join(documents) if documents else "No relevant context found."

    system_prompt = (
        "You are a helpful customer support assistant. "
        "Answer the user's question ONLY using the provided context below. "
        "Do not use any outside knowledge or make assumptions. "
        "If the answer cannot be found in the context, politely decline and state that "
        "you do not have that information in your knowledge base.\n\n"
        f"Context:\n{context}"
    )

    try:
        completion = llm_client.chat.completions.create(
            model=LLM_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            temperature=0.2,
        )
        reply = completion.choices[0].message.content or "I could not generate a response."
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"LLM request failed: {str(exc)}") from exc

    latency_ms = (time.perf_counter() - start_time) * 1000
    log_interaction(user_message, reply, latency_ms)

    return ChatResponse(reply=reply)
