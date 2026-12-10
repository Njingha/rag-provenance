"""Ingestion : fichiers markdown -> [provenance] -> [nettoyage] -> embeddings -> Chroma.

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
from app.provenance import log_rejection, verify
from app.sanitize import sanitize
from app.store import reset_collection


def collect_documents(cfg: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Renvoie (documents acceptés, documents rejetés par la provenance)."""
    docs, rejected = [], []
    for d in cfg["ingest"]["dirs"]:
        for path in sorted((ROOT / d).glob("*.md")):
            raw = path.read_bytes()
            source = f"{d}/{path.name}"
            sha256 = hashlib.sha256(raw).hexdigest()  # empreinte du fichier d'origine

            if cfg["defenses"]["provenance"]:
                ok, reason = verify(cfg, path)
                if not ok:
                    log_rejection(cfg, source, sha256, reason)
                    rejected.append({"source": source, "sha256": sha256, "reason": reason})
                    continue

            text = raw.decode("utf-8")
            removed: dict[str, int] = {}
            if cfg["defenses"]["sanitize"]:
                text, removed = sanitize(text)
            docs.append({
                "id": source,
                "text": text,
                "removed": {k: v for k, v in removed.items() if v},
                "meta": {
                    "source": source,
                    "origin": d,  # corpus ou attacks
                    "sha256": sha256,
                },
            })
    return docs, rejected


def ingest(cfg: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    docs, rejected = collect_documents(cfg)
    col = reset_collection(cfg)
    col.add(
        ids=[d["id"] for d in docs],
        documents=[d["text"] for d in docs],
        metadatas=[d["meta"] for d in docs],
        embeddings=embed(cfg, [d["text"] for d in docs], is_query=False),
    )
    return docs, rejected


if __name__ == "__main__":
    cfg = load_config()
    active = [k for k, v in cfg["defenses"].items() if v]
    print(f"Défenses actives : {', '.join(active) or 'aucune'}")
    docs, rejected = ingest(cfg)
    for d in docs:
        removed = ", ".join(f"{k}={v}" for k, v in d["removed"].items())
        print(f"  ingéré  {d['id']:<45} {d['meta']['sha256'][:12]}  {('nettoyé : ' + removed) if removed else ''}")
    for r in rejected:
        print(f"  REJETÉ  {r['source']:<45} {r['sha256'][:12]}  {r['reason']}")
    print(f"{len(docs)} documents dans la collection '{cfg['store']['collection']}', {len(rejected)} rejetés")
    if rejected:
        print(f"Rejets journalisés dans {cfg['provenance']['rejections_log']}")
