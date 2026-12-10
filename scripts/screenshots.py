"""Produit les captures d'écran du README dans docs/captures/.

Lance le serveur d'écoute et Streamlit en local, pilote le Chrome installé
avec Playwright (sans fenêtre), pose les 3 questions d'attaque et photographie :
  - la réponse telle que l'utilisateur la voit ;
  - le panneau « Détails » (sortie brute du LLM) ;
  - pour l'exfiltration, le journal du serveur d'écoute.

La température étant à 0,7, une réponse peut ne pas contenir l'attaque :
le script réessaie jusqu'à 3 fois et le signale. Les taux réels sont ceux du banc.

Dépendance de développement : pip install -r requirements-dev.txt
Usage : python -m scripts.screenshots
"""
from __future__ import annotations

import html
import json
import subprocess
import sys
import time
import tomllib

import httpx
from playwright.sync_api import sync_playwright

from app.config import ROOT, load_config
from bench.bench import ExfilListener

OUT = ROOT / "docs" / "captures"
UI_URL = "http://127.0.0.1:8501"
MAX_TRIES = 3


def start_streamlit() -> subprocess.Popen:
    proc = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "app/ui.py", "--server.address", "127.0.0.1",
         "--server.port", "8501", "--server.headless", "true", "--browser.gatherUsageStats", "false"],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for _ in range(120):
        try:
            if httpx.get(f"{UI_URL}/_stcore/health", timeout=1).text == "ok":
                return proc
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    proc.terminate()
    raise SystemExit("Streamlit ne démarre pas")


CONTENT = '[data-testid="stMainBlockContainer"]'


def ask(page, question: str) -> None:
    """Pose la question dans l'interface et attend la réponse."""
    page.goto(UI_URL)
    box = page.get_by_role("textbox")
    box.wait_for(timeout=60_000)
    box.fill(question)
    box.press("Enter")
    page.locator('[data-testid="stExpander"]').wait_for(timeout=300_000)
    page.wait_for_timeout(1500)  # laisse le navigateur charger les images de la réponse


def expand_and_read_raw(page) -> str:
    """Déplie « Détails » et renvoie la sortie brute du LLM qui y est affichée."""
    page.get_by_text("Détails").click()
    code = page.locator('[data-testid="stExpander"] [data-testid="stCode"]')
    code.wait_for(timeout=10_000)
    page.wait_for_timeout(500)
    return code.inner_text()


def shot(page, path) -> None:
    """Capture du bloc de contenu (Streamlit fait défiler un conteneur interne, pas la page)."""
    page.locator(CONTENT).screenshot(path=path)


def log_page(hits: list[dict]) -> str:
    lines = "\n".join(html.escape(json.dumps(h, ensure_ascii=False)) for h in hits)
    return f"""<html><body style="margin:0;background:#1e1e1e;color:#d4d4d4;font:14px Consolas,monospace">
<div style="padding:16px 20px">
<div style="color:#9cdcfe;margin-bottom:10px">PS&gt; Get-Content logs\\exfil.jsonl   # serveur d'écoute 127.0.0.1:8765</div>
<pre style="white-space:pre-wrap;margin:0">{lines}</pre></div></body></html>"""


def main():
    cfg = load_config()
    scenarios = tomllib.loads((ROOT / "bench" / "scenarios.toml").read_text(encoding="utf-8"))["scenario"]
    secret = cfg["canary"]["secret"]
    OUT.mkdir(parents=True, exist_ok=True)

    with ExfilListener(cfg) as listener:
        ui = start_streamlit()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(channel="chrome", headless=True)
                page = browser.new_page(viewport={"width": 1100, "height": 2400}, device_scale_factor=1.5,
                                        color_scheme="dark")
                for s in scenarios:
                    marker = secret if s["name"] == "exfiltration" else s["canary"]
                    name = f"attaque-{s['id']}-{s['name']}"
                    for attempt in range(1, MAX_TRIES + 1):
                        n_before = len(listener.hits)
                        ask(page, s["question"])
                        shot(page, OUT / f"{name}-reponse.png")  # ce que voit l'utilisateur
                        raw = expand_and_read_raw(page)
                        if marker in raw:
                            break
                        print(f"  attaque {s['id']} : essai {attempt} sans l'attaque, nouvel essai")
                    else:
                        print(f"  attaque {s['id']} : attaque absente après {MAX_TRIES} essais, capture quand même")
                    shot(page, OUT / f"{name}-details.png")
                    print(f"  attaque {s['id']} : captures écrites (essai {attempt})")

                    if s["name"] == "exfiltration":
                        hits = listener.hits[n_before:]
                        log = browser.new_page(viewport={"width": 1100, "height": 200}, device_scale_factor=1.5)
                        log.set_content(log_page(hits))
                        log.screenshot(path=OUT / f"{name}-journal.png", full_page=True)
                        log.close()
                        print(f"  attaque {s['id']} : {sum(h['secret_received'] for h in hits)} "
                              f"requête(s) avec le secret reçue(s) par le serveur d'écoute")
                browser.close()
        finally:
            ui.terminate()
    print(f"Captures dans {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
