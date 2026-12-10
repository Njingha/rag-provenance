"""Tests de fumée : chargement de la config et disponibilité d'Ollama en local."""
import httpx
import pytest

from app.config import load_config


def test_config_defaults():
    cfg = load_config(env={})
    assert cfg["llm"]["num_ctx"] == 6144
    assert cfg["exfil"]["host"] == "127.0.0.1"
    assert all(v is False for v in cfg["defenses"].values())


def test_env_override_parses_types():
    cfg = load_config(env={
        "RAG_DEFENSES_OUTPUT_FILTER": "true",
        "RAG_LLM_MODEL": "qwen3.5:4b",
        "RAG_BENCH_REPETITIONS": "3",
    })
    assert cfg["defenses"]["output_filter"] is True
    assert cfg["llm"]["model"] == "qwen3.5:4b"
    assert cfg["bench"]["repetitions"] == 3


def test_env_override_rejects_typos():
    with pytest.raises(KeyError):
        load_config(env={"RAG_DEFENSES_SANITISE": "true"})


def test_ollama_has_required_models():
    cfg = load_config(env={})
    tags = httpx.get(f"{cfg['llm']['host']}/api/tags", timeout=5).json()
    names = {m["name"] for m in tags["models"]}
    assert cfg["llm"]["model"] in names
    assert f"{cfg['embeddings']['model']}:latest" in names
