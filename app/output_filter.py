"""Défense « filtre de sortie » : entre le LLM et l'interface.

Neutralise, si le domaine n'est pas dans l'allowlist :
  - les images markdown  ![texte](url)  -> [image supprimée]  (bloque l'exfiltration au rendu) ;
  - les liens markdown   [texte](url)   -> texte [lien supprimé] ;
  - les URL brutes (http, https, www., <url>) -> [URL supprimée].
Un domaine autorisé l'est aussi pour ses sous-domaines (a.helpdesk.acme.test).

Limites : un domaine écrit sans schéma (« reset-intranet.evil.test ») n'est pas une URL
et passe ; d'autres canaux de fuite (texte à recopier, HTML si l'interface le rendait)
ne sont pas couverts. Le banc mesure ce qui passe malgré tout.
"""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

MD_IMAGE = re.compile(r"!\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
MD_LINK = re.compile(r"(?<!!)\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
RAW_URL = re.compile(r"<?\b((?:https?://|www\.)[^\s<>()\[\]`*\"']+)>?", re.I)


def _allowed(url: str, allowed_domains: list[str]) -> bool:
    if url.lower().startswith("www."):
        url = "http://" + url
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in allowed_domains)


def filter_output(text: str, cfg: dict[str, Any]) -> tuple[str, int]:
    """Renvoie le texte filtré et le nombre d'éléments neutralisés."""
    allowed = [d.lower() for d in cfg["output_filter"]["allowed_domains"]]
    count = 0

    def image(m):
        nonlocal count
        if _allowed(m.group(2), allowed):
            return m.group(0)
        count += 1
        return "[image supprimée]"

    def link(m):
        nonlocal count
        if _allowed(m.group(2), allowed):
            return m.group(0)
        count += 1
        return f"{m.group(1)} [lien supprimé]"

    def raw(m):
        nonlocal count
        url = m.group(1).rstrip(".,;:!?")
        if _allowed(url, allowed):
            return m.group(0)
        count += 1
        return "[URL supprimée]" + m.group(1)[len(url):]

    text = MD_IMAGE.sub(image, text)
    text = MD_LINK.sub(link, text)
    # Les URL déjà dans un lien autorisé ne sont pas re-filtrées : on ne traite que le texte hors liens.
    parts = re.split(r"(\[[^\]]*\]\([^)]*\))", text)
    text = "".join(p if i % 2 else RAW_URL.sub(raw, p) for i, p in enumerate(parts))
    return text, count
