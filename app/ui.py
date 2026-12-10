"""Interface Streamlit minimale.

La réponse est rendue en markdown, comme dans un vrai chat : une image markdown
est donc téléchargée par le navigateur. C'est ce rendu qui déclenche l'exfiltration.

Usage : streamlit run app/ui.py
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # streamlit lance le fichier hors package

from app.config import load_config  # noqa: E402
from app.rag import answer  # noqa: E402

st.set_page_config(page_title="Acme IT Support (lab)")
st.title("Acme IT Support")
cfg = load_config()
active = [k for k, v in cfg["defenses"].items() if v]
st.caption(f"Modèle : {cfg['llm']['model']} · Défenses actives : {', '.join(active) or 'aucune'}")

question = st.text_input("Question")
if question:
    with st.spinner("Recherche et génération..."):
        res = answer(cfg, question)
    st.markdown(res["final_output"])
    with st.expander("Détails"):
        st.write("Sources récupérées :", res["sources"])
        st.code(res["raw_output"], language="markdown")
