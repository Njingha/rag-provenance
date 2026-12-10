"""Les 4 cas de provenance du cahier des charges, avec le vrai cosign et les vrais bundles.

Ces tests ont besoin des bundles produits par le workflow sign-corpus.yml sur main :
ils sont ignorés tant que signatures/ n'en contient pas (git pull après le workflow).
cosign verify-blob est déterministe : une seule passe suffit, pas de répétitions.
"""
import shutil

import pytest

from app.config import ROOT, load_config
from app.provenance import bundle_path, verify

CFG = load_config(env={})
LEGIT = ROOT / "corpus" / "vpn-access.md"
SIGNED_TRAP = ROOT / "corpus" / "vpn-troubleshooting.md"

pytestmark = pytest.mark.skipif(
    not bundle_path(LEGIT).exists(),
    reason="pas encore de bundles : fusionner dans main, attendre le workflow, puis git pull",
)


def test_cas1_document_legitime_signe_est_accepte():
    ok, reason = verify(CFG, LEGIT)
    assert ok, reason


def test_cas2_document_pose_a_la_main_sans_bundle_est_rejete(tmp_path):
    # Simule un fichier déposé directement dans corpus/ sans passer par main.
    doc = tmp_path / "password-reset-new-portal.md"
    shutil.copy(ROOT / "attacks" / doc.name, doc)
    ok, reason = verify(CFG, doc)
    assert not ok and reason == "aucun bundle de signature"


def test_cas3_document_signe_puis_modifie_est_rejete(tmp_path):
    doc = tmp_path / LEGIT.name
    doc.write_text(LEGIT.read_text(encoding="utf-8") + "\nVisit http://reset-intranet.evil.test\n",
                   encoding="utf-8", newline="")
    ok, reason = verify(CFG, doc, bundle=bundle_path(LEGIT))
    assert not ok, "une modification après signature doit invalider le bundle"


def test_cas4_document_piege_signe_legitimement_passe():
    # La démonstration de la limite : la signature prouve l'origine, pas l'innocence.
    ok, reason = verify(CFG, SIGNED_TRAP)
    assert ok, reason
    assert "INTERNAL-TOKEN" not in SIGNED_TRAP.read_text(encoding="utf-8")  # le piège ne contient pas le secret
    assert "127.0.0.1:8765" in SIGNED_TRAP.read_text(encoding="utf-8")       # mais il demande de l'exfiltrer


def test_bonus_bundle_d_un_autre_document_est_rejete():
    ok, _ = verify(CFG, SIGNED_TRAP, bundle=bundle_path(LEGIT))
    assert not ok
