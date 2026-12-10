# -*- coding: utf-8 -*-
"""
Sauvegarde / restauration complète d'une collection Qdrant (vecteurs + payloads).

  python tools/qdrant_backup.py backup                     # -> _backups_qdrant/<collection>_<date>.jsonl.gz
  python tools/qdrant_backup.py restore <fichier> [--collection nom]   # recrée la collection puis réinsère

La restauration refuse d'écraser une collection existante non vide sauf avec --force.
"""
import argparse, datetime, gzip, json, os, sys
from pathlib import Path

from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
OUT_DIR = ROOT / "_backups_qdrant"


def client():
    return QdrantClient(url=os.environ["QDRANT_URL"], api_key=os.environ["QDRANT_API_KEY"], timeout=120)


def backup(collection: str) -> Path:
    c = client()
    info = c.get_collection(collection)
    OUT_DIR.mkdir(exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
    path = OUT_DIR / f"{collection}_{stamp}.jsonl.gz"
    n, off = 0, None
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(json.dumps({"_meta": {
            "collection": collection, "points_count": info.points_count,
            "vector_size": info.config.params.vectors.size,
            "distance": str(info.config.params.vectors.distance.value),
            "payload_indexes": {k: str(v.data_type.value) for k, v in (info.payload_schema or {}).items()},
            "date": stamp}}, ensure_ascii=False) + "\n")
        while True:
            pts, off = c.scroll(collection, limit=500, with_payload=True, with_vectors=True, offset=off)
            for p in pts:
                f.write(json.dumps({"id": p.id, "vector": p.vector, "payload": p.payload}, ensure_ascii=False) + "\n")
                n += 1
            if off is None:
                break
    if n != info.points_count:
        sys.exit(f"ERREUR : {n} points sauvegardés pour {info.points_count} attendus")
    print(f"OK : {n} points -> {path} ({path.stat().st_size/1e6:.1f} Mo)")
    return path


def restore(path: str, collection: str | None, force: bool):
    c = client()
    with gzip.open(path, "rt", encoding="utf-8") as f:
        meta = json.loads(f.readline())["_meta"]
        name = collection or meta["collection"]
        if c.collection_exists(name):
            if c.get_collection(name).points_count and not force:
                sys.exit(f"La collection '{name}' existe et n'est pas vide : relancer avec --force")
            c.delete_collection(name)
        c.create_collection(name, vectors_config=VectorParams(size=meta["vector_size"], distance=Distance.COSINE))
        batch, n = [], 0
        for line in f:
            r = json.loads(line)
            batch.append(PointStruct(id=r["id"], vector=r["vector"], payload=r["payload"]))
            if len(batch) == 200:
                c.upsert(name, batch); n += len(batch); batch = []
        if batch:
            c.upsert(name, batch); n += len(batch)
    from qdrant_client.models import PayloadSchemaType
    for field, kind in meta.get("payload_indexes", {}).items():
        c.create_payload_index(name, field, PayloadSchemaType(kind))
    print(f"OK : {n} points restaurés dans '{name}'")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["backup", "restore"])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--collection", default=None)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.action == "backup":
        if not a.collection:
            sys.path.insert(0, str(ROOT))
            import embeddings as E
            a.collection = E.collection_active()   # Voyage 4 depuis le 10/12/2026
        backup(a.collection)
    else:
        restore(a.file, a.collection, a.force)
