# -*- coding: utf-8 -*-
# --- GARDE-FOU (archive le 09/12/2026) ---------------------------------------
# Ce script ecrit dans la base Qdrant de PRODUCTION et il est perime.
# Il supprime puis reecrit les fiches du gouvernement dans le Qdrant de
# production, en ancien format. Remplace par scraper_gouvernement.py
# (collect -> build -> ingest).
# Il ne doit plus etre relance : voir archives/README.md.
# Pour l'executer sciemment : AMIIN_ARCHIVE_AUTORISEE=oui
import os as _os_garde
import sys as _sys_garde

if _os_garde.environ.get("AMIIN_ARCHIVE_AUTORISEE") != "oui":
    _sys_garde.exit(
        "Refus : script archive qui ecrit dans le Qdrant de production.\n"
        "Voir archives/README.md.\n"
        "Pour l'executer malgre tout : AMIIN_ARCHIVE_AUTORISEE=oui"
    )
# -----------------------------------------------------------------------------

"""
Mise a jour ponctuelle : composition du gouvernement + attributions des ministeres
(presidence.dj). Remplace les chunks obsoletes (ancien gouvernement, decret 2021)
par le contenu a jour (decret 2026-105/PRE).
"""
import os
import re
import sys
import time
import uuid

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv('d:/projet/Agent_Amiin/.env')

from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue, PointStruct

QDRANT_COLLECTION = 'djibouti_knowledge'
JINA_MODEL = 'jina-embeddings-v3'
SOURCE_TAG = 'presidence.dj'
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0'}

URL_COMPOSITION = 'https://www.presidence.dj/composition'
URL_ATTRIB_OLD = 'https://www.presidence.dj/page/attributions-des-ministeres'
URL_ATTRIB_NEW = 'https://www.presidence.dj/page/attributions-des-ministeres-2'


def nettoyer_texte(t):
    t = re.sub(r'\n{3,}', '\n\n', t)
    t = re.sub(r'[ \t]{2,}', ' ', t)
    return t.strip()


def get_page_text(url):
    r = requests.get(url, headers=HEADERS, timeout=25)
    r.raise_for_status()
    r.encoding = r.apparent_encoding or 'utf-8'
    soup = BeautifulSoup(r.text, 'html.parser')
    for t in soup(['script', 'style', 'nav', 'header', 'footer']):
        t.decompose()
    return nettoyer_texte(soup.get_text('\n', strip=True))


def chunker(texte, max_mots=420):
    mots = texte.split()
    if len(mots) <= max_mots:
        return [texte]
    chunks, step = [], max_mots - 40
    for i in range(0, len(mots), step):
        sous = ' '.join(mots[i:i + max_mots])
        if len(sous.split()) >= 15:
            chunks.append(sous)
    return chunks


# ── 1. Composition du gouvernement ───────────────────────────────────────────

print("Recuperation de la composition du gouvernement...")
texte_composition = get_page_text(URL_COMPOSITION)
print(f"  {len(texte_composition.split())} mots")

morceaux_composition = chunker(texte_composition, max_mots=500)
chunks_composition = []
for i, m in enumerate(morceaux_composition):
    chunks_composition.append({
        'texte_id': f"gouv_composition_{i}",
        'document': f"Composition du gouvernement de la Republique de Djibouti\n\n{m}",
        'metadata': {
            'source': SOURCE_TAG, 'category': 'gouvernement',
            'title': 'Composition du gouvernement', 'url': URL_COMPOSITION,
        }
    })
print(f"  -> {len(chunks_composition)} chunks")

# ── 2. Attributions des ministeres (nouveau decret 2026-105/PRE) ────────────

print("\nRecuperation des attributions des ministeres (nouvelle page -2)...")
texte_attrib = get_page_text(URL_ATTRIB_NEW)
print(f"  {len(texte_attrib.split())} mots")

# Decoupage par article (1 article = 1 ministere)
positions = [(m.start(), m.group(0)) for m in re.finditer(r'^Article\s+\d+', texte_attrib, re.MULTILINE)]
chunks_attrib = []
if positions:
    for idx, (start, _) in enumerate(positions):
        end = positions[idx + 1][0] if idx + 1 < len(positions) else len(texte_attrib)
        bloc = texte_attrib[start:end].strip()
        if len(bloc.split()) < 5:
            continue
        # Titre = 1ere ligne non vide apres "Article N"
        lignes = bloc.split('\n')
        titre_ministere = lignes[1].strip() if len(lignes) > 1 else lignes[0]
        for j, sous in enumerate(chunker(bloc, max_mots=450)):
            chunks_attrib.append({
                'texte_id': f"gouv_attrib_{idx}_{j}",
                'document': f"Attributions des Ministeres (Decret n2026-105/PRE)\n\n{sous}",
                'metadata': {
                    'source': SOURCE_TAG, 'category': 'ministères',
                    'title': f"Attributions des Ministeres | {titre_ministere[:80]}",
                    'url': URL_ATTRIB_NEW,
                }
            })
else:
    for i, m in enumerate(chunker(texte_attrib)):
        chunks_attrib.append({
            'texte_id': f"gouv_attrib_flat_{i}",
            'document': f"Attributions des Ministeres (Decret n2026-105/PRE)\n\n{m}",
            'metadata': {
                'source': SOURCE_TAG, 'category': 'ministères',
                'title': 'Attributions des Ministeres', 'url': URL_ATTRIB_NEW,
            }
        })
print(f"  -> {len(chunks_attrib)} chunks (1 par article/ministere)")

tous_chunks = chunks_composition + chunks_attrib

# ── 3. Jina + Qdrant ──────────────────────────────────────────────────────────

def embed_batch(jina_key, texts):
    for attempt in range(4):
        resp = requests.post(
            "https://api.jina.ai/v1/embeddings",
            headers={"Authorization": f"Bearer {jina_key}", "Content-Type": "application/json"},
            json={"model": JINA_MODEL, "input": texts, "task": "retrieval.passage"},
            timeout=60
        )
        if resp.status_code == 200:
            return [item["embedding"] for item in resp.json()["data"]]
        if resp.status_code == 429:
            wait = 70 * (attempt + 1)
            print(f"  [RATE LIMIT] attente {wait}s...")
            time.sleep(wait)
            continue
        raise RuntimeError(f"Jina AI erreur {resp.status_code}: {resp.text[:300]}")
    raise RuntimeError("Rate limit persistant.")


jina_key = os.environ['JINA_API_KEY']
qc = QdrantClient(url=os.environ['QDRANT_URL'], api_key=os.environ['QDRANT_API_KEY'], timeout=60)

info = qc.get_collection(QDRANT_COLLECTION)
print(f"\nBase avant: {info.points_count} points")

# Supprimer les anciens chunks (composition + ancienne page d'attributions)
print("Suppression des anciens chunks obsoletes...")
for url_a_supprimer in (URL_COMPOSITION, URL_ATTRIB_OLD, URL_ATTRIB_NEW):
    flt = Filter(must=[
        FieldCondition(key="source", match=MatchValue(value=SOURCE_TAG)),
        FieldCondition(key="url", match=MatchValue(value=url_a_supprimer)),
    ])
    qc.delete(collection_name=QDRANT_COLLECTION, points_selector=flt)
    print(f"  supprime: {url_a_supprimer}")

# Ingerer les nouveaux chunks
print(f"\nIngestion de {len(tous_chunks)} chunks a jour...")
BATCH = 16
ok = 0
for i in range(0, len(tous_chunks), BATCH):
    batch = tous_chunks[i:i + BATCH]
    docs = [c['document'] for c in batch]
    embeddings = embed_batch(jina_key, docs)
    points = []
    for c, emb in zip(batch, embeddings):
        pid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"amiin-presidence-{c['texte_id']}"))
        payload = {'document': c['document']}
        payload.update(c['metadata'])
        points.append(PointStruct(id=pid, vector=emb, payload=payload))
    qc.upsert(collection_name=QDRANT_COLLECTION, points=points)
    ok += len(points)
    print(f"  {ok}/{len(tous_chunks)} ingeres...")
    if i + BATCH < len(tous_chunks):
        time.sleep(8)

info = qc.get_collection(QDRANT_COLLECTION)
print(f"\nTERMINE | {ok} chunks ingeres | Base: {info.points_count} points")
