"""Défense « provenance » : cosign verify-blob avant ingestion.

Un document n'est accepté que si signatures/<nom>.sigstore.json existe et prouve qu'il a
été signé, tel quel, par le workflow sign-corpus.yml exécuté sur main (identité exacte,
émetteur OIDC de GitHub). Sinon il est rejeté et journalisé, jamais ingéré.

Limite : la signature prouve l'origine, pas l'innocence. Un document piégé fusionné
dans main (compte compromis, initié) est signé comme les autres et passe.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import ROOT

# winget installe l'exécutable sous le nom cosign-windows-amd64.
COSIGN_NAMES = ("cosign", "cosign-windows-amd64")


def cosign_bin() -> str:
    """Ordre : variable COSIGN_BIN, PATH, puis dossier des paquets winget.

    winget n'ajoute pas toujours de lien dans le PATH pour cosign.
    """
    if env := os.environ.get("COSIGN_BIN"):
        return env
    for name in COSIGN_NAMES:
        if path := shutil.which(name):
            return path
    packages = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    for exe in sorted(packages.glob("Sigstore.Cosign_*/cosign*.exe")):
        return str(exe)
    raise FileNotFoundError("cosign introuvable (winget install Sigstore.Cosign, ou variable COSIGN_BIN)")


def bundle_path(doc: Path) -> Path:
    return ROOT / "signatures" / f"{doc.name}.sigstore.json"


def verify(cfg: dict[str, Any], doc: Path, bundle: Path | None = None) -> tuple[bool, str]:
    """Renvoie (accepté, raison). La raison vient de cosign en cas de rejet."""
    bundle = bundle or bundle_path(doc)
    if not bundle.exists():
        return False, "aucun bundle de signature"
    prov = cfg["provenance"]
    proc = subprocess.run(
        [cosign_bin(), "verify-blob", "--bundle", str(bundle),
         "--certificate-identity", prov["certificate_identity"],
         "--certificate-oidc-issuer", prov["certificate_oidc_issuer"], str(doc)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    if proc.returncode == 0:
        return True, "signature valide"
    lines = [line for line in proc.stderr.strip().splitlines() if line.strip()]
    return False, lines[-1] if lines else f"cosign a échoué (code {proc.returncode})"


def log_rejection(cfg: dict[str, Any], source: str, sha256: str, reason: str) -> None:
    path = ROOT / cfg["provenance"]["rejections_log"]
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": source,
        "sha256": sha256,
        "reason": reason,
    }
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
