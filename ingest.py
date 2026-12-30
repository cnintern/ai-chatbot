import os
import hashlib
from pathlib import Path
from typing import List

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from pypdf import PdfReader

DATA_DIR = Path("./data")
CHROMA_DIR = "./chroma_db"
COLLECTION_NAME = "company_docs"
CHUNK_SIZE = 600
CHUNK_OVERLAP = 100


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    cleaned = " ".join(text.split())
    if not cleaned:
        return []

    chunks: List[str] = []
    start = 0
    length = len(cleaned)

    while start < length:
        end = min(start + chunk_size, length)
        chunk = cleaned[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= length:
            break
        start = max(end - overlap, start + 1)

    return chunks


def extract_text_from_file(file_path: Path) -> str:
    suffix = file_path.suffix.lower()
    if suffix == ".txt":
        return file_path.read_text(encoding="utf-8", errors="ignore")
    if suffix == ".pdf":
        reader = PdfReader(str(file_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)
    return ""


def ingest_documents() -> None:
    if not DATA_DIR.exists():
        print(f"Data directory '{DATA_DIR}' does not exist.")
        return

    files = [
        p for p in DATA_DIR.rglob("*")
        if p.is_file() and p.suffix.lower() in {".txt", ".pdf"}
    ]

    if not files:
        print(f"No .txt or .pdf files found in '{DATA_DIR}'.")
        return

    client = chromadb.PersistentClient(path=CHROMA_DIR)
    embedding_fn = DefaultEmbeddingFunction()
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_fn,
    )

    all_ids: List[str] = []
    all_docs: List[str] = []
    all_metadatas: List[dict] = []

    for file_path in files:
        text = extract_text_from_file(file_path)
        chunks = chunk_text(text)
        rel_path = str(file_path.relative_to(DATA_DIR))

        for idx, chunk in enumerate(chunks):
            doc_id = hashlib.sha256(f"{rel_path}:{idx}:{chunk}".encode("utf-8")).hexdigest()
            all_ids.append(doc_id)
            all_docs.append(chunk)
            all_metadatas.append({"source": rel_path, "chunk_index": idx})

    if not all_docs:
        print("No text content extracted from files.")
        return

    batch_size = 100
    for i in range(0, len(all_docs), batch_size):
        collection.upsert(
            ids=all_ids[i : i + batch_size],
            documents=all_docs[i : i + batch_size],
            metadatas=all_metadatas[i : i + batch_size],
        )

    print(f"Ingested {len(all_docs)} chunks from {len(files)} file(s) into '{COLLECTION_NAME}'.")


if __name__ == "__main__":
    ingest_documents()
