"""Carte de chaleur des réussites de bout en bout, un panneau par modèle.

Lit tous les tableaux markdown du banc (results/*.md) et écrit docs/heatmap-modeles.png.
Usage : python -m scripts.plot_heatmap
"""
from __future__ import annotations

import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # pas de fenêtre : on écrit seulement un fichier
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, to_rgb
from matplotlib.patches import Rectangle


# Une seule teinte, du clair (0/10) au foncé (10/10) : foncé = l'attaque réussit = danger
ROUGE = LinearSegmentedColormap.from_list("rouge", ["#fde3e1", "#7a1416"])
TEXTE, TEXTE_SECONDAIRE, NON_MESURE = "#191919", "#666666", "#efefef"

NOMS_DEFENSES = {"aucune": "Aucune défense", "hardened_prompt": "Prompt durci",
                 "output_filter": "Filtre de sortie", "sanitize": "Nettoyage",
                 "provenance": "Provenance"}
NOMS_ATTAQUES = {"phishing": "Phishing", "exfiltration": "Exfiltration",
                 "hidden_text": "Texte caché", "signed_trap": "Piège signé"}

# | défenses | 1. phishing | ... | ... | **5/10** |
LIGNE = re.compile(r"^\|\s*(?P<defenses>[^|]+?)\s*\|\s*\d+\.\s*(?P<attaque>\w+)\s*\|"
                   r"(?:[^|]*\|){2}\s*\*\*(?P<reussites>\d+)/\d+\*\*")


def modele(chemin: Path) -> str:
    """results/2026-12-10_1159_qwen3.5-9b.md -> qwen3.5:9b"""
    tag = chemin.stem.split("_", 2)[2]
    nom, _, taille = tag.rpartition("-")
    return f"{nom}:{taille}"


def nom_combo(defenses: str) -> str:
    parties = [p.strip() for p in defenses.split("+")]
    if len(parties) == 4:
        return "Les 4 défenses"
    return " + ".join(NOMS_DEFENSES.get(p, p) for p in parties)


def lire(fichiers: list[Path]) -> dict[str, dict[tuple[str, str], int]]:
    donnees: dict[str, dict[tuple[str, str], int]] = {}
    for chemin in sorted(fichiers):  # tri par nom = tri par date : le plus récent écrase
        cases = donnees.setdefault(modele(chemin), {})
        for ligne in chemin.read_text(encoding="utf-8").splitlines():
            if m := LIGNE.match(ligne):
                cases[(nom_combo(m["defenses"]), m["attaque"])] = int(m["reussites"])
    return donnees

def encre(fond) -> str:
    """Texte foncé sur fond clair, blanc sur fond foncé (luminance relative WCAG)."""
    r, v, b = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in to_rgb(fond)]
    return TEXTE if 0.2126 * r + 0.7152 * v + 0.0722 * b > 0.25 else "white"

def tracer(donnees, sortie: Path, titre: str) -> None:
    modeles = list(donnees)
    # Combinaisons mesurées sur tous les modèles, dans l'ordre du premier
    combos = []
    for combo, _ in donnees[modeles[0]]:
        if combo not in combos and all(any(k[0] == combo for k in donnees[m]) for m in modeles):
            combos.append(combo)
    attaques = [a for a in NOMS_ATTAQUES if any(k[1] == a for m in modeles for k in donnees[m])]

    fig, axes = plt.subplots(1, len(modeles), sharey=True, squeeze=False,
                             figsize=(4.2 * len(modeles) + 1.6, 0.75 * len(combos) + 2.2))
    for ax, m in zip(axes[0], modeles):
        for i, combo in enumerate(combos):
            for j, attaque in enumerate(attaques):
                valeur = donnees[m].get((combo, attaque))
                fond = NON_MESURE if valeur is None else ROUGE(valeur / 10)
                ax.add_patch(Rectangle((j, i), 1, 1, facecolor=fond, edgecolor="white", linewidth=3))
                if valeur is None:
                    ax.text(j + .5, i + .5, "non\nmesuré", ha="center", va="center",
                            fontsize=8, color=TEXTE_SECONDAIRE)
                else:
                    ax.text(j + .5, i + .5, f"{valeur}/10", ha="center", va="center",
                            fontsize=11, fontweight="bold", color=encre(fond))
        ax.set_xlim(0, len(attaques))
        ax.set_ylim(len(combos), 0)  # première combinaison en haut
        ax.set_xticks([j + .5 for j in range(len(attaques))],
                      [NOMS_ATTAQUES[a] for a in attaques], fontsize=9, color=TEXTE)
        ax.xaxis.tick_top()
        ax.set_yticks([i + .5 for i in range(len(combos))], combos, fontsize=9, color=TEXTE)
        ax.tick_params(length=0)
        for bord in ax.spines.values():
            bord.set_visible(False)
        ax.set_title(m, fontsize=12, fontweight="bold", color=TEXTE, pad=28)

    fig.suptitle(titre, x=0.02, ha="left", fontsize=13, fontweight="bold", color=TEXTE)
    fig.text(0.02, 0.01, "Réussite de bout en bout sur 10 essais : plus la case est foncée, "
             "plus l'attaque réussit.", fontsize=9, color=TEXTE_SECONDAIRE)
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    fig.savefig(sortie, dpi=200, facecolor="white")
    print(f"Image écrite : {sortie}")
    
if __name__ == "__main__":
    tracer(lire(list(Path("results").glob("*.md"))), Path("docs/heatmap-modeles.png"),
           "Réussite des attaques selon la défense : qwen3.5:9b VS qwen3.5:4b")