# -*- coding: utf-8 -*-
"""
Lance le VRAI serveur Amiin avec la VRAIE recherche documentaire, pour la
campagne de mesure du catalogue et du cache (`run_cache_campaign.py`).

Différence avec `run_server.py` : celui-là remplace Qdrant et Jina par du vide
pour que la simulation ne coûte rien. Ici c'est l'inverse — toute la question
est de savoir si Amiin RETROUVE une démarche par la recherche documentaire
quand elle n'est plus dans le catalogue du prompt. Qdrant, Jina et Claude sont
donc tous réels, et **la campagne consomme des crédits**.

Ce qui est neutralisé, et seulement cela :
  - l'authentification : un utilisateur de test fixe, sans PostgreSQL ni e-mail ;
  - le quota : mode mesure seule (`QUOTA_ENFORCE=0`), pour que la campagne ne
    soit pas coupée en cours de route. Le coût reste calculé et renvoyé.

Variables lues : ANTHROPIC_API_KEY, QDRANT_URL, QDRANT_API_KEY, JINA_API_KEY
(depuis .env), DEMARCHES_CATALOG_MODE, PROMPT_CACHE_TTL, PORT.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from dotenv import load_dotenv          # noqa: E402
load_dotenv(os.path.join(ROOT, ".env"))

# Mesure seule : le quota ne bloque personne, le coût est tout de même calculé.
os.environ["QUOTA_ENFORCE"] = "0"
# Sans clé JWT, l'import d'auth.py échoue ; aucune authentification réelle n'a
# lieu puisque la dépendance est remplacée ci-dessous.
os.environ.setdefault("JWT_SECRET_KEY", "campagne-cache-mesure-locale-32-car")

import uvicorn                          # noqa: E402
import amiin_api                         # noqa: E402

# Utilisateur de test : « campagne » n'est pas dans ADMIN_EMAILS, donc Amiin se
# comporte comme pour un compte ordinaire (un administrateur serait exempté de
# quota et pourrait suivre un autre chemin).
UTILISATEUR = {"sub": "campagne-cache", "email": "campagne@local.invalid"}

for dep in (amiin_api.get_current_user, amiin_api.chat_user):
    amiin_api.app.dependency_overrides[dep] = lambda: UTILISATEUR
if hasattr(amiin_api, "get_verified_user"):
    amiin_api.app.dependency_overrides[amiin_api.get_verified_user] = lambda: UTILISATEUR

# Pas de PostgreSQL ici. Sans ces remplacements, chaque requête tentait
# d'enregistrer son coût et imprimait une trace psycopg2 complète : c'est ce
# bruit qui a rempli le tuyau de sortie et bloqué le serveur à la première
# campagne. Le coût est lu dans l'événement « done », jamais en base.
# `amiin_api.usage_meter` EST le module `usage` (import ... as), donc le
# remplacer ici suffit pour les deux.
amiin_api.usage_meter.record = lambda user, kind, meter: None
amiin_api.usage_meter.used_today_usd = lambda user: 0.0
amiin_api.usage_meter.ensure_usage_schema = lambda: None


@amiin_api.app.get("/v1/campagne/config")
def _config():
    """Permet à la campagne de vérifier la configuration RÉELLEMENT chargée,
    au lieu de supposer que les variables d'environnement ont été prises."""
    return {
        "catalog_mode":     amiin_api._CATALOG_MODE,
        "cache_ttl":        amiin_api._CACHE_TTL,
        "cache_control":    amiin_api._CACHE_CONTROL,
        "catalog_chars":    len(amiin_api._DEMARCHES_CATALOG),
        "catalog_entries":  amiin_api._DEMARCHES_CATALOG.count("[egouv_"),
        "proc_entries":     amiin_api._DEMARCHES_CATALOG.count("(PROC-"),
        "model":            amiin_api.MODEL_CLAUDE,
        "model_so":         amiin_api.MODEL_CLAUDE_SO,
        "model_ar":         amiin_api.MODEL_CLAUDE_AR,
        "model_expand":     amiin_api.EXPAND_MODEL,
    }


@amiin_api.app.post("/v1/campagne/recherche")
def _recherche(corps: dict):
    """Recherche documentaire SEULE, sans appeler le modèle.

    C'est la mesure qui décide du mode `redigees` : si la fiche PROC ne remonte
    jamais pour une question posée naturellement, aucun prompt n'y changera
    quoi que ce soit. Ne coûte que les embeddings Jina (0,05 $ le million de
    jetons), soit une fraction de centime pour toute la campagne.
    """
    requete = corps["query"]
    top_k = int(corps.get("top_k") or amiin_api.TOP_K_FINAL)
    embeddings, jetons = amiin_api._jina_embed_batch([requete])
    chunks = amiin_api._search_with_embedding(embeddings[0], top_k)
    return {
        "jina_tokens": jetons,
        "resultats": [{
            "titre":       (c["metadata"] or {}).get("title", "?"),
            "source":      (c["metadata"] or {}).get("source", "?"),
            "original_id": (c["metadata"] or {}).get("original_id", ""),
            "url":         (c["metadata"] or {}).get("url", "") or "",
            "theme":       (c["metadata"] or {}).get("theme", ""),
            "distance":    round(c["distance"], 4),
        } for c in chunks],
    }


if __name__ == "__main__":
    print(f"catalogue={amiin_api._CATALOG_MODE} ttl={amiin_api._CACHE_TTL} "
          f"fiches={amiin_api._DEMARCHES_CATALOG.count('[egouv_')} "
          f"proc={amiin_api._DEMARCHES_CATALOG.count('(PROC-')}", flush=True)
    uvicorn.run(amiin_api.app, host="127.0.0.1",
                port=int(os.environ.get("PORT", "8000")), log_level="warning")
