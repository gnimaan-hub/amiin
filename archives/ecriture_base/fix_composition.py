# -*- coding: utf-8 -*-
# --- GARDE-FOU (archive le 09/12/2026) ---------------------------------------
# Ce script ecrit dans la base Qdrant de PRODUCTION et il est perime.
# Il supprime puis reecrit les fiches de composition du gouvernement dans
# le Qdrant de production, en ancien format. Remplace par
# scraper_gouvernement.py (collect -> build -> ingest).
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
Re-decoupe la composition du gouvernement en 1 chunk par ministre (au lieu
d'1 seul gros bloc de 26 ministres) pour ameliorer la pertinence de recherche
sur des questions du type "qui est le ministre de X ?".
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
URL_COMPOSITION = 'https://www.presidence.dj/composition'
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0'}


def nettoyer(t):
    t = re.sub(r'\n{3,}', '\n\n', t)
    return t.strip()


r = requests.get(URL_COMPOSITION, headers=HEADERS, timeout=25)
r.encoding = r.apparent_encoding or 'utf-8'
soup = BeautifulSoup(r.text, 'html.parser')
for t in soup(['script', 'style', 'nav', 'header', 'footer']):
    t.decompose()
lignes = [l.strip() for l in soup.get_text('\n', strip=True).split('\n') if l.strip()]

# Retirer les 2 lignes de titre "Composition du gouvernement"
lignes = [l for l in lignes if l != 'Composition du gouvernement']

RE_NOM = re.compile(r'^(M\.|Mme|Dr\.?)\s+\S')

entrees = []
i = 0
while i < len(lignes):
    if RE_NOM.match(lignes[i]):
        nom = lignes[i]
        j = i + 1
        bloc = [nom]
        while j < len(lignes) and not RE_NOM.match(lignes[j]):
            bloc.append(lignes[j])
            j += 1
        entrees.append(bloc)
        i = j
    else:
        i += 1

print(f"{len(entrees)} membres du gouvernement detectes")

def nom_propre(nom_brut):
    # "M. Ali Hassan Bahdon" / "Mme MOUNA OSMAN ADEN" / "Dr. NABIL MOHAMED AHMED"
    return re.sub(r'^(M\.|Mme|Dr\.?)\s+', '', nom_brut).strip()


chunks = []
for idx, bloc in enumerate(entrees):
    nom = bloc[0]
    role = bloc[1] if len(bloc) > 1 else ''
    civilite = 'Madame' if nom.startswith('Mme') else ('Docteur' if nom.startswith('Dr') else 'Monsieur')
    nom_clair = nom_propre(nom)
    if role.strip().lower() == 'premier ministre':
        phrase = f"Le Premier Ministre de Djibouti est {civilite} {nom_clair}."
    elif re.match(r'^s[ée]cr[ée]taire', role.strip(), re.IGNORECASE):
        phrase = f"{civilite} {nom_clair} est {role} du gouvernement de Djibouti."
    else:
        # "Ministre de la Santé" -> "Le Ministre de la Santé de Djibouti est Madame X."
        role_sans_ministre = re.sub(r'^Ministre\s+(Délégué\s+)?', '', role, flags=re.IGNORECASE).strip()
        prefixe = 'Le Ministre Délégué' if 'délégué' in role.lower() else 'Le Ministre'
        phrase = f"{prefixe} {role_sans_ministre} de Djibouti est {civilite} {nom_clair}."
    texte = phrase + "\n\n" + '\n'.join(bloc)
    chunks.append({
        'texte_id': f"gouv_membre_{idx}",
        'document': f"Composition du gouvernement de la Republique de Djibouti\n\n{texte}",
        'metadata': {
            'source': SOURCE_TAG, 'category': 'gouvernement',
            'title': f"Composition du gouvernement | {nom} — {role[:70]}",
            'url': URL_COMPOSITION,
        }
    })
    print(f"  {phrase}")

# Chunk recapitulatif global (liste courte de tous les noms+postes, utile pour
# "qui sont les membres du gouvernement" / "combien de ministres")
recap = '\n'.join(f"{b[0]} : {b[1] if len(b)>1 else ''}" for b in entrees)
chunks.append({
    'texte_id': 'gouv_recap',
    'document': f"Liste complete des membres du gouvernement de Djibouti (recapitulatif)\n\n{recap}",
    'metadata': {
        'source': SOURCE_TAG, 'category': 'gouvernement',
        'title': 'Composition du gouvernement | Liste complete des membres',
        'url': URL_COMPOSITION,
    }
})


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

flt = Filter(must=[
    FieldCondition(key="source", match=MatchValue(value=SOURCE_TAG)),
    FieldCondition(key="url", match=MatchValue(value=URL_COMPOSITION)),
])
qc.delete(collection_name=QDRANT_COLLECTION, points_selector=flt)
print("Anciens chunks composition (bloc unique) supprimes.")

print(f"\nIngestion de {len(chunks)} chunks (1 par membre + 1 recap)...")
BATCH = 16
ok = 0
for i in range(0, len(chunks), BATCH):
    batch = chunks[i:i + BATCH]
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
    print(f"  {ok}/{len(chunks)} ingeres...")
    if i + BATCH < len(chunks):
        time.sleep(8)

info = qc.get_collection(QDRANT_COLLECTION)
print(f"\nTERMINE | {ok} chunks ingeres | Base: {info.points_count} points")
