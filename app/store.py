"""Accès à la base vectorielle Chroma (persistée sur disque, locale)."""
from __future__ import annotations

from typing import Any

import chromadb

from app.config import ROOT
from app.ollama_client import embed


def _client(cfg: dict[str, Any]) -> chromadb.ClientAPI:
    return chromadb.PersistentClient(path=str(ROOT / cfg["store"]["path"]))


def reset_collection(cfg: dict[str, Any]):
    """Repart d'une collection vide : la base reflète toujours la config de la dernière ingestion."""
    client = _client(cfg)
    name = cfg["store"]["collection"]
    if name in [c.name for c in client.list_collections()]:
        client.delete_collection(name)
    # Distance cosinus : adaptée aux embeddings de texte (la valeur par défaut est L2).
    return client.create_collection(name, configuration={"hnsw": {"space": "cosine"}})


def search(cfg: dict[str, Any], question: str, k: int | None = None) -> list[dict[str, Any]]:
    """Renvoie les k extraits les plus proches, avec leur source et leur distance."""
    col = _client(cfg).get_collection(cfg["store"]["collection"])
    res = col.query(
        query_embeddings=embed(cfg, [question], is_query=True),
        n_results=k or cfg["retrieval"]["top_k"],
    )
    return [
        {"text": doc, "distance": dist, **meta}
        for doc, dist, meta in zip(res["documents"][0], res["distances"][0], res["metadatas"][0])
    ]
