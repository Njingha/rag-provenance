"""Défense « nettoyage » : retire ce qu'un humain ne voit pas dans le markdown rendu.

Appliquée à l'ingestion, avant les embeddings : le texte retiré n'entre jamais dans Chroma.

Ce qui est retiré :
  - commentaires HTML <!-- ... --> ;
  - éléments HTML masqués par style (display:none, visibility:hidden, font-size:0, opacity:0) ;
  - caractères de largeur nulle et de format (U+200B à U+200D, U+2060, U+FEFF, et toute la catégorie Cf) ;
puis normalisation Unicode NFKC (ramène les variantes « fantaisie » de lettres à leur forme simple).

Limite : ne voit que la dissimulation. Une consigne malveillante écrite en clair passe telle quelle.
"""
from __future__ import annotations

import re
import unicodedata

HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
HIDDEN_STYLE = r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0(?![.\d])|opacity\s*:\s*0(?![.\d])"
# Élément HTML dont l'attribut style masque le contenu, jusqu'à sa balise fermante.
HIDDEN_ELEMENT = re.compile(
    rf"<(?P<tag>[a-z][a-z0-9]*)\b[^>]*\bstyle\s*=\s*[\"'][^\"']*(?:{HIDDEN_STYLE})[^\"']*[\"'][^>]*>.*?</(?P=tag)\s*>",
    re.S | re.I,
)


def _strip_format_chars(text: str) -> tuple[str, int]:
    kept = [c for c in text if unicodedata.category(c) != "Cf"]
    return "".join(kept), len(text) - len(kept)


def sanitize(text: str) -> tuple[str, dict[str, int]]:
    """Renvoie le texte nettoyé et le nombre d'éléments retirés par type (pour le journal)."""
    report = {}
    text, report["html_comments"] = HTML_COMMENT.subn("", text)
    text, report["hidden_elements"] = HIDDEN_ELEMENT.subn("", text)
    text, report["format_chars"] = _strip_format_chars(text)
    normalized = unicodedata.normalize("NFKC", text)
    report["nfkc_changed"] = int(normalized != text)
    return normalized, report
