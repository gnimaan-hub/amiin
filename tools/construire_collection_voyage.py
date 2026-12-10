# -*- coding: utf-8 -*-
"""Construit une copie Voyage 4 de la base, à côté de la production, pour comparer.

Lit `djibouti_knowledge` en LECTURE SEULE (textes et métadonnées, sans les
vecteurs Jina), recalcule chaque vecteur avec Voyage en mode « document », et
écrit le tout dans une AUTRE collection (`djibouti_knowledge_voyage4` par
défaut). Mêmes identifiants, mêmes payloads, octet pour octet : seule la
nature du vecteur change, ce qui rend la comparaison juste.

    python tools/construire_collection_voyage.py --simulation   # estime, n'écrit rien
    python tools/construire_collection_voyage.py                # construit / reprend
    python tools/construire_collection_voyage.py --supprimer    # efface la copie Voyage

Garde-fous :
  - refuse d'écrire dans la collection source ou dans `djibouti_knowledge` ;
  - un manifeste (`docs/collection_<cible>.json`) note le modèle et la
    dimension ; une reprise avec un autre modèle est refusée, car elle
    mélangerait deux espaces de vecteurs dans la même collection ;
  - reprise sans doublon : les fiches déjà présentes dans la cible sont sautées ;
  - à la fin, les index de la production sont recréés (keyword de `kb_schema`
    et plein texte sur `document` / `title`). Sans l'index plein texte, la
    recherche par références échouerait EN SILENCE côté Voyage
    (`fusionner_references` avale l'erreur) et fausserait la comparaison.

Coût : ~4 à 5 M jetons pour 9 051 fiches, couverts par les 200 M jetons
gratuits de Voyage (0,60 $ environ sans eux avec voyage-4-large).
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, RACINE)

for flux in (sys.stdout, sys.stderr):
    if hasattr(flux, "reconfigure"):
        flux.reconfigure(encoding="utf-8", errors="replace")

import embeddings as E  # noqa: E402

SOURCE = "djibouti_knowledge"
CIBLE = "djibouti_knowledge_voyage4"
PROTEGEES = {"djibouti_knowledge"}

# ~3,5 caractères par jeton en français : sert à estimer et à composer les
# lots sous le plafond de 120 000 jetons par requête de voyage-4-large.
CARS_PAR_JETON = 3.5
JETONS_MAX_PAR_LOT = 60_000      # moitié du plafond : marge pour l'arabe, mal estimé
TEXTES_MAX_PAR_LOT = 128


def client():
    from qdrant_client import QdrantClient
    url, cle = E.lire_cle("QDRANT_URL", RACINE), E.lire_cle("QDRANT_API_KEY", RACINE)
    if not url or not cle:
        raise SystemExit("QDRANT_URL ou QDRANT_API_KEY absente (.env).")
    return QdrantClient(url=url, api_key=cle, timeout=180)


def chemin_manifeste(cible: str) -> str:
    return os.path.join(RACINE, "docs", "collection_%s.json" % cible)


def lire_source(qc, source: str) -> list:
    """Toutes les fiches de la source : (id, payload). Jamais les vecteurs."""
    fiches, curseur = [], None
    while True:
        points, curseur = qc.scroll(source, limit=500, offset=curseur,
                                    with_payload=True, with_vectors=False)
        fiches.extend((p.id, p.payload) for p in points)
        if curseur is None:
            return fiches


def ids_presents(qc, cible: str) -> set:
    presents, curseur = set(), None
    while True:
        points, curseur = qc.scroll(cible, limit=1000, offset=curseur,
                                    with_payload=False, with_vectors=False)
        presents.update(str(p.id) for p in points)
        if curseur is None:
            return presents


def lots(fiches: list):
    """Découpe en lots sous le plafond de jetons et de textes par requête."""
    lot, jetons = [], 0
    for fiche in fiches:
        estime = len(fiche[1].get("document") or "") / CARS_PAR_JETON + 16
        if lot and (jetons + estime > JETONS_MAX_PAR_LOT or len(lot) >= TEXTES_MAX_PAR_LOT):
            yield lot
            lot, jetons = [], 0
        lot.append(fiche)
        jetons += estime
    if lot:
        yield lot


def creer_index(qc, cible: str) -> None:
    import kb_schema as S
    from qdrant_client.models import TextIndexParams, TextIndexType, TokenizerType
    cres = S.ensure_indexes(qc, cible)
    print("  index keyword créés : %s" % (", ".join(cres) or "aucun (déjà là)"))
    existants = set((qc.get_collection(cible).payload_schema or {}).keys())
    for champ in ("document", "title"):
        if champ in existants:
            continue
        # Mêmes réglages que tools/creer_index_texte.py pour la production.
        qc.create_payload_index(
            collection_name=cible, field_name=champ, wait=True,
            field_schema=TextIndexParams(type=TextIndexType.TEXT, tokenizer=TokenizerType.WORD,
                                         min_token_len=1, max_token_len=40, lowercase=True))
        print("  index plein texte créé : %s" % champ)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Copie Voyage 4 de la base, pour comparaison.")
    p.add_argument("--source", default=SOURCE)
    p.add_argument("--cible", default=CIBLE)
    p.add_argument("--modele", default=E.VOYAGE_MODELE_DOCUMENTS,
                   help="modèle Voyage pour les documents (défaut voyage-4-large)")
    p.add_argument("--dimension", type=int, default=E.VOYAGE_DIMENSION, choices=(256, 512, 1024, 2048))
    p.add_argument("--simulation", action="store_true", help="estimer sans rien écrire ni appeler Voyage")
    p.add_argument("--limite", type=int, default=0, help="ne traiter que N fiches (essai)")
    p.add_argument("--supprimer", action="store_true", help="supprimer la collection cible")
    a = p.parse_args(argv)

    if a.cible in PROTEGEES or a.cible == a.source:
        raise SystemExit("Refusé : « %s » est une collection protégée ou la source." % a.cible)

    from qdrant_client.models import Distance, PointStruct, VectorParams
    qc = client()
    existe = qc.collection_exists(a.cible) if hasattr(qc, "collection_exists") else \
        a.cible in {c.name for c in qc.get_collections().collections}

    if a.supprimer:
        if not existe:
            print("La collection « %s » n'existe pas." % a.cible)
            return 0
        qc.delete_collection(a.cible)
        if os.path.exists(chemin_manifeste(a.cible)):
            os.remove(chemin_manifeste(a.cible))
        print("Collection « %s » supprimée (la production n'est pas touchée)." % a.cible)
        return 0

    fiches = lire_source(qc, a.source)
    if a.limite:
        fiches = fiches[:a.limite]
    caracteres = sum(len(f[1].get("document") or "") for f in fiches)
    estime = caracteres / CARS_PAR_JETON
    prix = {"voyage-4-large": 0.12, "voyage-4": 0.06, "voyage-4-lite": 0.02}.get(a.modele, 0.12)
    sans_doc = [str(i) for i, pl in fiches if not (pl.get("document") or "").strip()]
    print("Source « %s » : %d fiches, %s caractères, ~%.1f M jetons estimés"
          % (a.source, len(fiches), format(caracteres, ","), estime / 1e6))
    print("Modèle : %s, %d dimensions -> « %s »" % (a.modele, a.dimension, a.cible))
    print("Coût hors quota gratuit : ~%.2f $ (0 $ dans les 200 M jetons gratuits)" % (estime / 1e6 * prix))
    if sans_doc:
        print("  ! %d fiche(s) sans texte, copiées avec le vecteur d'un texte vide : %s"
              % (len(sans_doc), ", ".join(sans_doc[:5])))

    manifeste = chemin_manifeste(a.cible)
    if existe and os.path.exists(manifeste):
        with open(manifeste, encoding="utf-8") as f:
            m = json.load(f)
        if (m.get("modele"), m.get("dimension")) != (a.modele, a.dimension):
            raise SystemExit("Refusé : « %s » a été construite avec %s/%s, pas %s/%s. "
                             "La reprendre mélangerait deux espaces de vecteurs. "
                             "Utiliser --supprimer d'abord, ou une autre --cible."
                             % (a.cible, m.get("modele"), m.get("dimension"), a.modele, a.dimension))
    elif existe:
        raise SystemExit("Refusé : « %s » existe sans manifeste, son modèle est inconnu." % a.cible)

    deja = ids_presents(qc, a.cible) if existe else set()
    a_faire = [f for f in fiches if str(f[0]) not in deja]
    print("Déjà présentes dans la cible : %d | à vectoriser : %d" % (len(deja), len(a_faire)))

    if a.simulation:
        print("\nSimulation : rien n'a été écrit, Voyage n'a pas été appelé.")
        return 0

    cle = E.lire_cle("VOYAGE_API_KEY", RACINE)
    if not cle:
        raise SystemExit("VOYAGE_API_KEY absente : l'ajouter dans .env (VOYAGE_API_KEY=pa-...).")

    if not existe:
        qc.create_collection(a.cible, vectors_config=VectorParams(size=a.dimension, distance=Distance.COSINE))
        print("Collection « %s » créée (cosinus, %d dimensions)." % (a.cible, a.dimension))
    os.makedirs(os.path.dirname(manifeste), exist_ok=True)
    with open(manifeste, "w", encoding="utf-8") as f:
        json.dump({"collection": a.cible, "source": a.source, "fournisseur": "voyage",
                   "modele": a.modele, "dimension": a.dimension, "type_texte": "document",
                   "requete_compatible": "toute la famille voyage-4 (input_type=query)",
                   "commence_le": datetime.now().isoformat(timespec="seconds")},
                  f, ensure_ascii=False, indent=2)

    jetons, faits, debut = 0, 0, time.time()
    for lot in lots(a_faire):
        textes = [(pl.get("document") or " ") for _, pl in lot]
        vecteurs, n = E.voyage(textes, "document", cle, modele=a.modele, dimension=a.dimension)
        jetons += n
        points = [PointStruct(id=i, vector=v, payload=pl) for (i, pl), v in zip(lot, vecteurs)]
        for essai in range(4):
            try:
                qc.upsert(a.cible, points, wait=True)
                break
            except Exception:
                if essai == 3:
                    raise
                time.sleep(10 * (essai + 1))
        faits += len(lot)
        print("  %d/%d  (%s jetons, %.0f s)" % (faits, len(a_faire), format(jetons, ","), time.time() - debut),
              flush=True)

    creer_index(qc, a.cible)
    n_cible = qc.count(a.cible, exact=True).count
    n_source = qc.count(a.source, exact=True).count
    with open(manifeste, encoding="utf-8") as f:
        m = json.load(f)
    m.update({"termine_le": datetime.now().isoformat(timespec="seconds"), "fiches": n_cible,
              "fiches_source": n_source, "jetons_cette_passe": jetons})
    with open(manifeste, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)

    print("\nTERMINÉ : %d fiches dans « %s », %d dans la source. Jetons Voyage cette passe : %s"
          % (n_cible, a.cible, n_source, format(jetons, ",")))
    if not a.limite and n_cible != n_source:
        print("  ! Écart de %d fiches : relancer le script pour compléter." % (n_source - n_cible))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
