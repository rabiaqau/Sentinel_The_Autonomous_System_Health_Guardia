"""Vector-store retrieval (RAG) over the incident knowledge base.

Indexes knowledge_base/incidents.txt plus the `incidents` table from the
telemetry DB into a persistent Chroma collection, and exposes retrieve()
for semantic lookup.
"""
import os

import chromadb
from chromadb.utils import embedding_functions
from dotenv import load_dotenv

load_dotenv()

PERSIST_DIR = os.path.join(os.path.dirname(__file__), "chroma_store")
COLLECTION_NAME = "incidents"

_collection = None


def _load_documents() -> list[str]:
    docs = []

    incidents_txt_path = os.path.join(os.path.dirname(__file__), "incidents.txt")
    with open(incidents_txt_path, "r") as f:
        text = f.read()
    docs.extend(p.strip() for p in text.split("\n\n") if p.strip())

    try:
        from database.db import Database

        db = Database()
        rows = db.run_query(
            "SELECT server_id, service_name, severity, root_cause, resolution, status "
            "FROM incidents"
        )
        for server_id, service_name, severity, root_cause, resolution, status in rows:
            docs.append(
                f"Incident on {server_id} ({service_name}), severity {severity}, "
                f"status {status}. Root cause: {root_cause}. "
                f"Resolution: {resolution or 'not yet resolved'}."
            )
    except Exception:
        pass

    return docs


def _get_collection():
    global _collection
    if _collection is not None:
        return _collection

    client = chromadb.PersistentClient(path=PERSIST_DIR)
    embed_fn = embedding_functions.OpenAIEmbeddingFunction(
        api_key=os.getenv("OPENAI_API_KEY"),
        model_name="text-embedding-3-small",
    )

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME, embedding_function=embed_fn
    )

    if collection.count() == 0:
        docs = _load_documents()
        collection.add(
            documents=docs,
            ids=[f"doc-{i}" for i in range(len(docs))],
        )

    _collection = collection
    return _collection


def retrieve(query: str, k: int = 3) -> str:
    """Return the top-k most relevant knowledge base entries for a query, as text."""
    collection = _get_collection()
    results = collection.query(query_texts=[query], n_results=k)

    matches = results.get("documents", [[]])[0]
    if not matches:
        return "No relevant incidents found in the knowledge base."

    return "\n---\n".join(matches)


def reindex():
    """Force a full rebuild of the vector index (call after incidents.txt or DB changes)."""
    global _collection
    client = chromadb.PersistentClient(path=PERSIST_DIR)
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    _collection = None
    _get_collection()
