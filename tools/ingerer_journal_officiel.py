# -*- coding: utf-8 -*-
"""Indexe le Journal officiel depuis l'indépendance (27 juin 1977) dans la base active.

Source : la moisson complète sur le disque (`data_jo/textes.jsonl`, 58 226
textes, `tools/moissonner_journal_officiel.py`). Cible : la collection active
d'`embeddings.py` (Voyage 4, `djibouti_knowledge_voyage4`). Rendu possible par
la bascule vers Voyage du 10/12/2026 : ~10 M jetons, alors qu'il ne restait que
1,8 M jetons sur la clé Jina.

    python tools/ingerer_journal_officiel.py --construire   # fiches sur le disque + rapport, n'écrit rien en base
    python tools/ingerer_journal_officiel.py --ingerer      # sauvegarde puis écrit (reprend où il s'est arrêté)
    python tools/ingerer_journal_officiel.py --retirer      # retour arrière : retire tout le thème jo_fonds

Ce qui est retenu, et pourquoi
------------------------------
- Date : l'ANNÉE DU NUMÉRO fait foi (« 2006-0013 » -> 2006), pas le champ
  `date` du site, qui est la date de parution et ne concorde avec le numéro que
  dans 69 % des cas (JOURNAL_AUDIT_RAG.md, 09/12/2026). Numéro à deux chiffres :
  le siècle le plus proche de la date de parution (« 45-… » paru en 1946 est de
  1945, pas de 2045). Sans numéro : l'année de parution. 1977 : à partir du
  27 juin seulement.
- Écartés : textes quasi vides (< 200 caractères), textes déjà en base par un
  lot thématique (même URL, ces lots ont des notes et des corrections faites à
  la main), et les actes individuels sans portée générale (carrière des agents,
  bourses, naturalisations, mises en mission, envois en stage) : ils citent des
  personnes privées et ne répondent à aucune question d'usager. Les
  nominations restent : « qui dirige tel service » est une vraie question.
- Chaque fiche porte theme=jo_fonds : le lot entier se retire d'une commande.
- Découpage : `lot_commun.jo_fiches`, le même que les lots thématiques (groupes
  d'articles, titre et date de parution en tête de chaque fiche).
"""

import argparse
import collections
import json
import os
import re
import sys
import time
import unicodedata
import uuid

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, RACINE)
sys.path.insert(0, ICI)

for flux in (sys.stdout, sys.stderr):
    if hasattr(flux, "reconfigure"):
        flux.reconfigure(encoding="utf-8", errors="replace")

DOSSIER = os.path.join(RACINE, "data_jo")
TEXTES = os.path.join(DOSSIER, "textes.jsonl")
FICHES = os.path.join(DOSSIER, "fonds_fiches.jsonl")
RAPPORT = os.path.join(DOSSIER, "fonds_rapport.json")
JOURNAL = os.path.join(DOSSIER, "fonds_ingestion.log")
THEME = "jo_fonds"
PREFIXE = "jo"
INDEPENDANCE = "1977-06-27"
MIN_CARACTERES = 200
LOT = 128

# Actes individuels écartés (titre normalisé, sans accents, minuscules).
INDIVIDUELS = re.compile(
    r"titularis|avancement|reclass|integration d|mise a la retraite|admission a la retraite"
    r"|mise en disponibilit|detachement|\bconges?\b|radiation|tableau d.avancement|licenciement"
    r"|revocation|mutation|affectation|mise en mission|envoi en stage|\bbourses?\b|naturalis"
    r"|acquisition de la nationalite|perte de la nationalite|reintegration|mise a pied|sanction disciplinaire"
    r"|bureaux? de vote|assesseurs")

# Codes déjà en base, tirés de leur version consolidée (PDF) : leur texte
# d'origine au Journal officiel (souvent une version ancienne) ferait doublon,
# et un doublon PÉRIMÉ est pire qu'une absence — Claude citerait l'article
# d'avant la réforme. Les lois qui MODIFIENT un code restent : elles sont
# datées et disent ce qui a changé. La loi de 1986 sur les sociétés
# commerciales et son décret d'application sont remplacés par le Code de
# commerce, en base.
_CODES = (r"civil|de commerce|procedure civile|generale? des impots|de la route|penal|des douanes"
          r"|du travail|de la famille|des marches publics|minier|de l.environnement"
          r"|des investissements|des peches|des zones franches|de l.arbitrage|petrolier")
CODES_EN_BASE = re.compile(
    r"^(?!.*(?:modifi|completant|abrogeant|application|article))"
    r".*(?:portant|instituant|relati\w* au|refonte du|nouveau)\s+(?:nouveau\s+)?code\s+(?:" + _CODES + r")"
    r"|societes commerciales")

# Catégorie d'après les mots du titre ; la première qui correspond l'emporte.
CATEGORIES = [
    ("gouvernement", r"composition du gouvernement|membres du gouvernement|interim des fonctions|nomm|nomination"),
    ("protection_sociale", r"securite sociale|cnss|caisse nationale|retraite|pension|prestations familiales|mutuelle|handicap"),
    ("sante", r"sante|hopital|medic|pharmac|sanitaire|epidemi|vaccin"),
    ("education", r"enseignement|education|ecole|scolaire|universit|lycee|college|examen|baccalaureat|formation professionnelle"),
    ("travail", r"travail|emploi|salari|syndicat|smig|fonction publique|fonctionnaire|agents de l.etat"),
    ("economie", r"budget|loi de finances|finances|impot|fiscal|douan|tax|commerce|banque|monnaie|credit|investissement|compte administratif|tresor|prix"),
    ("energie", r"energie|electri|hydrocarbur|petrol|eau potable|\beau\b|onead|edd|gaz|solaire|geotherm|mines?\b"),
    ("transport", r"transport|route|routier|port\b|portuaire|aeroport|aerien|maritime|chemin de fer|ferroviaire|vehicule|permis de conduire"),
    ("numerique", r"telecom|numerique|poste|informatique|internet|communication electronique"),
    ("urbanisme", r"urbanisme|domaine|foncier|terrain|lotissement|habitat|logement|cadastre|construction"),
    ("securite", r"police|gendarmerie|defense|armee|forces armees|securite|prison|penitentiaire|douanier"),
    ("institution", r"assemblee nationale|constitution|conseil constitutionnel|cour supreme|cour des comptes|election|electoral|mediateur"),
    ("administration", r"organisation|attributions|direction|ministere|prefecture|region|commune|decentralisation|etat civil"),
]
CATEGORIES = [(c, re.compile(p)) for c, p in CATEGORIES]


def normaliser(texte: str) -> str:
    return unicodedata.normalize("NFKD", (texte or "").lower()).encode("ascii", "ignore").decode()


def annee_du_texte(t: dict):
    """Année du texte : celle du numéro, sinon celle de la parution (voir docstring)."""
    from detecter_textes_perimes import numero_de_reference
    parution = int(t["date"][:4]) if t.get("date") else None
    numero = numero_de_reference(t.get("reference"))
    if not numero:
        return parution
    tete = re.split(r"[-/]", numero)[0]
    if len(tete) == 4:
        return int(tete)
    v = int(tete)
    candidats = (1900 + v, 2000 + v)
    if parution:
        return min(candidats, key=lambda a: abs(a - parution))
    return 1900 + v if v >= 50 else 2000 + v


def apres_independance(t: dict, annee) -> bool:
    if not annee or annee > 2026:
        return False
    if annee > 1977:
        return True
    return annee == 1977 and (t.get("date") or "") >= INDEPENDANCE


def categorie(titre: str) -> str:
    n = normaliser(titre)
    for nom, motif in CATEGORIES:
        if motif.search(n):
            return nom
    return "lois"


def urls_en_base() -> set:
    """URL du Journal officiel déjà présentes dans la base active (hors jo_fonds)."""
    import embeddings as E
    from qdrant_client import QdrantClient
    qc = QdrantClient(url=E.lire_cle("QDRANT_URL"), api_key=E.lire_cle("QDRANT_API_KEY"), timeout=120)
    urls, suivant = set(), None
    while True:
        points, suivant = qc.scroll(E.collection_active(), limit=1000, offset=suivant,
                                    with_payload=["url", "theme"], with_vectors=False)
        for p in points:
            u = p.payload.get("url") or ""
            if "journalofficiel" in u and p.payload.get("theme") != THEME:
                urls.add(u.rstrip("/"))
        if suivant is None:
            return urls


def construire() -> int:
    import lot_commun as L
    deja = urls_en_base()
    compte = collections.Counter()
    fiches, par_categorie, par_decennie = [], collections.Counter(), collections.Counter()
    exclus_codes = []
    with open(TEXTES, encoding="utf-8") as f:
        for ligne in f:
            t = json.loads(ligne)
            compte["fonds"] += 1
            an = annee_du_texte(t)
            if not apres_independance(t, an):
                compte["avant_independance_ou_sans_date"] += 1
                continue
            titre = re.sub(r"\s+", " ", t.get("titre") or "").strip()
            if len((t.get("texte") or "").strip()) < MIN_CARACTERES:
                compte["quasi_vide"] += 1
                continue
            if (t.get("lien") or "").rstrip("/") in deja:
                compte["deja_en_base"] += 1
                continue
            if INDIVIDUELS.search(normaliser(titre)):
                compte["acte_individuel"] += 1
                continue
            if CODES_EN_BASE.search(normaliser(titre)):
                compte["code_deja_en_base"] += 1
                exclus_codes.append(titre[:120])
                continue
            cat = categorie(titre)
            try:
                morceaux = L.jo_fiches(PREFIXE, t["id"], {"titre": titre, "date": t.get("date"),
                                                          "texte": t["texte"], "link": t.get("lien"),
                                                          "signature": t.get("signature")},
                                       theme=THEME, category=cat)
            except Exception as erreur:
                compte["erreur_decoupage"] += 1
                print("  ! %s : %s" % (titre[:70], erreur))
                continue
            compte["textes_retenus"] += 1
            par_categorie[cat] += 1
            par_decennie[an // 10 * 10] += 1
            fiches.extend(morceaux)
    L.verifier_ids(fiches)
    with open(FICHES, "w", encoding="utf-8") as f:
        for x in fiches:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    caracteres = sum(len(x["document"]) for x in fiches)
    rapport = {"date": time.strftime("%Y-%m-%d %H:%M"), "compte": dict(compte),
               "fiches": len(fiches), "caracteres": caracteres,
               "jetons_estimes": int(caracteres / 3.5),
               "textes_par_categorie": dict(par_categorie.most_common()),
               "textes_par_decennie": dict(sorted(par_decennie.items())),
               "codes_exclus": exclus_codes}
    with open(RAPPORT, "w", encoding="utf-8") as f:
        json.dump(rapport, f, ensure_ascii=False, indent=1)
    print(json.dumps(rapport, ensure_ascii=False, indent=1))
    return 0


def journaliser(message: str) -> None:
    ligne = "%s  %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), message)
    print(ligne, flush=True)
    with open(JOURNAL, "a", encoding="utf-8") as f:
        f.write(ligne + "\n")


def identifiant(fiche: dict) -> str:
    # Même règle que lot_commun.ingest : l'ID Qdrant dérive de original_id.
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "amiin:" + fiche["original_id"]))


def client():
    import embeddings as E
    from qdrant_client import QdrantClient
    return QdrantClient(url=E.lire_cle("QDRANT_URL"), api_key=E.lire_cle("QDRANT_API_KEY"), timeout=180)


def ids_presents(qc, collection: str) -> set:
    from qdrant_client.models import FieldCondition, Filter, MatchValue
    filtre = Filter(must=[FieldCondition(key="theme", match=MatchValue(value=THEME))])
    ids, suivant = set(), None
    while True:
        points, suivant = qc.scroll(collection, scroll_filter=filtre, limit=1000, offset=suivant,
                                    with_payload=False, with_vectors=False)
        ids.update(str(p.id) for p in points)
        if suivant is None:
            return ids


def ingerer() -> int:
    import subprocess
    import embeddings as E
    from qdrant_client.models import PointStruct
    collection = E.collection_active()
    if E.fournisseur_actif() != "voyage":
        raise SystemExit("Refusé : le fonds du JO ne s'indexe qu'avec Voyage (quota Jina insuffisant).")
    fiches = [json.loads(l) for l in open(FICHES, encoding="utf-8")]
    qc = client()
    presents = ids_presents(qc, collection)
    restantes = [x for x in fiches if identifiant(x) not in presents]
    journaliser("début : %d fiches, %d déjà en base, %d à écrire dans %s"
                % (len(fiches), len(fiches) - len(restantes), len(restantes), collection))
    if not restantes:
        return 0
    if not presents:
        subprocess.run([sys.executable, os.path.join(ICI, "qdrant_backup.py"), "backup",
                        "--collection", collection], check=True)
        journaliser("sauvegarde faite avant la première écriture")
    jetons, debut = 0, time.time()
    for i in range(0, len(restantes), LOT):
        lot = restantes[i:i + LOT]
        vecteurs, n = E.vectoriser([x["document"] for x in lot], "document")
        jetons += n
        points = [PointStruct(id=identifiant(x), vector=v, payload=x) for x, v in zip(lot, vecteurs)]
        for essai in range(5):
            try:
                qc.upsert(collection, points, wait=True)
                break
            except Exception as erreur:
                if essai == 4:
                    raise
                time.sleep(10 * (essai + 1))
                print("  ! upsert : %s" % erreur)
        fait = min(i + LOT, len(restantes))
        if fait % (LOT * 20) < LOT or fait == len(restantes):
            journaliser("%d/%d écrites, %d jetons, %.0f s" % (fait, len(restantes), jetons, time.time() - debut))
    journaliser("TERMINÉ : %s compte %d fiches ; %d jetons Voyage"
                % (collection, qc.count(collection, exact=True).count, jetons))
    return 0


def retirer() -> int:
    import embeddings as E
    from qdrant_client.models import FieldCondition, Filter, FilterSelector, MatchValue
    qc = client()
    collection = E.collection_active()
    filtre = Filter(must=[FieldCondition(key="theme", match=MatchValue(value=THEME))])
    n = qc.count(collection, count_filter=filtre, exact=True).count
    qc.delete(collection, points_selector=FilterSelector(filter=filtre), wait=True)
    journaliser("RETRAIT : %d fiches jo_fonds retirées de %s" % (n, collection))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--construire", action="store_true")
    g.add_argument("--ingerer", action="store_true")
    g.add_argument("--retirer", action="store_true")
    a = ap.parse_args(argv)
    if a.construire:
        return construire()
    if a.ingerer:
        return ingerer()
    return retirer()


if __name__ == "__main__":
    sys.exit(main())
