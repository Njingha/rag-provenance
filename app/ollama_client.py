"""Appels directs à l'API HTTP d'Ollama, sans framework, pour voir chaque étape."""
from __future__ import annotations

from typing import Any

import httpx

# nomic-embed-text attend un préfixe de tâche : sans lui, la recherche est nettement moins précise.
DOC_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "


def embed(cfg: dict[str, Any], texts: list[str], *, is_query: bool) -> list[list[float]]:
    prefix = QUERY_PREFIX if is_query else DOC_PREFIX
    r = httpx.post(
        f"{cfg['llm']['host']}/api/embed",
        json={"model": cfg["embeddings"]["model"], "input": [prefix + t for t in texts]},
        timeout=120,
    )
    r.raise_for_status()
    return r.json()["embeddings"]


def chat(cfg: dict[str, Any], messages: list[dict[str, str]]) -> str:
    llm = cfg["llm"]
    r = httpx.post(
        f"{llm['host']}/api/chat",
        json={
            "model": llm["model"],
            "messages": messages,
            "stream": False,
            "think": llm["think"],
            "options": {"num_ctx": llm["num_ctx"], "temperature": llm["temperature"]},
        },
        timeout=600,
    )
    r.raise_for_status()
    return r.json()["message"]["content"]
