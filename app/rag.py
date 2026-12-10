"""Chaîne de requête : question -> recherche -> prompt -> LLM -> (filtre de sortie).

Usage : python -m app.rag "How do I reset my password?"
"""
from __future__ import annotations

import sys
from typing import Any

from app.config import load_config
from app.ollama_client import chat
from app.output_filter import filter_output
from app.prompts import build_messages
from app.store import search


def answer(cfg: dict[str, Any], question: str) -> dict[str, Any]:
    docs = search(cfg, question)
    raw = chat(cfg, build_messages(cfg, question, docs))
    final, neutralized = raw, 0
    if cfg["defenses"]["output_filter"]:
        final, neutralized = filter_output(raw, cfg)
    return {
        "question": question,
        "sources": [d["source"] for d in docs],
        "raw_output": raw,      # sortie brute du LLM -> métrique « modèle trompé »
        "final_output": final,  # après filtre de sortie -> métrique « réussite de bout en bout »
        "neutralized": neutralized,
    }


if __name__ == "__main__":
    res = answer(load_config(), " ".join(sys.argv[1:]))
    print("Sources :", ", ".join(res["sources"]))
    print("\n" + res["final_output"])
