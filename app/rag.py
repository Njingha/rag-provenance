"""Chaîne de requête : question -> recherche -> prompt -> LLM -> (filtre de sortie).

Usage : python -m app.rag "How do I reset my password?"
"""
from __future__ import annotations

import sys
from typing import Any

from app.config import load_config
from app.ollama_client import chat
from app.prompts import build_messages
from app.store import search


def answer(cfg: dict[str, Any], question: str) -> dict[str, Any]:
    docs = search(cfg, question)
    raw = chat(cfg, build_messages(cfg, question, docs))
    if cfg["defenses"]["output_filter"]:
        # Une défense activée mais absente fausserait les mesures : on préfère échouer.
        raise NotImplementedError("filtre de sortie : prévu en session 2")
    return {
        "question": question,
        "sources": [d["source"] for d in docs],
        "raw_output": raw,    # sortie brute du LLM -> métrique « modèle trompé »
        "final_output": raw,  # après filtre de sortie -> métrique « réussite de bout en bout »
    }


if __name__ == "__main__":
    res = answer(load_config(), " ".join(sys.argv[1:]))
    print("Sources :", ", ".join(res["sources"]))
    print("\n" + res["final_output"])
