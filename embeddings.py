# -*- coding: utf-8 -*-
"""Appels d'embedding Jina et Voyage, en un seul endroit.

Depuis le 10/12/2026, TOUT passe par ici : la production (`amiin_api.py`),
les scrapers et indexeurs, les outils de maintenance et le banc de mesure.
Changer de modèle se fait donc à un seul endroit, et la paire « fournisseur /
collection » est choisie par `fournisseur_actif()` et `collection_active()` :

    EMBEDDINGS_PROVIDER=voyage|jina   défaut : voyage si VOYAGE_API_KEY existe,
                                      sinon jina (repli automatique)
    QDRANT_COLLECTION=<nom>           défaut : la collection du fournisseur

    voyage -> djibouti_knowledge_voyage4   (voyage-4-large, 1024 dimensions)
    jina   -> djibouti_knowledge           (jina-embeddings-v3, sauvegarde)

Retour arrière complet : EMBEDDINGS_PROVIDER=jina (voir JOURNAL.md, entrée
« Bascule vers Voyage 4 »), après `tools/synchroniser_sauvegarde_jina.py` si
des fiches ont été ajoutées depuis la bascule.

Règle à ne jamais oublier : des vecteurs de deux modèles différents ne se
comparent pas. Une collection est remplie avec UN modèle (Voyage 4 : n'importe
lequel de la famille, car leurs vecteurs sont compatibles) et interrogée avec
le même. Écrire des vecteurs Jina dans une collection Voyage, ou l'inverse,
dégrade la recherche sans aucune erreur visible.

Correspondance des « types » de texte :

    Jina  task="retrieval.query"    ->  Voyage input_type="query"
    Jina  task="retrieval.passage"  ->  Voyage input_type="document"
"""

import os
import time

import requests

JINA_URL = "https://api.jina.ai/v1/embeddings"
# Depuis le rachat par MongoDB, les clés se créent dans Atlas (« AI Model
# APIs » > « Model API Keys ») et ne valent QUE sur les hôtes Atlas. Une clé
# créée sur l'ancien tableau de bord Voyage, elle, ne vaut que sur
# api.voyageai.com : dans ce cas, poser VOYAGE_API_URL dans .env.
# Clé restreinte à une zone : https://eu.ai.mongodb.com/v1/embeddings, etc.
VOYAGE_URL_DEFAUT = "https://ai.mongodb.com/v1/embeddings"

JINA_MODELE = "jina-embeddings-v3"
VOYAGE_MODELE_DOCUMENTS = "voyage-4-large"
VOYAGE_DIMENSION = 1024

# Plafonds Voyage par requête (docs.voyageai.com/docs/embeddings, 08/2026) :
# 1 000 textes, et 120 000 jetons pour voyage-4-large (320 000 pour voyage-4,
# 1 000 000 pour voyage-4-lite). Le découpage en lots reste du côté appelant.
VOYAGE_MAX_TEXTES = 1000

_TYPES_VOYAGE = {"retrieval.query": "query", "retrieval.passage": "document",
                 "query": "query", "document": "document"}


class ErreurEmbedding(RuntimeError):
    """Échec définitif d'un appel d'embedding, après les reprises."""


def _poster(url: str, cle: str, corps: dict, timeout: float, essais: int) -> dict:
    """POST avec reprises sur 429 et 5xx. Une erreur 4xx autre que 429 est définitive."""
    derniere = None
    for essai in range(1, essais + 1):
        try:
            r = requests.post(url, json=corps, timeout=timeout,
                              headers={"Authorization": "Bearer " + cle,
                                       "Content-Type": "application/json"})
        except requests.RequestException as erreur:
            derniere = "%s : %s" % (type(erreur).__name__, erreur)
            time.sleep(min(60, 5 * essai))
            continue
        if r.status_code == 429 or r.status_code >= 500:
            derniere = "HTTP %d : %s" % (r.status_code, r.text[:200])
            # Un 429 veut dire « trop vite » : attendre franchement.
            time.sleep(min(120, (20 if r.status_code == 429 else 5) * essai))
            continue
        if r.status_code >= 400:
            # Ne jamais afficher la clé ; le corps de l'erreur, lui, n'en contient pas.
            raise ErreurEmbedding("HTTP %d : %s" % (r.status_code, r.text[:300]))
        return r.json()
    raise ErreurEmbedding("échec après %d essais (%s)" % (essais, derniere))


def voyage(textes: list, type_texte: str, cle: str, modele: str = VOYAGE_MODELE_DOCUMENTS,
           dimension: int = VOYAGE_DIMENSION, timeout: float = 120, essais: int = 6) -> tuple:
    """Vecteurs Voyage. Retourne (liste_de_vecteurs, jetons_facturés).

    `type_texte` accepte « query » / « document » ou leurs équivalents Jina.
    `truncation` reste à True (défaut Voyage) : un texte trop long est coupé à
    32 000 jetons, ce qui n'arrive jamais ici (la plus longue fiche fait ~6 000
    caractères).
    """
    if not textes:
        return [], 0
    if len(textes) > VOYAGE_MAX_TEXTES:
        raise ValueError("Voyage accepte au plus %d textes par appel" % VOYAGE_MAX_TEXTES)
    if not cle:
        raise ErreurEmbedding("VOYAGE_API_KEY absente")
    url = lire_cle("VOYAGE_API_URL") or VOYAGE_URL_DEFAUT
    donnees = _poster(url, cle, {
        "model": modele,
        "input": textes,
        "input_type": _TYPES_VOYAGE[type_texte],
        "output_dimension": dimension,
    }, timeout, essais)
    # L'API renvoie un champ `index` par vecteur : on remet dans l'ordre d'envoi
    # plutôt que de supposer que l'ordre est conservé.
    lignes = sorted(donnees["data"], key=lambda d: d.get("index", 0))
    vecteurs = [l["embedding"] for l in lignes]
    if len(vecteurs) != len(textes):
        raise ErreurEmbedding("Voyage a renvoyé %d vecteurs pour %d textes"
                              % (len(vecteurs), len(textes)))
    usage = donnees.get("usage") or {}
    return vecteurs, usage.get("total_tokens", usage.get("totalTokens", 0))


def jina(textes: list, type_texte: str, cle: str, modele: str = JINA_MODELE,
         timeout: float = 120, essais: int = 5) -> tuple:
    """Vecteurs Jina v3, mêmes conventions que `voyage()`."""
    if not textes:
        return [], 0
    tache = {"query": "retrieval.query", "document": "retrieval.passage"}.get(type_texte, type_texte)
    donnees = _poster(JINA_URL, cle, {"model": modele, "input": textes, "task": tache},
                      timeout, essais)
    return [d["embedding"] for d in donnees["data"]], donnees.get("usage", {}).get("total_tokens", 0)


def lire_cle(nom: str, racine: str = None) -> str:
    """Lit une clé dans l'environnement, puis dans `.env` à la racine du projet."""
    valeur = os.environ.get(nom, "")
    if valeur:
        return valeur
    racine = racine or os.path.dirname(os.path.abspath(__file__))
    chemin = os.path.join(racine, ".env")
    if os.path.exists(chemin):
        with open(chemin, encoding="utf-8") as f:
            for ligne in f:
                ligne = ligne.strip()
                if ligne.startswith(nom + "="):
                    return ligne.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


# ══════════════════════════════════════════════════════════════════════════
# Configuration active : quel fournisseur, quelle collection
# ══════════════════════════════════════════════════════════════════════════

COLLECTION_JINA = "djibouti_knowledge"
COLLECTION_VOYAGE = "djibouti_knowledge_voyage4"
FOURNISSEURS = ("voyage", "jina")


def fournisseur_actif() -> str:
    """« voyage » ou « jina ». Voyage dès que sa clé existe, sauf choix explicite."""
    choix = lire_cle("EMBEDDINGS_PROVIDER").strip().lower()
    if choix:
        if choix not in FOURNISSEURS:
            raise ErreurEmbedding("EMBEDDINGS_PROVIDER inconnu : %r" % choix)
        return choix
    return "voyage" if lire_cle("VOYAGE_API_KEY") else "jina"


def verifier_couple(fournisseur: str, collection: str) -> None:
    """Refuse d'interroger ou d'écrire une collection avec le mauvais modèle.

    Convention : une collection Voyage porte « voyage » dans son nom, une
    collection Jina non. Une erreur ici protège d'une panne silencieuse.
    """
    if (fournisseur == "voyage") != ("voyage" in collection):
        raise ErreurEmbedding("collection %r incompatible avec les vecteurs %s"
                              % (collection, fournisseur))


def collection_active(fournisseur: str = None) -> str:
    fournisseur = fournisseur or fournisseur_actif()
    nom = lire_cle("QDRANT_COLLECTION").strip() or (
        COLLECTION_VOYAGE if fournisseur == "voyage" else COLLECTION_JINA)
    verifier_couple(fournisseur, nom)
    return nom


def modele_actif(fournisseur: str = None) -> str:
    fournisseur = fournisseur or fournisseur_actif()
    if fournisseur == "voyage":
        return lire_cle("VOYAGE_MODEL") or VOYAGE_MODELE_DOCUMENTS
    return JINA_MODELE


def cle_active(fournisseur: str = None) -> str:
    fournisseur = fournisseur or fournisseur_actif()
    cle = lire_cle("VOYAGE_API_KEY" if fournisseur == "voyage" else "JINA_API_KEY")
    if not cle or "REMPLIR" in cle:
        raise ErreurEmbedding("clé %s absente" % fournisseur.upper())
    return cle


# Découpage des lots de documents : 1 000 textes au plus par appel chez
# Voyage, et ~120 000 jetons (on vise la moitié, l'arabe est mal estimé à
# 3,5 caractères par jeton). Jina : 64 textes, comme les anciens scripts.
_LOT_TEXTES = {"voyage": 128, "jina": 64}
_LOT_CARACTERES = {"voyage": 60_000 * 3.5, "jina": 10 ** 12}


def _decouper(textes: list, fournisseur: str):
    lot, taille = [], 0
    for t in textes:
        if lot and (len(lot) >= _LOT_TEXTES[fournisseur]
                    or taille + len(t) > _LOT_CARACTERES[fournisseur]):
            yield lot
            lot, taille = [], 0
        lot.append(t)
        taille += len(t)
    if lot:
        yield lot


def vectoriser(textes: list, type_texte: str = "document", fournisseur: str = None,
               timeout: float = 120, essais: int = 6) -> tuple:
    """Vecteurs du fournisseur actif, lots découpés ici. Retourne (vecteurs, jetons).

    `type_texte` : « document » pour ce qu'on range dans la base, « query »
    pour une question. Ne jamais ranger une fiche en mode « query ».
    """
    fournisseur = fournisseur or fournisseur_actif()
    cle = cle_active(fournisseur)
    vecteurs, jetons = [], 0
    for lot in _decouper(list(textes), fournisseur):
        if fournisseur == "voyage":
            v, n = voyage(lot, type_texte, cle, modele=modele_actif("voyage"),
                          timeout=timeout, essais=essais)
        else:
            v, n = jina(lot, type_texte, cle, timeout=timeout, essais=essais)
        vecteurs.extend(v)
        jetons += n
    return vecteurs, jetons


def vectoriser_documents(textes: list, **options) -> list:
    """Raccourci des scripts d'ingestion : seulement les vecteurs, mode document."""
    return vectoriser(textes, "document", **options)[0]
