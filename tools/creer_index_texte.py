# -*- coding: utf-8 -*-
"""Crée les index plein texte nécessaires à la recherche par mots exacts.

La collection n'a que des index `keyword` sur des étiquettes (type, category,
source…) et aucun index sur le texte. Résultat mesuré le 9 décembre 2026 :
« Que dit la démarche PROC-29 ? » ne ramène aucune fiche pertinente dans les 30
premières, parce qu'un vecteur de sens ne voit pas une référence.

Un index plein texte se construit côté serveur, à partir du texte déjà stocké :
aucune fiche n'est modifiée, aucun vecteur n'est recalculé, rien n'est facturé
chez Jina.

    python tools/creer_index_texte.py --simulation   # montre ce qui serait fait
    python tools/creer_index_texte.py
    python tools/creer_index_texte.py --supprimer    # revient en arrière

Le tokeniseur retenu est `word` : il découpe sur tout ce qui n'est pas
alphanumérique, donc « PROC-29 » devient les jetons « proc » et « 29 », et
« arrêté 2016-199 » devient « arrete », « 2016 », « 199 ». Une recherche
plein texte exige alors que **tous** les jetons soient présents dans la fiche,
ce qui retrouve la référence exacte sans ramener ses voisines : « 29 » ne
matche pas « PROC-290 », dont le jeton est « 290 ».
"""

import argparse
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import embeddings as _E  # noqa: E402
COLLECTION = _E.collection_active()   # Voyage 4 depuis le 10/12/2026

# Champs où une référence peut apparaître. `document` porte le texte de la
# fiche, `title` son intitulé — c'est là que vivent « PROC-29 » et les numéros
# d'arrêtés.
CHAMPS = ("document", "title")

for flux in (sys.stdout, sys.stderr):
    if hasattr(flux, "reconfigure"):
        flux.reconfigure(encoding="utf-8", errors="replace")


def _cle(nom: str) -> str:
    valeur = os.environ.get(nom, "")
    if valeur:
        return valeur
    chemin = os.path.join(RACINE, ".env")
    if os.path.exists(chemin):
        with open(chemin, encoding="utf-8") as f:
            for ligne in f:
                ligne = ligne.strip()
                if ligne.startswith(nom + "="):
                    return ligne.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def client():
    from qdrant_client import QdrantClient
    url, cle = _cle("QDRANT_URL"), _cle("QDRANT_API_KEY")
    if not url or not cle:
        raise SystemExit("QDRANT_URL ou QDRANT_API_KEY absente (.env).")
    return QdrantClient(url=url, api_key=cle, timeout=120)


def etat(qc) -> dict:
    info = qc.get_collection(COLLECTION)
    return dict(info.payload_schema or {})


def main(argv=None) -> int:
    parseur = argparse.ArgumentParser(description="Index plein texte pour la recherche hybride.")
    parseur.add_argument("--simulation", action="store_true", help="ne rien écrire")
    parseur.add_argument("--supprimer", action="store_true", help="retirer les index plein texte")
    args = parseur.parse_args(argv)

    from qdrant_client.models import TextIndexParams, TextIndexType, TokenizerType

    qc = client()
    avant = etat(qc)
    fiches = qc.count(COLLECTION, exact=True).count
    print("Collection « %s » : %d fiches, %d index de payload."
          % (COLLECTION, fiches, len(avant)))
    for champ in CHAMPS:
        present = champ in avant
        print("  %-10s %s" % (champ, "index déjà présent" if present else "pas d'index"))

    if args.simulation:
        action = "supprimerait" if args.supprimer else "créerait"
        print()
        print("Simulation : on %s l'index plein texte sur %s."
              % (action, " et ".join(CHAMPS)))
        print("Aucune fiche n'est modifiée dans les deux cas ; les vecteurs ne bougent pas.")
        return 0

    for champ in CHAMPS:
        if args.supprimer:
            if champ not in avant:
                print("  %-10s rien à supprimer" % champ)
                continue
            qc.delete_payload_index(collection_name=COLLECTION, field_name=champ, wait=True)
            print("  %-10s index supprimé" % champ)
            continue

        if champ in avant:
            print("  %-10s déjà indexé, rien à faire" % champ)
            continue
        qc.create_payload_index(
            collection_name=COLLECTION,
            field_name=champ,
            field_schema=TextIndexParams(
                type=TextIndexType.TEXT,
                tokenizer=TokenizerType.WORD,
                min_token_len=1,      # « 29 » dans PROC-29 doit rester un jeton
                max_token_len=40,
                lowercase=True,
            ),
            wait=True,
        )
        print("  %-10s index plein texte créé (tokeniseur word)" % champ)

    apres = etat(qc)
    print()
    print("Index de payload : %d avant, %d après. Fiches : %d (inchangé : %s)."
          % (len(avant), len(apres), qc.count(COLLECTION, exact=True).count,
             qc.count(COLLECTION, exact=True).count == fiches))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
