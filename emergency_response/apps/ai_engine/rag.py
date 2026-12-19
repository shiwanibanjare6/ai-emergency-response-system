"""
Retrieval-Augmented Generation (RAG) over emergency protocols.

Flow
1. Index: every markdown file in ./protocols is one emergency protocol.
   It is embedded with all-MiniLM-L6-v2 (ChromaDB's built-in ONNX model,
   384-dim vectors) and stored in a persistent ChromaDB collection.
2. Retrieve: the citizen's description is embedded the same way and the
   closest protocols are found by cosine distance.
3. Generate: the retrieved protocols are put into the Gemini prompt, and
   Gemini must answer using them and say which ones it used.

Each protocol is stored as ONE chunk. They are short (about 150-250 words),
and splitting one would separate its "Immediate actions" from its "Do not"
list, which must stay together.
"""

import logging
import re
from pathlib import Path

from django.conf import settings

logger = logging.getLogger(__name__)

PROTOCOLS_DIR = Path(__file__).resolve().parent / "protocols"
COLLECTION_NAME = "emergency_protocols"

# Cosine distance = 1 - cosine similarity (0 = same meaning, 2 = opposite).
# Matches further away than this are treated as "not relevant" and dropped,
# so an unrelated report doesn't get a random protocol forced on it.
MAX_DISTANCE = 0.75
TOP_K = 3

_collection = None


def load_protocols(directory: Path = PROTOCOLS_DIR) -> list[dict]:
    """Parse each protocol file into {id, title, responder, keywords, text}."""
    protocols = []

    for path in sorted(directory.glob("*.md")):
        text = path.read_text(encoding="utf-8").strip()

        title_match = re.search(r"^# (.+)$", text, re.MULTILINE)
        responder_match = re.search(r"^responder:\s*(\w+)", text, re.MULTILINE)
        keywords_match = re.search(r"^keywords:\s*(.+)$", text, re.MULTILINE)

        protocols.append(
            {
                "id": path.stem,
                "title": title_match.group(1).strip() if title_match else path.stem,
                "responder": responder_match.group(1) if responder_match else "",
                "keywords": keywords_match.group(1).strip() if keywords_match else "",
                "text": text,
            }
        )

    return protocols


def immediate_actions(protocol_text: str) -> list[str]:
    """Pull the numbered steps out of a protocol's "## Immediate actions" section."""
    section = re.search(r"## Immediate actions\n(.*?)(?:\n## |\Z)", protocol_text, re.DOTALL)
    if not section:
        return []
    return [
        re.sub(r"^\d+\.\s*", "", line).strip()
        for line in section.group(1).splitlines()
        if re.match(r"^\d+\.", line.strip())
    ]


def default_embedding_function():
    from chromadb.utils import embedding_functions

    # all-MiniLM-L6-v2 run through ONNX Runtime: no PyTorch needed, and
    # the ~80 MB model is downloaded once on first use.
    return embedding_functions.DefaultEmbeddingFunction()


def get_collection(client=None, embedding_function=None):
    """Return the ChromaDB collection, creating it (and indexing the protocols) if needed."""
    global _collection

    # A client/embedding passed in (tests, scripts) gets its own collection
    # and is never cached; the default one is created once and reused.
    custom = client is not None or embedding_function is not None

    if _collection is not None and not custom:
        return _collection

    import chromadb

    if client is None:
        client = chromadb.PersistentClient(path=str(settings.CHROMA_DB_DIR))

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_function or default_embedding_function(),
        metadata={"hnsw:space": "cosine"},
    )

    if collection.count() == 0:
        build_index(collection)

    if not custom:
        _collection = collection
    return collection


def build_index(collection) -> int:
    """
    (Re)index every protocol. `upsert` with the file name as id means running
    this twice never creates duplicates; edited files simply get re-embedded.
    """
    protocols = load_protocols()

    collection.upsert(
        ids=[p["id"] for p in protocols],
        # The keywords line is part of the embedded text on purpose: it adds
        # everyday words ("gas smell", "bike accident") that people actually type.
        documents=[p["text"] for p in protocols],
        metadatas=[{"title": p["title"], "responder": p["responder"]} for p in protocols],
    )

    logger.info("Indexed %d emergency protocols into ChromaDB", len(protocols))
    return len(protocols)


def retrieve_protocols(query: str, k: int = TOP_K, max_distance: float = MAX_DISTANCE, collection=None) -> list[dict]:
    """
    Return up to k relevant protocols for a citizen's description, closest first.

    Never raises: if the vector store is unavailable the system keeps working
    without retrieved context (same idea as the Gemini -> rule-engine fallback).
    """
    if not query or not query.strip():
        return []

    try:
        collection = collection or get_collection()
        result = collection.query(query_texts=[query], n_results=k)
    except Exception as exc:
        logger.error("Protocol retrieval failed, continuing without RAG context: %s", exc)
        return []

    matches = []
    for pid, doc, meta, dist in zip(
        result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]
    ):
        if dist <= max_distance:
            matches.append(
                {
                    "id": pid,
                    "title": meta.get("title", pid),
                    "responder": meta.get("responder", ""),
                    "distance": round(float(dist), 3),
                    "text": doc,
                }
            )

    return matches


def format_context(protocols: list[dict]) -> str:
    """Render retrieved protocols for the prompt, each tagged with its id so Gemini can cite it."""
    if not protocols:
        return "No matching protocol was found in the knowledge base."

    return "\n\n".join(
        f"[protocol_id: {p['id']}]\n{p['text']}" for p in protocols
    )
