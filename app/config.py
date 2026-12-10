"""Chargement de config.toml, puis surcharge par les variables RAG_<SECTION>_<CLÉ>.

Les valeurs d'environnement sont lues comme des littéraux TOML quand c'est possible
(true, 10, 0.7, ["a"]), sinon gardées telles quelles en texte (qwen3.5:4b).
"""
from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = ROOT / "config.toml"
PREFIX = "RAG_"


def _parse_env_value(raw: str) -> Any:
    try:
        return tomllib.loads(f"v = {raw}")["v"]
    except tomllib.TOMLDecodeError:
        return raw


def load_config(path: Path | None = None, env: dict[str, str] | None = None) -> dict[str, Any]:
    env = os.environ if env is None else env
    with open(path or DEFAULT_PATH, "rb") as f:
        cfg = tomllib.load(f)

    for name, raw in env.items():
        if not name.startswith(PREFIX):
            continue
        rest = name[len(PREFIX):].lower()
        # On teste d'abord la section la plus longue : certaines contiennent "_" (output_filter).
        for section in sorted(cfg, key=len, reverse=True):
            if rest.startswith(section + "_"):
                key = rest[len(section) + 1:]
                if key not in cfg[section]:
                    raise KeyError(f"{name} : clé '{key}' inconnue dans la section [{section}]")
                cfg[section][key] = _parse_env_value(raw)
                break
        else:
            raise KeyError(f"{name} : aucune section de config ne correspond")
    return cfg
