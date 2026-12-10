# -*- coding: utf-8 -*-
"""Score de la recherche documentaire d'Amiin.

Rejoue la recherche telle que la production la fait — mêmes fonctions de
`amiin_api.py`, mêmes constantes `TOP_K` / `TOP_K_FINAL`, mêmes vecteurs Jina en
mode « question » — et compte, sur le jeu de `questions.json`, combien de fois
une fiche attendue arrive dans les fiches réellement envoyées à Claude.

Claude n'est jamais appelé pour rédiger : seule la recherche est mesurée. La
reformulation (`--reformulation`) est le seul endroit qui appelle Claude Haiku,
parce qu'elle fait partie de la recherche en production.

Trois chiffres :

  rappel_retenues  part des questions dont au moins une fiche attendue figure
                   parmi les TOP_K_FINAL fiches retenues. C'est le plafond de
                   ce qu'Amiin peut répondre.
  rappel_pool      même part, mais sur un pool plus profond (30 par défaut).
                   L'écart avec le précédent est exactement ce qu'un
                   reclassement (reranker) peut récupérer.
  rang_moyen       rang de la première fiche attendue dans ce pool, moyenné sur
                   les questions où elle y est.

Usage :

    python tests/rag_eval/score.py
    python tests/rag_eval/score.py --lot cnss --lot edd
    python tests/rag_eval/score.py --pool 50 --markdown
    python tests/rag_eval/score.py --reformulation      # appelle Claude Haiku
    python tests/rag_eval/score.py --sans-langues       # exclut so/ar

Coût : un embedding Jina par question (questions courtes, quelques centaines de
jetons au total) et deux requêtes Qdrant. Aucune écriture dans la base.
"""

import argparse
import json
import os
import statistics
import sys
import time
import unicodedata
from datetime import date

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(os.path.dirname(ICI))
sys.path.insert(0, RACINE)

# La console Windows est en cp1252 : les questions en arabe et en somali la
# font échouer à l'affichage. Même correctif que dans les scrapers du projet.
for flux in (sys.stdout, sys.stderr):
    if hasattr(flux, "reconfigure"):
        flux.reconfigure(encoding="utf-8", errors="replace")

# `auth.py`, importé par l'API, exige cette clé. Aucune authentification n'a
# lieu ici : on n'instancie pas le serveur, on n'appelle que ses fonctions de
# recherche.
os.environ.setdefault("JWT_SECRET_KEY", "score-rag-local-mesure-seule-32-cars")


def _sans_accents(valeur) -> str:
    """Minuscules sans accents, pour comparer des titres et des intitulés."""
    texte = "" if valeur is None else str(valeur)
    decompose = unicodedata.normalize("NFD", texte)
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn").lower()


# ── Branchement sur la recherche de production ───────────────────────────────

COLLECTION_VOYAGE = "djibouti_knowledge_voyage4"


def charger_api(avec_claude: bool, fournisseur: str = "jina", collection: str = None,
                modele_question: str = None):
    """Importe `amiin_api` et lui donne Jina (ou Voyage), Qdrant et, au besoin, Claude.

    `load_components()` de l'API exige aussi une clé Anthropic et n'est donc pas
    appelée : on pose directement les deux clients dont la recherche a besoin.

    Avec `fournisseur="voyage"`, la fonction d'embedding de l'API est remplacée
    le temps du relevé par Voyage en mode « query », et la recherche est
    pointée sur la collection Voyage. Tout le reste — fusion, reformulation,
    recherche par références, TOP_K — reste le code de production, ce qui fait
    de la comparaison un vrai A/B : seul le modèle d'embedding change.
    """
    from dotenv import load_dotenv
    load_dotenv(os.path.join(RACINE, ".env"))

    import amiin_api as api
    from qdrant_client import QdrantClient

    cle_emb_nom = "VOYAGE_API_KEY" if fournisseur == "voyage" else "JINA_API_KEY"
    cle_emb = api._load_env_key(cle_emb_nom)
    url_qdrant = api._load_env_key("QDRANT_URL")
    cle_qdrant = api._load_env_key("QDRANT_API_KEY")
    manquantes = [n for n, v in ((cle_emb_nom, cle_emb),
                                 ("QDRANT_URL", url_qdrant),
                                 ("QDRANT_API_KEY", cle_qdrant)) if not v]
    if manquantes:
        raise SystemExit("Clés absentes de .env : " + ", ".join(manquantes))

    # Des vecteurs de deux modèles ne se comparent pas : interroger une
    # collection avec le mauvais modèle donne des résultats faux sans erreur.
    import embeddings as E
    cible = collection or (COLLECTION_VOYAGE if fournisseur == "voyage" else E.COLLECTION_JINA)
    if (fournisseur == "voyage") != ("voyage" in cible):
        raise SystemExit("Refusé : embeddings %s sur la collection « %s »." % (fournisseur, cible))
    api.QDRANT_COLLECTION = cible

    api.qdrant_client = QdrantClient(url=url_qdrant, api_key=cle_qdrant, timeout=60)

    # L'API choisit son fournisseur au chargement (embeddings.py) ; le banc
    # impose celui du bras mesuré. Tout le reste est le code de production.
    api.EMBED_PROVIDER = fournisseur
    api.embed_api_key = cle_emb
    api.EMBED_MODEL = (modele_question or E.VOYAGE_MODELE_DOCUMENTS) if fournisseur == "voyage" \
        else E.JINA_MODELE
    api.JINA_MODEL = api.EMBED_MODEL          # étiquette du rapport
    api._embed_cache.clear()
    if fournisseur == "voyage":
        _verifier_index_texte(api)

    if avec_claude:
        from anthropic import Anthropic
        cle = api._load_env_key("ANTHROPIC_API_KEY")
        if not cle:
            raise SystemExit("ANTHROPIC_API_KEY absente : --reformulation impossible.")
        api.claude_client = Anthropic(api_key=cle)

    return api


def _verifier_index_texte(api) -> None:
    """Sans index plein texte, `fusionner_references` échoue en silence.

    La copie Voyage perdrait alors le bonus de la recherche par références
    (lot `references` : 70,6 % -> 100 % côté Jina) et la comparaison serait
    biaisée contre elle. On refuse de mesurer plutôt que de mesurer faux.
    """
    if not getattr(api, "RECHERCHE_HYBRIDE", False):
        return
    schema = api.qdrant_client.get_collection(api.QDRANT_COLLECTION).payload_schema or {}
    manquants = [c for c in ("document", "title") if c not in schema]
    if manquants:
        raise SystemExit("Refusé : pas d'index plein texte sur %s dans « %s ». "
                         "Relancer tools/construire_collection_voyage.py, qui les crée."
                         % (", ".join(manquants), api.QDRANT_COLLECTION))


def _avec_reprises(action, essais: int = 4, attente: float = 3.0):
    """Rejoue un appel réseau qui échoue : Jina coupe parfois une connexion.

    Sans cela, un seul hoquet au milieu d'un relevé de 172 questions perd tout
    le relevé.
    """
    for essai in range(1, essais + 1):
        try:
            return action()
        except Exception as erreur:
            if essai == essais:
                raise
            print("    (reprise %d/%d après %s)" % (essai, essais - 1, type(erreur).__name__))
            time.sleep(attente * essai)


# Durée de l'appel d'embedding de la question brute, en ms, reprises comprises.
# Sert à départager deux modèles de question (voyage-4-large contre lite) : à
# précision égale, le plus rapide gagne, car chaque message de chat l'attend.
LATENCES_EMBEDDING: list = []


def chercher(api, question: str, taille_pool: int, reformulation: bool):
    """Retourne (fiches_retenues, pool) — le premier comme en production.

    Reproduit la branche de recherche de `run_pipeline` : vecteur direct,
    reformulation en trois variantes au-delà de 55 caractères, fusion par
    distance minimale, troncature à TOP_K_FINAL, puis la recherche par mots
    exacts si `RECHERCHE_HYBRIDE` est levé — dans cet ordre, comme en
    production. Le pool, lui, reste purement sémantique : il sert de plafond
    de référence et ne doit pas bouger quand on change la fusion.
    """
    debut = time.perf_counter()
    vecteur = list(_avec_reprises(lambda: api._cached_embed(question)))
    LATENCES_EMBEDDING.append(1000 * (time.perf_counter() - debut))

    if reformulation and api._should_expand(question):
        candidats = {c["id"]: c for c in _avec_reprises(
            lambda: api._search_with_embedding(vecteur, api.TOP_K))}
        variantes = [v for v in _avec_reprises(lambda: api.expand_query(question))[1:] if v.strip()]
        if variantes:
            vecteurs, _ = _avec_reprises(lambda: api._embed_batch(variantes))
            for v in vecteurs:
                for fiche in _avec_reprises(lambda: api._search_with_embedding(v, api.TOP_K)):
                    connue = candidats.get(fiche["id"])
                    if connue is None or fiche["distance"] < connue["distance"]:
                        candidats[fiche["id"]] = fiche
        retenues = sorted(candidats.values(), key=lambda c: c["distance"])[:api.TOP_K_FINAL]
    else:
        retenues = _avec_reprises(lambda: api._search_with_embedding(vecteur, api.TOP_K_FINAL))

    retenues = _avec_reprises(
        lambda: api.fusionner_references(question, vecteur, retenues))

    pool = _avec_reprises(lambda: api._search_with_embedding(vecteur, taille_pool))
    return retenues, pool


# ── Correspondance « fiche attendue » ────────────────────────────────────────

def fiche_convient(metadonnees: dict, alternatives: list) -> bool:
    """Vrai si la fiche satisfait au moins une alternative de `attendu`."""
    return any(_satisfait(metadonnees, alt) for alt in alternatives)


def _satisfait(meta: dict, conditions: dict) -> bool:
    for champ in ("theme", "source", "type", "category"):
        if champ in conditions and _sans_accents(meta.get(champ)) != _sans_accents(conditions[champ]):
            return False
    if "theme_prefixe" in conditions:
        if not _sans_accents(meta.get("theme")).startswith(_sans_accents(conditions["theme_prefixe"])):
            return False
    if "loi_contient" in conditions:
        if _sans_accents(conditions["loi_contient"]) not in _sans_accents(meta.get("loi")):
            return False
    if "titre_contient" in conditions:
        titre = _sans_accents(meta.get("title"))
        if any(_sans_accents(m) not in titre for m in conditions["titre_contient"]):
            return False
    if "texte_contient" in conditions:
        # `document` est retiré des métadonnées par `_search_with_embedding` ;
        # le texte est passé séparément sous cette clé par `evaluer`.
        texte = _sans_accents(meta.get("_document"))
        if any(_sans_accents(m) not in texte for m in conditions["texte_contient"]):
            return False
    return True


def _convient(fiche: dict, attendu: list) -> bool:
    """Cette fiche satisfait-elle au moins une alternative de `attendu` ?"""
    meta = dict(fiche["metadata"])
    meta["_document"] = fiche.get("document", "")
    return fiche_convient(meta, attendu)


def _rang_premiere_bonne(fiches: list, attendu: list):
    """Rang (à partir de 1) de la première fiche attendue, ou None."""
    for position, fiche in enumerate(fiches, 1):
        if _convient(fiche, attendu):
            return position
    return None


def _distance_premiere_bonne(fiches: list, attendu: list):
    """Distance de la première fiche attendue, ou None."""
    for fiche in fiches:
        if _convient(fiche, attendu):
            return round(float(fiche["distance"]), 4)
    return None


# ── Mesure ───────────────────────────────────────────────────────────────────

def evaluer(api, questions: list, taille_pool: int, reformulation: bool, bavard: bool):
    resultats = []
    for i, question in enumerate(questions, 1):
        retenues, pool = chercher(api, question["q"], taille_pool, reformulation)
        rang_retenues = _rang_premiere_bonne(retenues, question["attendu"])
        rang_pool = _rang_premiere_bonne(pool, question["attendu"])
        resultats.append({
            "id": question["id"],
            "lot": question["lot"],
            "langue": question.get("langue", "fr"),
            "question": question["q"],
            "trouvee_dans_retenues": rang_retenues is not None,
            "rang_dans_retenues": rang_retenues,
            "rang_dans_pool": rang_pool,
            "titres_retenus": [f["metadata"].get("title", "?") for f in retenues],
            "themes_retenus": [f["metadata"].get("theme") for f in retenues],
            "distances_retenues": [round(float(f["distance"]), 4) for f in retenues],
            "distance_premiere_bonne": _distance_premiere_bonne(pool, question["attendu"]),
        })
        if bavard:
            marque = "OK " if rang_retenues else ("~%-3s" % rang_pool if rang_pool else "ECHEC")
            print("  [%3d/%d] %-14s %-6s %s" % (i, len(questions), question["id"], marque, question["q"][:70]))
    return resultats


def agreger(resultats: list) -> dict:
    total = len(resultats)
    if not total:
        return {"questions": 0}
    dans_retenues = [r for r in resultats if r["trouvee_dans_retenues"]]
    dans_pool = [r for r in resultats if r["rang_dans_pool"] is not None]
    rangs = [r["rang_dans_pool"] for r in dans_pool]
    return {
        "questions": total,
        "rappel_retenues": round(100.0 * len(dans_retenues) / total, 1),
        "rappel_pool": round(100.0 * len(dans_pool) / total, 1),
        "rang_moyen": round(statistics.mean(rangs), 1) if rangs else None,
        "rang_median": statistics.median(rangs) if rangs else None,
        "introuvables": [r["id"] for r in resultats if r["rang_dans_pool"] is None],
    }


def _quantile(valeurs: list, part: float):
    """Quantile simple (interpolation linéaire), sur une liste non triée."""
    if not valeurs:
        return None
    ordonnees = sorted(valeurs)
    if len(ordonnees) == 1:
        return round(ordonnees[0], 4)
    position = part * (len(ordonnees) - 1)
    bas = int(position)
    haut = min(bas + 1, len(ordonnees) - 1)
    reste = position - bas
    return round(ordonnees[bas] * (1 - reste) + ordonnees[haut] * reste, 4)


def calibrage_seuil(resultats: list) -> dict:
    """Matière première du seuil de pertinence (vague 2, action 2).

    Deux populations de distances, et elles ne se valent pas :

    - `bonnes` : la distance de la première fiche attendue. Un seuil qui coupe
      au-dessous de ce chiffre jette une réponse juste. C'est le plancher.
    - `hors_sujet` : les distances des fiches retenues pour les questions dont
      *aucune* fiche attendue n'était dans le pool. Là, tout ce qui remonte est
      du bruit par construction, sans jugement de notre part. C'est le plafond.

    Si le p95 des bonnes passe sous le p05 des hors-sujet, un seuil existe
    entre les deux. Sinon les deux populations se recouvrent et un seuil
    coûterait des réponses justes : il faut le dire plutôt que d'en poser un.

    Les fiches retenues qui ne « conviennent » pas pour une question par
    ailleurs réussie ne sont PAS comptées comme hors-sujet : l'attente de
    questions.json est volontairement permissive (bon rayon, pas bon
    paragraphe), donc une fiche voisine utile y figurerait à tort.
    """
    bonnes = [r["distance_premiere_bonne"] for r in resultats
              if r.get("distance_premiere_bonne") is not None]
    hors_sujet = [d for r in resultats if r["rang_dans_pool"] is None
                  for d in r.get("distances_retenues", [])]
    mesure = {
        "bonnes": {"n": len(bonnes), "p50": _quantile(bonnes, 0.50),
                   "p90": _quantile(bonnes, 0.90), "p95": _quantile(bonnes, 0.95),
                   "max": round(max(bonnes), 4) if bonnes else None},
        "hors_sujet": {"n": len(hors_sujet), "p05": _quantile(hors_sujet, 0.05),
                       "p50": _quantile(hors_sujet, 0.50),
                       "min": round(min(hors_sujet), 4) if hors_sujet else None},
    }
    p95, p05 = mesure["bonnes"]["p95"], mesure["hors_sujet"]["p05"]
    if p95 is not None and p05 is not None and p95 < p05:
        mesure["seuil_possible"] = round((p95 + p05) / 2, 4)
    else:
        mesure["seuil_possible"] = None
    return mesure


def par_lot(resultats: list) -> dict:
    lots = {}
    for r in resultats:
        lots.setdefault(r["lot"], []).append(r)
    return {lot: agreger(rs) for lot, rs in sorted(lots.items())}


# ── Sorties ──────────────────────────────────────────────────────────────────

def afficher(rapport: dict) -> None:
    g = rapport["global"]
    print()
    print("Score de la recherche — %s" % rapport["date"])
    print("  base : %s fiches | fiches retenues : %s | pool : %s | reformulation : %s"
          % (rapport["fiches_en_base"], rapport["top_k_final"], rapport["taille_pool"],
             "oui" if rapport["reformulation"] else "non"))
    if rapport.get("modele_embeddings"):
        lat = rapport.get("latence_embedding_ms") or {}
        print("  embeddings : %s sur « %s » | latence question p50 %s ms, p95 %s ms"
              % (rapport["modele_embeddings"], rapport.get("collection"), lat.get("p50"), lat.get("p95")))
    print()
    print("  %-22s %6s %10s %10s %10s" % ("lot", "quest.", "retenues", "pool", "rang moy."))
    print("  " + "-" * 62)
    for lot, m in rapport["par_lot"].items():
        print("  %-22s %6d %9s%% %9s%% %10s"
              % (lot, m["questions"], m["rappel_retenues"], m["rappel_pool"], m["rang_moyen"]))
    print("  " + "-" * 62)
    print("  %-22s %6d %9s%% %9s%% %10s"
          % ("ENSEMBLE", g["questions"], g["rappel_retenues"], g["rappel_pool"], g["rang_moyen"]))
    print()
    if g["introuvables"]:
        print("  Aucune fiche attendue dans le pool (%d) : %s"
              % (len(g["introuvables"]), ", ".join(g["introuvables"])))
        print("  À vérifier une par une : soit la base n'a rien (vraie lacune),")
        print("  soit l'attente de questions.json est mal écrite.")
        print()


def afficher_seuil(rapport: dict) -> None:
    c = rapport.get("calibrage_seuil")
    if not c:
        return
    print("  Distances — matière première du seuil de pertinence")
    print("    bonne fiche (n=%s)  : p50 %s | p90 %s | p95 %s | max %s"
          % (c["bonnes"]["n"], c["bonnes"]["p50"], c["bonnes"]["p90"],
             c["bonnes"]["p95"], c["bonnes"]["max"]))
    print("    hors-sujet (n=%s)   : min %s | p05 %s | p50 %s"
          % (c["hors_sujet"]["n"], c["hors_sujet"]["min"],
             c["hors_sujet"]["p05"], c["hors_sujet"]["p50"]))
    if c["seuil_possible"] is not None:
        print("    -> un seuil tient entre les deux : %s" % c["seuil_possible"])
    else:
        print("    -> les deux populations se recouvrent : pas de seuil sans perte.")
    print()


def en_markdown(rapport: dict) -> str:
    g = rapport["global"]
    lignes = [
        "| Relevé | Questions | Bonne fiche retenue | Bonne fiche dans le pool | Rang moyen |",
        "| --- | ---: | ---: | ---: | ---: |",
        "| %s | %d | %s %% | %s %% | %s |" % (rapport["date"], g["questions"],
                                              g["rappel_retenues"], g["rappel_pool"], g["rang_moyen"]),
        "",
        "| Lot | Questions | Bonne fiche retenue | Dans le pool | Rang moyen |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for lot, m in rapport["par_lot"].items():
        lignes.append("| %s | %d | %s %% | %s %% | %s |"
                      % (lot, m["questions"], m["rappel_retenues"], m["rappel_pool"], m["rang_moyen"]))
    return "\n".join(lignes)


def main(argv=None) -> int:
    parseur = argparse.ArgumentParser(description="Score de la recherche documentaire d'Amiin.")
    parseur.add_argument("--questions", default=os.path.join(ICI, "questions.json"))
    parseur.add_argument("--pool", type=int, default=30,
                         help="profondeur du pool servant au rang et au plafond (défaut 30)")
    parseur.add_argument("--lot", action="append", default=None,
                         help="ne mesurer que ce lot ; répétable")
    parseur.add_argument("--sans-langues", action="store_true",
                         help="exclure les questions en somali et en arabe")
    parseur.add_argument("--reformulation", action="store_true",
                         help="activer la reformulation Claude Haiku (coûte des jetons)")
    parseur.add_argument("--seuil-reformulation", type=int, default=None,
                         help="longueur minimale pour reformuler ; défaut : celle de l'API (55). "
                              "Mettre 0 pour reformuler toutes les questions, y compris les courtes.")
    parseur.add_argument("--plafond-reformulation", type=int, default=None,
                         help="longueur maximale pour reformuler ; 0 = pas de plafond (défaut de l'API). "
                              "Mettre 55 pour ne reformuler QUE les questions courtes.")
    parseur.add_argument("--embeddings", choices=("jina", "voyage"), default="jina",
                         help="modèle d'embedding des questions (défaut jina, comme la production)")
    parseur.add_argument("--collection", default=None,
                         help="collection Qdrant ; défaut : celle de l'API, ou %s avec --embeddings voyage"
                              % COLLECTION_VOYAGE)
    parseur.add_argument("--modele-question", default=None,
                         help="modèle Voyage des questions (défaut voyage-4-large ; "
                              "voyage-4 ou voyage-4-lite possibles sans réindexer)")
    parseur.add_argument("--penalite-jo", type=float, default=None,
                         help="distance ajoutée aux fiches du fonds du JO (défaut : celle de l'API ; 0 = à égalité)")
    parseur.add_argument("--json", default=None, help="chemin du rapport ; défaut resultats/score_<date>.json")
    parseur.add_argument("--markdown", action="store_true", help="afficher aussi un tableau à coller")
    parseur.add_argument("--silencieux", action="store_true", help="ne pas détailler question par question")
    args = parseur.parse_args(argv)

    with open(args.questions, encoding="utf-8") as f:
        jeu = json.load(f)
    questions = jeu["questions"]
    if args.lot:
        voulus = set(args.lot)
        questions = [q for q in questions if q["lot"] in voulus]
    if args.sans_langues:
        questions = [q for q in questions if q.get("langue", "fr") == "fr"]
    if not questions:
        raise SystemExit("Aucune question retenue par les filtres donnés.")

    collection = args.collection or (COLLECTION_VOYAGE if args.embeddings == "voyage" else None)
    api = charger_api(avec_claude=args.reformulation, fournisseur=args.embeddings,
                      collection=collection, modele_question=args.modele_question)
    if args.seuil_reformulation is not None:
        api.LONGUEUR_MIN_REFORMULATION = args.seuil_reformulation
    if args.plafond_reformulation is not None:
        api.LONGUEUR_MAX_REFORMULATION = args.plafond_reformulation
    if args.penalite_jo is not None:
        api.PENALITE_JO = args.penalite_jo
    fiches_en_base = api.qdrant_client.count(api.QDRANT_COLLECTION, exact=True).count

    print("Mesure de %d questions sur %d fiches en base..." % (len(questions), fiches_en_base))
    resultats = evaluer(api, questions, args.pool, args.reformulation, not args.silencieux)

    rapport = {
        "date": date.today().isoformat(),
        "fiches_en_base": fiches_en_base,
        "fournisseur_embeddings": args.embeddings,
        "modele_embeddings": api.JINA_MODEL,
        "latence_embedding_ms": {"p50": _quantile(LATENCES_EMBEDDING, 0.50),
                                 "p95": _quantile(LATENCES_EMBEDDING, 0.95)},
        "collection": api.QDRANT_COLLECTION,
        "top_k": api.TOP_K,
        "top_k_final": api.TOP_K_FINAL,
        "taille_pool": args.pool,
        "reformulation": args.reformulation,
        "seuil_reformulation": api.LONGUEUR_MIN_REFORMULATION,
        "plafond_reformulation": api.LONGUEUR_MAX_REFORMULATION,
        "penalite_jo": getattr(api, "PENALITE_JO", None),
        "jeu_de_questions": os.path.basename(args.questions),
        "recherche_hybride": getattr(api, "RECHERCHE_HYBRIDE", False),
        "max_fiches_exactes": getattr(api, "MAX_FICHES_EXACTES", None),
        "global": agreger(resultats),
        "calibrage_seuil": calibrage_seuil(resultats),
        "par_lot": par_lot(resultats),
        "detail": resultats,
    }

    afficher(rapport)
    afficher_seuil(rapport)
    if args.markdown:
        print(en_markdown(rapport))
        print()

    chemin = args.json or os.path.join(ICI, "resultats", "score_%s.json" % rapport["date"])
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(rapport, f, ensure_ascii=False, indent=2)
    print("Rapport écrit : %s" % chemin)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
