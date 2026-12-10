# -*- coding: utf-8 -*-
"""Donne un thème aux fiches qui n'en ont pas, et remplace deux codes périmés ou tronqués.

Pourquoi (audit du 10/12/2026)
------------------------------
1. 2 783 fiches n'avaient aucun `theme` : les grands codes (civil, commerce,
   procédure civile, CGI, route, pénal, douanes, travail, famille…), l'annuaire
   « vie pratique », les pages de justice.gouv.dj, Wikipédia, une centaine de
   pages egouv.dj. Sans thème, rien ne les distingue pour les filtres, les tests
   et les audits (ex. la fiche « Obtention du NNI » d'egouv.dj).
2. Le Code minier indexé est celui de 1994 (loi 66/AN/94, 44 articles), abrogé
   par l'article 95 du Code minier de 2016 (loi 138/AN/16, 95 articles), qui
   n'était pas en base : Amiin servait un code mort.
3. Le Code des marchés publics (loi 53/AN/09) était tronqué : articles 1, 2,
   28 et 29 absents, 70 000 caractères sur 99 000.
   Les quatre petits codes signalés par l'inventaire (pétrolier,
   investissements, zones franches, pêches) ont été vérifiés contre le JO :
   complets, leurs fiches sont seulement longues. Rien à faire.

Ce qu'il fait
-------------
    python tools/completer_themes_et_codes.py            # constat, n'écrit rien
    python tools/completer_themes_et_codes.py --appliquer

- sauvegarde la collection avant toute écriture ;
- pose `theme` (et rien d'autre) sur les fiches sans thème, selon leur source ;
- indexe le Code minier de 2016 (theme=code_minier) depuis la moisson du JO ;
- marque les fiches du Code minier de 1994 `abroge`, `perime_par=138/AN/16` ;
- indexe le Code des marchés publics complet (theme=code_marches_publics) puis
  retire les 28 fiches tronquées.
Tout ce qui est écrit ou retiré est listé dans
docs/audit_base_2026-12-10/themes_et_codes_applique.json, pour défaire.
"""
import argparse
import collections
import json
import os
import re
import subprocess
import sys
import time
import uuid

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, RACINE)

TEXTES = os.path.join(RACINE, "data_jo", "textes.jsonl")
TRACE = os.path.join(RACINE, "docs", "audit_base_2026-12-10", "themes_et_codes_applique.json")

THEMES_CODES = {
    "Code Civil Djiboutien 2018": "code_civil",
    "Code de Commerce Djiboutien": "code_commerce",
    "Code de Procedure Civile Djiboutien": "code_procedure_civile",
    "Code General des Impots Djiboutien": "code_general_impots",
    "Code de la Route Djiboutien": "code_route",
    "Code Penal Djiboutien": "code_penal",
    "Code des Douanes Djiboutien": "code_douanes",
    "Code du Travail Djiboutien": "code_travail",
    "Code de la Famille Djiboutien": "code_famille",
    "Code des Marches Publics Djiboutien": "code_marches_publics_tronque",
    "Code Minier Djiboutien": "code_minier_1994",
    "Code Petrolier Djiboutien": "code_petrolier",
    "Code des Investissements Djiboutien": "code_investissements",
    "Code des Zones Franches Djiboutien": "code_zones_franches",
    "Code des Peches Djiboutien": "code_peches",
    "Code Djiboutien de l Arbitrage International": "code_arbitrage",
}
THEMES_SOURCES = {
    "Annuaire Djibouti - Vie Pratique": "annuaire_vie_pratique",
    "justice.gouv.dj": "justice_site",
    "guide.visitdjibouti.dj": "tourisme_guide",
    "presidence.dj": "presidence",
    "banque-centrale.dj": "banque_centrale",
}
# Pages egouv.dj sans thème : rangées avec les démarches egouv de même catégorie.
EGOUV = {
    "etat_civil": "egouv_etat_civil_identite", "travail": "egouv_travail",
    "transport": "egouv_transport", "education": "egouv_education",
    "urbanisme": "egouv_urbanisme_habitat", "energie": "egouv_energie",
    "sante": "egouv_sante", "securite": "egouv_securite", "numerique": "egouv_communication",
}

CODES_JO = [
    # (titre exact dans la moisson, theme, source affichée)
    ("Loi n° 138/AN/16/7ème L portant Code Minier.", "code_minier", "Code Minier Djiboutien (2016)"),
    ("Loi n° 53/AN/09/6ème L Portant nouveau Code des Marchés Publics.", "code_marches_publics",
     "Code des Marches Publics Djiboutien"),
]
MINIER_1994 = "code_minier_1994"
MARCHES_TRONQUE = "code_marches_publics_tronque"


def _slug(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_") or "x"


def theme_pour(payload: dict) -> str:
    source = payload.get("source") or ""
    categorie = payload.get("category") or "general"
    if source in THEMES_CODES:
        return THEMES_CODES[source]
    if source in THEMES_SOURCES:
        return THEMES_SOURCES[source]
    if source == "Wikipedia FR":
        return "encyclopedie_" + _slug(categorie)
    if source == "egouv.dj":
        return EGOUV.get(categorie, "egouv_" + _slug(categorie))
    return _slug(source)[:40] + "_" + _slug(categorie)


def _client():
    import embeddings as E
    from qdrant_client import QdrantClient
    return QdrantClient(url=E.lire_cle("QDRANT_URL"), api_key=E.lire_cle("QDRANT_API_KEY"), timeout=180)


def sans_theme(qc, collection):
    sortie, suivant = [], None
    while True:
        points, suivant = qc.scroll(collection, limit=2000, offset=suivant,
                                    with_payload=["theme", "source", "category"], with_vectors=False)
        sortie += [p for p in points if not p.payload.get("theme")]
        if suivant is None:
            return sortie


def fiches_codes():
    import lot_commun as L
    textes = {}
    with open(TEXTES, encoding="utf-8") as f:
        for ligne in f:
            t = json.loads(ligne)
            textes[re.sub(r"\s+", " ", t.get("titre") or "").strip()] = t
    fiches = []
    for titre, theme, source in CODES_JO:
        t = textes[titre]
        fiches += L.jo_fiches("code", t["id"], {"titre": titre, "date": t.get("date"), "texte": t["texte"],
                                                "link": t.get("lien"), "signature": t.get("signature")},
                              theme=theme, category="lois", source=source)
    L.verifier_ids(fiches)
    return fiches


def identifiant(fiche: dict) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "amiin:" + fiche["original_id"]))


def ids_par_theme(qc, collection, theme):
    from qdrant_client.models import FieldCondition, Filter, MatchValue
    filtre = Filter(must=[FieldCondition(key="theme", match=MatchValue(value=theme))])
    ids, suivant = [], None
    while True:
        points, suivant = qc.scroll(collection, scroll_filter=filtre, limit=1000, offset=suivant,
                                    with_payload=False, with_vectors=False)
        ids += [p.id for p in points]
        if suivant is None:
            return ids


def main(argv=None) -> int:
    parseur = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parseur.add_argument("--appliquer", action="store_true")
    parseur.add_argument("--sans-sauvegarde", action="store_true",
                         help="sauvegarde déjà faite juste avant (reprise après échec)")
    args = parseur.parse_args(argv)
    import embeddings as E
    from qdrant_client.models import PointStruct
    collection = E.collection_active()
    qc = _client()

    a_themer = sans_theme(qc, collection)
    par_theme = collections.defaultdict(list)
    for p in a_themer:
        par_theme[theme_pour(p.payload)].append(p.id)  # garder le type : entier ou UUID
    print("%d fiches sans thème -> %d thèmes" % (len(a_themer), len(par_theme)))
    for theme, ids in sorted(par_theme.items(), key=lambda x: -len(x[1])):
        print("  %5d  %s" % (len(ids), theme))
    codes = fiches_codes()
    print("Codes depuis le JO : %d fiches (%s)" % (
        len(codes), dict(collections.Counter(f["theme"] for f in codes))))
    if not args.appliquer:
        print("\nRien n'a été écrit. Relancer avec --appliquer.")
        return 0

    if not args.sans_sauvegarde:
        subprocess.run([sys.executable, os.path.join(ICI, "qdrant_backup.py"), "backup",
                        "--collection", collection], check=True)
    trace = {"date": time.strftime("%Y-%m-%d %H:%M"), "collection": collection,
             "themes_poses": {}, "fiches_ajoutees": [], "marquees_abroge": [], "retirees": []}

    for theme, ids in par_theme.items():
        for i in range(0, len(ids), 500):
            qc.set_payload(collection, payload={"theme": theme}, points=ids[i:i + 500], wait=True)
        trace["themes_poses"][theme] = ids
    print("thèmes posés")

    vecteurs, jetons = E.vectoriser([f["document"] for f in codes], "document")
    qc.upsert(collection, [PointStruct(id=identifiant(f), vector=v, payload=f)
                           for f, v in zip(codes, vecteurs)], wait=True)
    trace["fiches_ajoutees"] = [identifiant(f) for f in codes]
    print("%d fiches de codes indexées (%d jetons)" % (len(codes), jetons))

    anciens = ids_par_theme(qc, collection, MINIER_1994)
    qc.set_payload(collection, payload={"statut_juridique": "abroge", "perime_par": "138/AN/16"},
                   points=anciens, wait=True)
    trace["marquees_abroge"] = anciens
    print("%d fiches du Code minier de 1994 marquées abrogées" % len(anciens))

    tronques = ids_par_theme(qc, collection, MARCHES_TRONQUE)
    from qdrant_client.models import PointIdsList
    qc.delete(collection, points_selector=PointIdsList(points=tronques), wait=True)
    trace["retirees"] = tronques
    print("%d fiches tronquées du Code des marchés publics retirées" % len(tronques))

    os.makedirs(os.path.dirname(TRACE), exist_ok=True)
    with open(TRACE, "w", encoding="utf-8") as f:
        json.dump(trace, f, ensure_ascii=False, indent=1)
    print("collection : %d fiches ; trace : %s" % (qc.count(collection, exact=True).count, TRACE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
