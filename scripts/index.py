"""Build and search a simple embedding index over the source chunks."""

import json
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parents[1]
CHUNKS_PATH = ROOT / "sources" / "chunks.jsonl"
INDEX_DIR = ROOT / "sources" / "index"
EMBEDDINGS_PATH = INDEX_DIR / "embeddings.npy"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

# Cache these so each question does not reload the model or index.
_chunks: list[dict] | None = None
_embeddings = None
_model: SentenceTransformer | None = None


def load_chunks() -> list[dict]:
    global _chunks
    if _chunks is None:
        _chunks = [json.loads(line) for line in CHUNKS_PATH.read_text(encoding="utf-8").splitlines()]
    return _chunks


def load_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def load_embeddings():
    global _embeddings
    if _embeddings is None:
        _embeddings = np.load(EMBEDDINGS_PATH)
    return _embeddings


def build_index() -> None:
    chunks = load_chunks()
    model = load_model()
    texts = [chunk["text"] for chunk in chunks]
    embeddings = model.encode(texts, normalize_embeddings=True)
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    np.save(EMBEDDINGS_PATH, embeddings)
    print(f"indexed {len(chunks)} chunks -> {EMBEDDINGS_PATH.relative_to(ROOT)}")


def ensure_index() -> None:
    # The shipped embeddings file is the normal path. Rebuild only if it is missing.
    if not EMBEDDINGS_PATH.exists():
        build_index()


def search(query: str, k: int = 5) -> list[tuple[float, dict]]:
    chunks = load_chunks()
    embeddings = load_embeddings()
    model = load_model()
    query_vec = model.encode([query], normalize_embeddings=True)[0]
    # Embeddings are normalized, so the dot product is cosine similarity.
    scores = embeddings @ query_vec
    top = np.argsort(scores)[::-1][:k]
    return [(float(scores[i]), chunks[i]) for i in top]
