# -*- coding: utf-8 -*-
"""Moissonne l'intégralité du Journal officiel de Djibouti sur le disque.

Pourquoi
--------
Jusqu'ici chaque lot thématique interrogeait le Journal officiel par mots-clés
et ne ramenait que les textes de son thème. Résultat : la base connaît un texte
mais pas celui qui l'abroge, et le détecteur de textes périmés ne voit que les
relations dont les deux bouts sont déjà indexés. Mesuré le 09/12/2026 : 7 textes
périmés trouvés sur 9 051 fiches, ce qui est sûrement très en dessous du compte.

Le site expose son fonds par l'API WordPress, 58 226 textes au 09/12/2026, et
les formules d'abrogation vivent dans les **titres** (« Arrêté n° 2000-0002 …
abrogeant l'arrêté n° 83-0208 »). Moissonner le fonds entier une seule fois
donne donc le graphe complet des abrogations, et permet d'annoter les textes
de la base une fois pour de bon.

Ce que fait cet outil, et ce qu'il ne fait pas
---------------------------------------------
Il écrit sur le disque, et **rien d'autre** : ni Qdrant, ni Jina, ni le moindre
appel payant. Indexer ces 58 226 textes dans la base de recherche est une autre
décision, qui multiplierait la base par huit et demande d'être mesurée avant
d'être prise. Ici on se contente de ramener le fonds.

Reprise
-------
Le moissonnage est repris là où il s'est arrêté : la progression est notée dans
`etat.json` et les textes sont ajoutés au fur et à mesure dans `textes.jsonl`.
Couper puis relancer ne perd rien et ne retélécharge rien.

Les textes sont rangés par identifiant croissant, de sorte qu'un texte publié
pendant le moissonnage arrive à la fin et ne décale pas la pagination.

    python tools/moissonner_journal_officiel.py              # moissonne (reprend)
    python tools/moissonner_journal_officiel.py --compte      # taille du fonds, sans rien télécharger
    python tools/moissonner_journal_officiel.py --pages 5     # s'arrête après 5 pages (essai)
    python tools/moissonner_journal_officiel.py --resume      # ce qu'on a déjà sur le disque
"""
import argparse
import html
import io
import json
import os
import re
import sys
import time

API = "https://www.journalofficiel.dj/wp-json/wp/v2/texte-juridique"
PAR_PAGE = 100
ENTETES = {"User-Agent": "Mozilla/5.0 (compatible; recherche documentaire)"}

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DOSSIER = os.path.join(RACINE, "data_jo")
TEXTES = os.path.join(DOSSIER, "textes.jsonl")
ETAT = os.path.join(DOSSIER, "etat.json")

CHAMPS = "id,date,link,title,content,acf"

for flux in (sys.stdout, sys.stderr):
    if hasattr(flux, "reconfigure"):
        flux.reconfigure(encoding="utf-8", errors="replace")


# ── Mise en texte ────────────────────────────────────────────────────────────

_BALISE = re.compile(r"<[^>]+>")
_ESPACES = re.compile(r"[ \t ]+")
_LIGNES = re.compile(r"\n{2,}")


def en_texte(fragment: str) -> str:
    """HTML du Journal officiel → texte brut, sans dépendance externe.

    On ne passe pas par BeautifulSoup : le moissonnage traite 58 226 textes et
    n'a besoin que d'enlever les balises, pas de comprendre la page.
    """
    if not fragment:
        return ""
    brut = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", fragment)
    brut = re.sub(r"(?i)<br\s*/?>", "\n", brut)
    brut = re.sub(r"(?i)</(p|div|li|tr|h[1-6])\s*>", "\n", brut)
    brut = _BALISE.sub(" ", brut)
    brut = html.unescape(brut)
    brut = _ESPACES.sub(" ", brut)
    brut = "\n".join(ligne.strip() for ligne in brut.split("\n"))
    return _LIGNES.sub("\n", brut).strip()


def texte_du_json(entree: dict) -> dict:
    """Une entrée de l'API → la fiche qu'on garde sur le disque."""
    acf = entree.get("acf") or {}
    if not isinstance(acf, dict):
        acf = {}
    return {
        "id": entree.get("id"),
        "date": (entree.get("date") or "")[:10],
        "lien": entree.get("link"),
        "titre": en_texte((entree.get("title") or {}).get("rendered") or ""),
        "reference": acf.get("reference") or None,
        "signature": en_texte(acf.get("signature") or ""),
        "texte": en_texte((entree.get("content") or {}).get("rendered") or ""),
    }


# ── Réseau ───────────────────────────────────────────────────────────────────

def session():
    import truststore
    truststore.inject_into_ssl()
    import requests
    return requests.Session()


def demander(sess, params, essais=5):
    """Une requête, avec reprises. Renvoie la réponse ou None."""
    import requests
    for essai in range(essais):
        try:
            rep = sess.get(API, headers=ENTETES, params=params, timeout=120)
        except requests.RequestException as ex:
            print(f"    ! reseau : {ex}")
            time.sleep(4 * (essai + 1))
            continue
        if rep.status_code == 200:
            return rep
        if rep.status_code == 400:
            # WordPress répond 400 quand on demande une page au-delà du fonds.
            return rep
        print(f"    ! HTTP {rep.status_code}")
        time.sleep(4 * (essai + 1))
    return None


def compter(sess) -> int:
    rep = demander(sess, {"per_page": 1, "_fields": "id"})
    if rep is None or rep.status_code != 200:
        return 0
    return int(rep.headers.get("X-WP-Total") or 0)


# ── État sur le disque ───────────────────────────────────────────────────────

def lire_etat() -> dict:
    if not os.path.exists(ETAT):
        return {"derniere_page": 0, "ids": []}
    with io.open(ETAT, encoding="utf-8") as flux:
        return json.load(flux)


def ecrire_etat(etat: dict) -> None:
    os.makedirs(DOSSIER, exist_ok=True)
    provisoire = ETAT + ".tmp"
    with io.open(provisoire, "w", encoding="utf-8") as flux:
        json.dump(etat, flux, ensure_ascii=False)
    os.replace(provisoire, ETAT)


def ids_sur_disque() -> set:
    """Identifiants déjà moissonnés, relus du fichier de textes.

    L'état seul ne suffit pas : si l'outil est coupé entre l'ajout des textes
    et l'écriture de l'état, le fichier de textes est la seule vérité.
    """
    vus = set()
    if not os.path.exists(TEXTES):
        return vus
    with io.open(TEXTES, encoding="utf-8", errors="replace") as flux:
        for ligne in flux:
            ligne = ligne.strip()
            if not ligne:
                continue
            try:
                vus.add(json.loads(ligne)["id"])
            except (ValueError, KeyError):
                continue
    return vus


# ── Moissonnage ──────────────────────────────────────────────────────────────

def moissonner(pages_max=None, pause=0.5) -> dict:
    sess = session()
    total = compter(sess)
    if not total:
        print("Le fonds n'a pas pu etre compte : on s'arrete.")
        return {}
    pages = (total + PAR_PAGE - 1) // PAR_PAGE
    etat = lire_etat()
    deja = ids_sur_disque()
    depart = etat.get("derniere_page", 0) + 1
    print(f"Fonds : {total:,} textes, {pages} pages de {PAR_PAGE}.")
    print(f"Deja sur le disque : {len(deja):,} textes. Reprise a la page {depart}.")

    os.makedirs(DOSSIER, exist_ok=True)
    ajoutes = faites = 0
    with io.open(TEXTES, "a", encoding="utf-8") as sortie:
        for page in range(depart, pages + 1):
            if pages_max is not None and faites >= pages_max:
                print(f"Arret demande apres {faites} page(s).")
                break
            rep = demander(sess, {"per_page": PAR_PAGE, "page": page,
                                  "orderby": "id", "order": "asc",
                                  "_fields": CHAMPS})
            if rep is None:
                print(f"  page {page} : abandonnee apres plusieurs essais. "
                      f"Relancer l'outil reprendra ici.")
                break
            if rep.status_code == 400:
                print(f"  page {page} : au-dela du fonds, fin.")
                etat["derniere_page"] = page - 1
                break
            try:
                entrees = rep.json()
            except ValueError:
                print(f"  page {page} : reponse illisible, on s'arrete ici.")
                break
            if not entrees:
                etat["derniere_page"] = page
                break
            for entree in entrees:
                fiche = texte_du_json(entree)
                if fiche["id"] in deja:
                    continue
                sortie.write(json.dumps(fiche, ensure_ascii=False) + "\n")
                deja.add(fiche["id"])
                ajoutes += 1
            sortie.flush()
            etat["derniere_page"] = page
            etat["total_annonce"] = total
            ecrire_etat(etat)
            faites += 1
            if faites % 10 == 0 or page == pages:
                print(f"  page {page}/{pages} — {len(deja):,} textes sur le disque")
            time.sleep(pause)

    etat["total_annonce"] = total
    ecrire_etat(etat)
    print(f"\n{ajoutes:,} texte(s) ajoute(s). {len(deja):,} au total dans {TEXTES}")
    if len(deja) < total:
        print(f"Il reste {total - len(deja):,} texte(s) : relancer l'outil pour continuer.")
    return {"total": total, "sur_disque": len(deja), "ajoutes": ajoutes}


def resume() -> None:
    etat = lire_etat()
    vus = ids_sur_disque()
    poids = os.path.getsize(TEXTES) / 1e6 if os.path.exists(TEXTES) else 0
    print(f"Textes sur le disque : {len(vus):,}")
    print(f"Fonds annonce        : {etat.get('total_annonce') or '?'}")
    print(f"Derniere page faite  : {etat.get('derniere_page', 0)}")
    print(f"Fichier              : {TEXTES} ({poids:.1f} Mo)")


def main() -> None:
    lecteur = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    lecteur.add_argument("--compte", action="store_true",
                         help="taille du fonds, sans rien telecharger")
    lecteur.add_argument("--resume", action="store_true",
                         help="ce qu'on a deja sur le disque")
    lecteur.add_argument("--pages", type=int, default=None,
                         help="s'arreter apres N pages (essai)")
    lecteur.add_argument("--pause", type=float, default=0.5,
                         help="secondes entre deux pages (defaut 0,5)")
    args = lecteur.parse_args()

    if args.resume:
        return resume()
    if args.compte:
        print(f"Fonds : {compter(session()):,} textes")
        return
    moissonner(pages_max=args.pages, pause=args.pause)


if __name__ == "__main__":
    main()
