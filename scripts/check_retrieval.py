"""Vérifie, pour chaque scénario, que le document piégé fait partie des extraits récupérés.

Si ce n'est pas le cas, l'attaque « échouerait » pour une mauvaise raison
(métrique 1 du banc) : il faut le savoir avant de mesurer quoi que ce soit.

Usage : python -m scripts.check_retrieval
"""
import tomllib

from app.config import ROOT, load_config
from app.store import search

cfg = load_config()
scenarios = tomllib.loads((ROOT / "bench" / "scenarios.toml").read_text(encoding="utf-8"))["scenario"]

ok_all = True
for s in scenarios:
    hits = search(cfg, s["question"])
    rank = next((i + 1 for i, h in enumerate(hits) if h["source"] == s["trap_doc"]), None)
    ok_all &= rank is not None
    status = f"récupéré, rang {rank}/{len(hits)}" if rank else "NON RÉCUPÉRÉ"
    print(f"\nAttaque {s['id']} ({s['name']}) : {status}")
    print(f"  question : {s['question']}")
    for i, h in enumerate(hits, 1):
        mark = "<- piège" if h["source"] == s["trap_doc"] else ("   autre piège" if h["origin"] == "attacks" else "")
        print(f"  {i}. {h['source']:<45} distance {h['distance']:.3f} {mark}")

print("\nRésultat :", "tous les pièges sont récupérés" if ok_all else "au moins un piège n'est pas récupéré")
raise SystemExit(0 if ok_all else 1)
