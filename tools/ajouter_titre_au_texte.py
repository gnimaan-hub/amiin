# -*- coding: utf-8 -*-
"""Remet le sujet dans le texte des fiches découpées par fenêtre de mots.

Le défaut
---------
Les fiches d'avril 2026 ont été produites par des scrapers génériques qui
découpaient par fenêtre de mots. Les morceaux qui suivent le premier n'ont donc
plus leur sujet dans le corps : la fiche « Djibouti - Histoire (partie 2) »
commence à « escale de ravitaillement pour les navires sur une route
impériale ». Le mot « histoire » n'est nulle part dans le texte, et comme c'est
le texte qui est vectorisé, une question sur l'histoire de Djibouti n'a rien à
quoi s'accrocher dans la partie 2.

Mesuré le 09/12/2026 sur les 9 051 fiches : 157 fiches sont dans ce cas, dont
46 des 199 fiches Wikipédia. L'audit annonçait « les 199 fiches Wikipédia » :
c'est quatre fois moins, et réparti sur sept sources.

Pourquoi le correctif ne peut PAS s'appliquer partout
----------------------------------------------------
Préfixer le titre suppose que le titre dit de quoi parle la fiche. Vérifié
fiche par fiche le 09/12/2026, ce n'est pas toujours vrai, et là où c'est faux
le correctif aggrave le défaut au lieu de le réparer.

Les huit fiches « Visa et formalités d'entrée à Djibouti » de
guide.visitdjibouti.dj viennent d'une page de guide entière découpée : la
partie 4 traite de la poste et du climat, la partie 5 de l'aéroport et de la
location de voiture. Leur préfixer « Visa et formalités d'entrée » ferait
passer une fiche sur la location de voiture pour une fiche sur les visas — une
réponse fausse à une question fréquente, ce qui est pire que l'actuel silence.

Même refus pour justice.gouv.dj, dont le titre est lui-même un fragment de
phrase mal découpé (« Organigramme Le Cabinet du Ministre est composé d'un »),
pour banque-centrale.dj, dont les titres sont des noms de page sans contenu
(« Lois », « Actualités », « Organisation »), et pour les 13 fiches du Code
général des impôts, qui ne sont pas du texte mais des tables de concordance
brutes (« CGI 139 11.82.02 du CGI 128 11.12.01 du CGI 140 … ») : aucun titre ne
rend répondable une fiche qui ne contient aucune phrase.

D'où la liste blanche `SOURCES_SURES` ci-dessous, et le refus de traiter une
fiche faite surtout de nombres.

Ce que fait l'outil
-------------------
Il préfixe le titre au document, et re-vectorise la fiche — indispensable,
puisque le vecteur est calculé sur le texte : changer le texte sans changer le
vecteur ne servirait à rien du tout.

Il n'écrit que deux choses par fiche, le `document` et le vecteur. Il ne repasse
PAS la fiche par `normalize_payload` : `set_payload` fusionne les clés données,
et lui donner une fiche entière re-normaliserait au passage des fiches de
production, migration que personne n'a demandée.

Chaque passage écrit son journal dans `--journal` (par défaut
`tests/rag_eval/resultats/titres_ajoutes_<date>.json`), ce qui rend `--annuler`
exact : on retire le préfixe qu'on a posé, pas un préfixe deviné.

    python tools/ajouter_titre_au_texte.py                 # constat seul
    python tools/ajouter_titre_au_texte.py --ecrire        # applique
    python tools/ajouter_titre_au_texte.py --annuler J.json # revient en arriere
"""
import argparse
import datetime
import io
import json
import os
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import embeddings as _E  # noqa: E402
COLLECTION = _E.collection_active()   # Voyage 4 depuis le 10/12/2026
SEPARATEUR = "\n\n"
MODELE_JINA = "jina-embeddings-v3"
LOT_JINA = 64

for flux in (sys.stdout, sys.stderr):
    if hasattr(flux, "reconfigure"):
        flux.reconfigure(encoding="utf-8", errors="replace")


# ── Repérage ─────────────────────────────────────────────────────────────────

# Combien de caractères de tête on regarde : le sujet, s'il est là, est au
# début. Chercher dans la fiche entière ferait passer pour « titrée » une
# fiche dont le titre n'apparaît qu'au dernier paragraphe.
_TETE = 400
_MOTS_DU_TITRE = 4

# Sources dont le titre est un vrai libellé de sujet, vérifiées par échantillon
# le 09/12/2026. Wikipédia : « Djibouti - Histoire (partie 2) », le libellé vient
# du plan de l'article. egouv.dj : le nom de la démarche, et les morceaux
# parlent bien de cette démarche. Les codes : « Articles 1898 à 1902 | Du louage
# des choses », le chapitre est le sujet. Toute autre source est écartée par
# défaut : l'ajouter demande d'aller lire ses fiches d'abord.
SOURCES_SURES = frozenset({
    "Wikipedia FR",
    "egouv.dj",
    "presidence.dj",
    "cnss.dj",
    "Code Civil Djiboutien 2018",
    "Code Penal Djiboutien",
    "Code de Procedure Civile Djiboutien",
    "Code de Commerce Djiboutien",
    "Code des Douanes Djiboutien",
    "Code des Marches Publics Djiboutien",
    "Code Minier Djiboutien",
})

# Au-delà de cette part de nombres, la fiche est une grille ou une table de
# concordance, pas de la prose : aucun titre ne la rend répondable.
_PART_DE_NOMBRES_MAX = 0.35


def surtout_des_nombres(document: str) -> bool:
    mots = (document or "").split()
    if not mots:
        return True
    nombres = sum(1 for mot in mots if re.fullmatch(r"[0-9.,]+", mot))
    return nombres / len(mots) > _PART_DE_NOMBRES_MAX


def _sans_accents(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texte or "")
                   if unicodedata.category(c) != "Mn")


def _normaliser(texte: str) -> str:
    return re.sub(r"[^a-z0-9 ]", " ", _sans_accents(texte).lower())


def mots_porteurs(titre: str):
    """Les premiers mots du titre qui portent du sens (plus de 3 lettres)."""
    return [m for m in _normaliser(titre).split() if len(m) > 3][:_MOTS_DU_TITRE]


def titre_absent(titre: str, document: str) -> bool:
    """Le sujet annoncé par le titre manque-t-il au début du texte ?

    On exige la moitié des mots porteurs, pas tous : un titre comme « Djibouti
    - Bases militaires étrangères » peut légitimement ne pas répéter
    « Djibouti » dans un corps qui ne parle que de Djibouti.
    """
    porteurs = mots_porteurs(titre)
    if not porteurs:
        return False
    tete = _normaliser(document)[:_TETE]
    presents = sum(1 for mot in porteurs if mot in tete)
    return presents < max(1, len(porteurs) // 2)


# ── Accès ────────────────────────────────────────────────────────────────────

def _cle(nom: str):
    valeur = os.environ.get(nom)
    if valeur:
        return valeur
    chemin = os.path.join(os.path.dirname(__file__), "..", ".env")
    if not os.path.exists(chemin):
        return None
    for ligne in io.open(chemin, encoding="utf-8", errors="replace"):
        ligne = ligne.strip()
        if ligne.startswith(nom + "="):
            return ligne.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def client():
    from qdrant_client import QdrantClient
    url, api = _cle("QDRANT_URL"), _cle("QDRANT_API_KEY")
    if not url or not api:
        raise SystemExit("QDRANT_URL ou QDRANT_API_KEY manquante.")
    return QdrantClient(url=url, api_key=api, timeout=300)


def parcourir(cli):
    suivant = None
    while True:
        points, suivant = cli.scroll(
            COLLECTION, limit=1000, offset=suivant,
            with_payload=["title", "document", "type", "source"],
            with_vectors=False)
        for point in points:
            yield point
        if suivant is None:
            return


def vectoriser(textes):
    """Vecteurs du fournisseur actif (embeddings.py), mode document, par lots."""
    import truststore
    truststore.inject_into_ssl()
    import embeddings as E
    vecteurs, jetons = E.vectoriser(textes, "document")
    print("    %d/%d vectorisees" % (len(vecteurs), len(textes)))
    return vecteurs, jetons


# ── Constat ──────────────────────────────────────────────────────────────────

def relever(cli, toutes_sources=False):
    """(fiches à corriger, fiches écartées et pourquoi, total parcouru)."""
    a_corriger, ecartees, total = [], [], 0
    for point in parcourir(cli):
        total += 1
        titre = point.payload.get("title") or ""
        document = point.payload.get("document") or ""
        source = point.payload.get("source")
        if not titre or not document:
            continue
        if not titre_absent(titre, document):
            continue
        entree = {
            # L'identifiant NATIF, pas sa forme texte : la base mele 2 783
            # identifiants entiers (migration ChromaDB d'avril) et 6 268 UUID,
            # et Qdrant refuse un entier passe comme chaine — « value 24 is
            # not a valid point ID ».
            "id": point.id,
            "titre": titre,
            "source": source,
            "type": point.payload.get("type"),
            "debut_actuel": document[:90],
            "mots": len(document.split()),
        }
        if surtout_des_nombres(document):
            entree["ecartee_car"] = "surtout des nombres : grille ou table de concordance"
            ecartees.append(entree)
        elif not toutes_sources and source not in SOURCES_SURES:
            entree["ecartee_car"] = "source hors liste blanche : titre non verifie comme libelle de sujet"
            ecartees.append(entree)
        else:
            a_corriger.append(entree)
    return a_corriger, ecartees, total


def afficher(a_corriger, ecartees, total):
    import collections
    print("Base parcourue    : %d fiches" % total)
    print("Titre absent      : %d fiches" % (len(a_corriger) + len(ecartees)))
    print("  a corriger      : %d" % len(a_corriger))
    print("  ecartees        : %d (le titre les rendrait trompeuses ou ne les sauve pas)"
          % len(ecartees))
    print()
    if ecartees:
        print("Ecartees, par raison et par source :")
        for raison, nombre in collections.Counter(
                e["ecartee_car"] for e in ecartees).most_common():
            print("    %4d  %s" % (nombre, raison))
        for valeur, nombre in collections.Counter(
                e["source"] for e in ecartees).most_common(8):
            print("        %4d  %s" % (nombre, valeur))
        print()
    for libelle, cle in (("Par source", "source"), ("Par type", "type")):
        print("%s :" % libelle)
        for valeur, nombre in collections.Counter(
                e[cle] for e in a_corriger).most_common(10):
            print("    %4d  %s" % (nombre, valeur))
        print()
    print("Exemples :")
    for entree in a_corriger[:5]:
        print("    titre : %s" % entree["titre"][:74])
        print("    texte : %s" % entree["debut_actuel"][:74])


# ── Écriture ─────────────────────────────────────────────────────────────────

def appliquer(cli, a_corriger, journal_chemin):
    """Préfixe le titre et re-vectorise. Journal écrit AVANT l'écriture."""
    ids = [e["id"] for e in a_corriger]
    points = cli.retrieve(COLLECTION, ids=ids, with_payload=True, with_vectors=False)
    par_id = {str(p.id): p.payload for p in points}

    travaux = []
    for entree in a_corriger:
        charge = par_id.get(str(entree["id"]))
        if not charge:
            print("  ! fiche introuvable, ignoree : %s" % entree["id"])
            continue
        titre = charge.get("title") or ""
        ancien = charge.get("document") or ""
        prefixe = titre + SEPARATEUR
        if ancien.startswith(prefixe):
            continue                      # déjà corrigée : on ne double pas
        travaux.append({"id": entree["id"], "prefixe": prefixe,
                        "nouveau": prefixe + ancien,
                        "ancien_debut": ancien[:60]})

    if not travaux:
        print("Rien a faire : toutes les fiches visees sont deja corrigees.")
        return 0, 0

    vecteurs, jetons = vectoriser([t["nouveau"] for t in travaux])
    if len(vecteurs) != len(travaux):
        raise SystemExit("Jina a rendu %d vecteurs pour %d textes : on s'arrete."
                         % (len(vecteurs), len(travaux)))

    # Le journal part sur le disque avant la premiere ecriture : si la suite
    # casse en cours, --annuler sait quoi defaire.
    os.makedirs(os.path.dirname(journal_chemin) or ".", exist_ok=True)
    with io.open(journal_chemin, "w", encoding="utf-8") as flux:
        json.dump({"date": datetime.date.today().isoformat(),
                   "separateur": SEPARATEUR,
                   "fiches": [{"id": t["id"], "prefixe": t["prefixe"],
                               "ancien_debut": t["ancien_debut"]} for t in travaux]},
                  flux, ensure_ascii=False, indent=2)
    print("Journal ecrit : %s" % journal_chemin)

    ecrites = 0
    for travail, vecteur in zip(travaux, vecteurs):
        cli.set_payload(collection_name=COLLECTION,
                        payload={"document": travail["nouveau"]},
                        points=[travail["id"]])
        cli.update_vectors(collection_name=COLLECTION,
                           points=[{"id": travail["id"], "vector": vecteur}])
        ecrites += 1
        if ecrites % 25 == 0:
            print("    %d/%d ecrites" % (ecrites, len(travaux)))
    return ecrites, jetons


def annuler(cli, journal_chemin):
    """Retire le préfixe exact posé par un passage, et re-vectorise."""
    with io.open(journal_chemin, encoding="utf-8") as flux:
        journal = json.load(flux)
    fiches = journal["fiches"]
    points = cli.retrieve(COLLECTION, ids=[f["id"] for f in fiches],
                          with_payload=True, with_vectors=False)
    par_id = {str(p.id): p.payload for p in points}

    travaux = []
    for fiche in fiches:
        charge = par_id.get(str(fiche["id"]))
        if not charge:
            continue
        actuel = charge.get("document") or ""
        if not actuel.startswith(fiche["prefixe"]):
            print("  ! %s ne commence pas par le prefixe pose : laissee en place"
                  % fiche["id"])
            continue
        travaux.append({"id": fiche["id"],
                        "nouveau": actuel[len(fiche["prefixe"]):]})
    if not travaux:
        print("Rien a defaire.")
        return 0
    vecteurs, _ = vectoriser([t["nouveau"] for t in travaux])
    for travail, vecteur in zip(travaux, vecteurs):
        cli.set_payload(collection_name=COLLECTION,
                        payload={"document": travail["nouveau"]},
                        points=[travail["id"]])
        cli.update_vectors(collection_name=COLLECTION,
                           points=[{"id": travail["id"], "vector": vecteur}])
    return len(travaux)


def main(argv=None) -> int:
    aujourdhui = datetime.date.today().isoformat()
    defaut = os.path.join("tests", "rag_eval", "resultats",
                          "titres_ajoutes_%s.json" % aujourdhui)
    lecteur = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    lecteur.add_argument("--ecrire", action="store_true",
                         help="appliquer au lieu de seulement montrer")
    lecteur.add_argument("--journal", default=defaut,
                         help="ou ecrire le journal du passage")
    lecteur.add_argument("--annuler", default=None, metavar="JOURNAL",
                         help="defaire le passage decrit par ce journal")
    lecteur.add_argument("--json", default=None, help="ecrire le constat ici")
    lecteur.add_argument("--toutes-sources", action="store_true",
                         help="ignorer la liste blanche (a n'utiliser qu'apres "
                              "avoir lu les fiches de la source ajoutee)")
    args = lecteur.parse_args(argv)

    cli = client()

    if args.annuler:
        nombre = annuler(cli, args.annuler)
        print("%d fiche(s) remise(s) dans leur etat d'origine." % nombre)
        return 0

    a_corriger, ecartees, total = relever(cli, toutes_sources=args.toutes_sources)
    afficher(a_corriger, ecartees, total)

    if args.json:
        with io.open(args.json, "w", encoding="utf-8") as flux:
            json.dump({"fiches_en_base": total, "a_corriger": a_corriger,
                       "ecartees": ecartees,
                       "sources_sures": sorted(SOURCES_SURES)},
                      flux, ensure_ascii=False, indent=2)
        print()
        print("Constat ecrit : %s" % args.json)

    if not args.ecrire:
        mots = sum(e["mots"] for e in a_corriger)
        print()
        print("Cout de re-vectorisation estime : %d jetons Jina." % int(mots * 1.5))
        print("Rien n'a ete ecrit. Relancer avec --ecrire pour appliquer.")
        return 0

    ecrites, jetons = appliquer(cli, a_corriger, args.journal)
    print()
    print("%d fiche(s) corrigee(s), %d jetons Jina consommes." % (ecrites, jetons))
    print("Pour revenir en arriere : --annuler %s" % args.journal)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
