# -*- coding: utf-8 -*-
"""
normaliser_base.py — Met toutes les fiches existantes de `djibouti_knowledge` au schéma kb_schema.

  python tools/normaliser_base.py --dry-run     # valide et affiche le résultat, n'écrit rien
  python tools/normaliser_base.py               # écrit (faire une sauvegarde avant : tools/qdrant_backup.py)

- Les fiches type=annuaire sont ignorées (elles sont réindexées par indexer_annuaire_qdrant.py).
- Seules les fiches dont le texte change (retrait des « nan ») sont ré-embeddées via Jina ;
  les autres gardent leur vecteur, seul le payload est remplacé.
"""
import argparse, os, sys
from collections import Counter
from pathlib import Path

import requests
from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import OverwritePayloadOperation, PointStruct, SetPayload

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")
import kb_schema as S  # noqa: E402

COL = "djibouti_knowledge"
# Les vecteurs actuels ont été recalculés (Jina v3) lors de la reconstruction du 25/11/2026
LEGACY_DATE = "2026-11-25"


def legacy_type(p: dict) -> str:
    t = p.get("type")
    if t == "annuaire":
        return "annuaire"
    if p.get("category") == "lois":
        return "loi_article"
    if t == "annuaire_entree":
        return "etablissement"
    if t == "fiche_sectorielle":
        return "fiche_pratique"
    if p.get("source") == "Wikipedia FR":
        return "encyclopedie"
    return "page_web"


def jina(texts):
    r = requests.post("https://api.jina.ai/v1/embeddings",
                      headers={"Authorization": f"Bearer {os.environ['JINA_API_KEY']}"},
                      json={"model": "jina-embeddings-v3", "input": texts, "task": "retrieval.passage"},
                      timeout=60)
    r.raise_for_status()
    d = r.json()
    return [x["embedding"] for x in d["data"]], d.get("usage", {}).get("total_tokens", 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    c = QdrantClient(url=os.environ["QDRANT_URL"], api_key=os.environ["QDRANT_API_KEY"], timeout=120)

    pts, off = [], None
    while True:
        r, off = c.scroll(COL, limit=1000, with_payload=True, offset=off)
        pts += r
        if off is None:
            break

    payload_only, reembed, errors = [], [], []
    for p in pts:
        t = legacy_type(p.payload)
        if t == "annuaire":
            continue
        try:
            new = S.normalize_payload(p.payload, type_=t, date=LEGACY_DATE)
        except ValueError as e:
            errors.append(str(e)); continue
        if t == "etablissement":
            cleaned = S.clean_document(new["document"])
            if cleaned != new["document"]:
                new["document"] = cleaned
                new["date_indexation"] = S.today()
                reembed.append((p.id, new)); continue
        payload_only.append((p.id, new))

    print(f"Points lus : {len(pts)} | payload seul : {len(payload_only)} | ré-embeddés : {len(reembed)} | erreurs : {len(errors)}")
    for e in errors[:20]:
        print("  ERREUR", e)
    allnew = [n for _, n in payload_only + reembed]
    print("types     :", Counter(n["type"] for n in allnew).most_common())
    print("catégories:", Counter(n["category"] for n in allnew).most_common())
    print("champs    :", Counter(k for n in allnew for k in n).most_common())
    if reembed:
        old = next(p.payload["document"] for p in pts if p.id == reembed[0][0])
        print("\nEx. nettoyage :\n  AVANT :", old[:300].replace("\n", " / "), "\n  APRÈS :", reembed[0][1]["document"][:300].replace("\n", " / "))
    if errors:
        sys.exit("Erreurs de validation : rien n'a été écrit.")
    if a.dry_run:
        print("\n[DRY RUN] rien n'a été écrit.")
        return

    created = S.ensure_indexes(c, COL)
    print("Index créés :", created)
    for i in range(0, len(payload_only), 200):
        ops = [OverwritePayloadOperation(overwrite_payload=SetPayload(payload=n, points=[pid]))
               for pid, n in payload_only[i:i + 200]]
        c.batch_update_points(COL, ops, wait=True)
        print(f"  payloads {min(i + 200, len(payload_only))}/{len(payload_only)}")
    tokens = 0
    for i in range(0, len(reembed), 50):
        chunk = reembed[i:i + 50]
        vecs, tk = jina([n["document"] for _, n in chunk])
        tokens += tk
        c.upsert(COL, [PointStruct(id=pid, vector=v, payload=n) for (pid, n), v in zip(chunk, vecs)], wait=True)
    print(f"Terminé. Ré-embeddés : {len(reembed)} ({tokens} tokens Jina)")


if __name__ == "__main__":
    main()
