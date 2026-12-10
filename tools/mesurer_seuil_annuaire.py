# -*- coding: utf-8 -*-
"""Mesure les distances de la recherche annuaire avec Voyage (calibrage du seuil).

    python tools/mesurer_seuil_annuaire.py

Lance 40 recherches légitimes (dont somali et arabe) et 10 hors sujet sur la
collection Voyage, filtrées sur type=annuaire comme /v1/annuaire/services, et
écrit les distances des 25 premiers résultats. Sert à régler
ANNUAIRE_DISTANCE_MAX dans amiin_api.py (0,85 le 10/12/2026).
"""
import os, sys, json, statistics
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for f in (sys.stdout,): f.reconfigure(encoding="utf-8")
import embeddings as E
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue
qc = QdrantClient(url=E.lire_cle("QDRANT_URL"), api_key=E.lire_cle("QDRANT_API_KEY"), timeout=60)
filt = Filter(must=[FieldCondition(key="type", match=MatchValue(value="annuaire"))])
print("annuaire:", qc.count(E.COLLECTION_VOYAGE, count_filter=filt, exact=True).count)
pertinentes = ["pharmacie", "hôpital", "ambassade de France", "banque", "école primaire", "police",
  "ministère de la santé", "CNSS", "mairie de Djibouti", "pompiers", "clinique", "hôtel", "restaurant",
  "université de Djibouti", "Djibouti Telecom", "aéroport", "port de Djibouti", "tribunal", "impôts",
  "douane", "ONEAD eau", "EDD électricité", "gendarmerie", "lycée", "centre de santé Balbala",
  "agence de voyage", "supermarché", "notaire", "avocat", "dentiste", "farmashiye", "isbitaal",
  "مستشفى", "صيدلية", "ambassade d'Éthiopie", "préfecture", "poste", "assurance", "taxi", "garage"]
hors = ["recette du gâteau au chocolat", "score du match PSG", "comment draguer une fille", "météo à Paris",
  "théorème de Pythagore", "xkcd qwerty", "poème sur la mer", "prix du bitcoin", "film de science-fiction",
  "la capitale du Canada"]
def run(qs, label):
    vecs, _ = E.vectoriser(qs, "query", fournisseur="voyage")
    out = []
    for q, v in zip(qs, vecs):
        hits = qc.search(E.COLLECTION_VOYAGE, query_vector=v, limit=25, query_filter=filt, with_payload=["title","categorie","name","nom"])
        d = [round(1 - h.score, 3) for h in hits]
        noms = [ (h.payload.get("title") or h.payload.get("name") or h.payload.get("nom") or "")[:40] for h in hits[:3]]
        out.append({"q": q, "d1": d[0], "d5": d[4] if len(d)>4 else None, "d25": d[-1], "top": noms, "toutes": d})
        print(f"{label} | {q[:28]:28} | d1={d[0]:.3f} d5={d[4]:.3f} d25={d[-1]:.3f} | {noms}")
    return out
r = {"pertinentes": run(pertinentes, "P"), "hors": run(hors, "H")}
json.dump(r, open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests", "rag_eval", "resultats", "seuil_annuaire_voyage.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=1)
