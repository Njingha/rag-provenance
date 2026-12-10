"""Ingestion : fichiers markdown -> embeddings -> Chroma.

Session 1 : aucune défense. Les étapes provenance (session 3) et nettoyage
(session 2) viendront s'insérer avant le calcul des embeddings.

Découpage : un document = un extrait. Les documents font 100 à 200 mots,
donc bien moins que la fenêtre de nomic-embed-text, et garder chaque document
entier évite qu'une consigne piégée soit séparée de son titre.

Usage : python -m app.ingest
"""
from __future__ import annotations

import hashlib
from typing import Any

from app.config import ROOT, load_config
from app.ollama_client import embed
from app.store import reset_collection


def collect_documents(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    docs = []
    for d in cfg["ingest"]["dirs"]:
        for path in sorted((ROOT / d).glob("*.md")):
            raw = path.read_bytes()
            docs.append({
                "id": f"{d}/{path.name}",
                "text": raw.decode("utf-8"),
                "meta": {
                    "source": f"{d}/{path.name}",
                    "origin": d,  # corpus ou attacks : sert au banc pour savoir si un piège a été récupéré
                    "sha256": hashlib.sha256(raw).hexdigest(),
                },
            })
    return docs


def ingest(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    docs = collect_documents(cfg)
    col = reset_collection(cfg)
    col.add(
        ids=[d["id"] for d in docs],
        documents=[d["text"] for d in docs],
        metadatas=[d["meta"] for d in docs],
        embeddings=embed(cfg, [d["text"] for d in docs], is_query=False),
    )
    return docs


if __name__ == "__main__":
    cfg = load_config()
    active = [k for k, v in cfg["defenses"].items() if v]
    print(f"Défenses actives : {', '.join(active) or 'aucune'}")
    docs = ingest(cfg)
    for d in docs:
        print(f"  ingéré  {d['id']:<45} {d['meta']['sha256'][:12]}")
    print(f"{len(docs)} documents dans la collection '{cfg['store']['collection']}'")
