# -*- coding: utf-8 -*-
"""Tient la collection de sauvegarde à jour après la bascule vers Voyage 4.

Depuis le 10/12/2026, la production lit et écrit `djibouti_knowledge_voyage4`
(Voyage 4 large). L'ancienne collection Jina `djibouti_knowledge` est gardée
intacte comme point de retour. Mais toute fiche ajoutée, corrigée ou retirée
après la bascule n'y est pas. Ce script la remet au même contenu que la
collection active, avec des vecteurs Jina :

  - fiche absente de la sauvegarde, ou payload différent -> revectorisée en
    Jina (mode passage) puis écrite, même identifiant, même payload ;
  - fiche présente dans la sauvegarde mais plus dans la source -> retirée.

    python tools/synchroniser_sauvegarde_jina.py              # constat seul, n'écrit rien
    python tools/synchroniser_sauvegarde_jina.py --appliquer  # sauvegarde fichier puis écrit

Le sens inverse marche aussi (remettre la copie Voyage à niveau après un retour
à Jina) : --source djibouti_knowledge --cible djibouti_knowledge_voyage4.
Le modèle d'écriture se déduit de la cible : « voyage » dans le nom -> Voyage.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, RACINE)

for flux in (sys.stdout, sys.stderr):
    if hasattr(flux, "reconfigure"):
        flux.reconfigure(encoding="utf-8", errors="replace")

import embeddings as E  # noqa: E402

LOT = 64


def empreinte(payload: dict) -> str:
    return hashlib.sha1(json.dumps(payload, sort_keys=True, ensure_ascii=False)
                        .encode("utf-8")).hexdigest()


def lire(qc, collection: str) -> dict:
    """{id: (empreinte, payload)} sans les vecteurs."""
    fiches, suivant = {}, None
    while True:
        points, suivant = qc.scroll(collection, limit=1000, offset=suivant,
                                    with_payload=True, with_vectors=False)
        for p in points:
            fiches[str(p.id)] = (empreinte(p.payload or {}), p.payload or {})
        if suivant is None:
            return fiches


def ecarts(source: dict, cible: dict) -> tuple:
    a_ecrire = [i for i, (h, _) in source.items() if i not in cible or cible[i][0] != h]
    a_retirer = [i for i in cible if i not in source]
    return a_ecrire, a_retirer


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--source", default=E.COLLECTION_VOYAGE)
    ap.add_argument("--cible", default=E.COLLECTION_JINA)
    ap.add_argument("--appliquer", action="store_true", help="écrire (sinon constat seul)")
    a = ap.parse_args(argv)
    if a.source == a.cible:
        raise SystemExit("Source et cible identiques.")
    fournisseur = "voyage" if "voyage" in a.cible else "jina"
    E.verifier_couple(fournisseur, a.cible)

    from qdrant_client import QdrantClient
    from qdrant_client.models import PointIdsList, PointStruct
    qc = QdrantClient(url=E.lire_cle("QDRANT_URL", RACINE),
                      api_key=E.lire_cle("QDRANT_API_KEY", RACINE), timeout=120)
    source, cible = lire(qc, a.source), lire(qc, a.cible)
    a_ecrire, a_retirer = ecarts(source, cible)
    print("source %s : %d fiches | cible %s (%s) : %d fiches"
          % (a.source, len(source), a.cible, fournisseur, len(cible)))
    print("à écrire : %d | à retirer : %d" % (len(a_ecrire), len(a_retirer)))
    if not a.appliquer or not (a_ecrire or a_retirer):
        if not a.appliquer:
            print("[CONSTAT] rien n'a été écrit (ajouter --appliquer).")
        return 0

    subprocess.run([sys.executable, os.path.join(ICI, "qdrant_backup.py"), "backup",
                    "--collection", a.cible], check=True)
    jetons = 0
    for debut in range(0, len(a_ecrire), LOT):
        ids = a_ecrire[debut:debut + LOT]
        payloads = [source[i][1] for i in ids]
        vecteurs, n = E.vectoriser([p.get("document", "") for p in payloads], "document",
                                   fournisseur=fournisseur)
        jetons += n
        qc.upsert(a.cible, [PointStruct(id=i, vector=v, payload=p)
                            for i, v, p in zip(ids, vecteurs, payloads)], wait=True)
        print("  %d/%d écrites" % (min(debut + LOT, len(a_ecrire)), len(a_ecrire)), flush=True)
    if a_retirer:
        qc.delete(a.cible, points_selector=PointIdsList(points=a_retirer), wait=True)
    print("TERMINÉ | %s : %d fiches | %d jetons %s"
          % (a.cible, qc.count(a.cible, exact=True).count, jetons, fournisseur))
    return 0


if __name__ == "__main__":
    sys.exit(main())
