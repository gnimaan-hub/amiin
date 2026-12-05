# -*- coding: utf-8 -*-
"""
scraper_ovd.py — lot « Office de la Voirie de Djibouti (OVD) » de la base Amiin
(réécrit le 02/12/2026 ; ancien script archivé dans data_ovd/scraper_ovd_ancien.py).

L'OVD n'a pas de site internet en service (ovd.dj ne publie qu'un répertoire vide). Sources :
  - Journal officiel (journalofficiel.dj) : loi de création (2007), statuts (2007, modifiés en 2022), tarifs (2007),
    arrêtés d'affectation de parcelles (Balbala, Chebelley, Nagad, Damerjog), comité de pilotage déchets solides,
    réglementation des déchets (1986), règlement d'hygiène et de voirie (1950 et modifications), sacs plastiques,
    dénomination des rues (adressage), et le Code de l'environnement (2009), absent de la base jusque-là ;
  - fiches pratiques rédigées (data_ovd/fiches/*.md) à partir du JO, de la page OVD du ministère de l'Intérieur,
    des pages de l'ADDS, de l'AFD, de la Délégation de l'UE et de la presse (La Nation, ADI) ;
  - les articles de presse et de l'ADDS sont mis à part (data_ovd/actualites.jsonl), non indexés ;
  - la page OVD du ministère de l'Intérieur est déjà en base (lot gouvernement) : elle n'est pas reprise.

Étapes
  python scraper_ovd.py collect          # -> data_ovd/collect.json (à partir de data_ovd/raw/)
  python scraper_ovd.py build            # -> data_ovd/chunks.jsonl + rapport.md
  python scraper_ovd.py ingest [--dry-run]
"""
from __future__ import annotations

import argparse, json, re, sys, time
from collections import Counter
from pathlib import Path

import kb_schema as S
from scraper_gouvernement import fr, group_articles, jo_text, split_articles, words
from scraper_cnss import decouper, lire_md

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data_ovd"
RAW = DATA / "raw"
COLLECT = DATA / "collect.json"
CHUNKS = DATA / "chunks.jsonl"
REPORT = DATA / "rapport.md"
ACTUS = DATA / "actualites.jsonl"
TODAY = S.today()

THEMES = {   # theme -> category (kb_schema)
    "ovd_services": "urbanisme",          # collecte, contacts, règles pratiques sur les déchets
    "ovd_tarifs": "urbanisme",            # redevance d'enlèvement des ordures, tarifs de l'OVD
    "ovd_institution": "urbanisme",       # loi de création, statuts, conseil d'administration
    "ovd_projets": "urbanisme",           # projets déchets solides, parcelles, CET de Chebelley
    "ovd_reglementation": "urbanisme",    # déchets, décharge, hygiène et voirie, sacs plastiques
    "ovd_adressage": "urbanisme",         # dénomination des rues
    "environnement_code": "reglementation",  # Code de l'environnement (loi 51/AN/09)
}

JO = {   # id WordPress du JO -> thème
    59409: "ovd_institution",     # loi 169/AN/07 création de l'OVD
    59636: "ovd_institution",     # décret 2007-0076 statuts
    63581: "ovd_institution",     # décret 2022-262 modifiant les statuts
    148256: "ovd_institution",    # décret 2024-313 comité interministériel de la sécurité routière (OVD membre)
    59757: "ovd_tarifs",          # décret 2007-0138 tarifs
    62030: "ovd_projets",         # décret 2015-184 comité de pilotage déchets solides Balbala
    62206: "ovd_projets",         # arrêté 2016-152 huit parcelles Balbala
    63442: "ovd_projets",         # arrêté 2022-065 parcelle Chebelley (CET)
    79412: "ovd_projets",         # arrêté 2023-114 parcelle Nagad (réattribuée à DMC)
    211256: "ovd_projets",        # arrêté 2026-053 parcelle Damerjog (fourrière)
    64578: "ovd_reglementation",  # arrêté 86-0744 élimination des déchets, décharge de Douda
    124908: "ovd_reglementation", # arrêté n° 80 du 23/01/1950 règlement d'hygiène et de voirie
    123416: "ovd_reglementation", # arrêté 661 de 1952 le modifiant
    120116: "ovd_reglementation", # arrêté 61/8/SPCG le modifiant
    118906: "ovd_reglementation", # délibération 297 de 1962 le modifiant
    62253: "ovd_reglementation",  # arrêté 2016-284 sacs plastiques
    80675: "ovd_adressage",       # arrêté 90-0087 dénomination des rues
    60856: "ovd_adressage",       # arrêté 97-0424
    59923: "ovd_adressage",       # arrêté 2002-0775
    60595: "environnement_code",  # loi 51/AN/09 Code de l'environnement
}
TUTELLE = ("Tutelle : ce texte rattache l'OVD à la Ville de Djibouti ; depuis au moins 2019, les décrets fixant les attributions "
           "des ministères (dont le décret n° 2026-105/PRE du 11 juin 2026) placent l'OVD sous la tutelle du ministère de l'Intérieur.")
NOTE_JO = {   # id -> phrase ajoutée à l'en-tête
    59409: TUTELLE,
    59636: TUTELLE + " L'article 3 a été complété par le décret n° 2022-262/PR/MI (prise de participations). "
           "La décharge de Douda citée à l'article 3 est fermée depuis 2019.",
    59757: "Dernier barème de l'OVD publié au Journal officiel (vérifié le 01/12/2026). Le centre d'enfouissement de Douda "
           "cité à l'article 6 est fermé depuis 2019 ; un nouveau CET est en construction à Chebelley.",
    64578: "Arrêté de 1986 : les « services techniques du District » ont été remplacés par l'OVD (loi de 2007) et la décharge de "
           "Doudah est fermée depuis 2019, ses horaires ne sont donc plus valables. Aucun texte d'abrogation n'a été trouvé au "
           "Journal officiel : l'interdiction des dépôts d'ordures et les amendes restent les dernières publiées.",
    124908: "Règlement d'hygiène et de voirie de l'époque coloniale (Côte française des Somalis), cité par l'arrêté n° 86-0744 de 1986 ; "
            "les services et autorités qu'il désigne n'existent plus sous ce nom et son état de vigueur est incertain.",
    123416: "Modifie le règlement d'hygiène et de voirie de 1950 ; texte de l'époque coloniale, état de vigueur incertain.",
    120116: "Modifie le règlement d'hygiène de 1950 ; texte de l'époque coloniale, état de vigueur incertain.",
    118906: "Modifie le règlement d'hygiène de 1950 ; texte de l'époque coloniale, état de vigueur incertain.",
    63678: "À lire avec l'arrêté n° 2016-284/PRE, qui interdit depuis le 1er mai 2016 tous les sacs et emballages plastiques "
           "non biodégradables non produits à Djibouti.",
    63699: "À lire avec l'arrêté n° 2016-284/PRE, qui interdit depuis le 1er mai 2016 tous les sacs et emballages plastiques "
           "non biodégradables non produits à Djibouti.",
    79412: "La parcelle de Nagad initialement mise à la disposition de l'OVD (arrêté n° 2013-769/PR/MB) est réattribuée à la "
           "société Djibouti Métal Center (DMC).",
    80675: "Arrêté de dénomination de rues : certains noms ont pu être modifiés depuis (voir les arrêtés de 1997 et de 2002).",
    60856: "Arrêté de dénomination de rues : certains noms ont pu être modifiés depuis (voir l'arrêté de 2002).",
    59923: "Liste des anciens et nouveaux noms de rues et avenues de Djibouti-ville (adressage).",
    148256: "Texte cité ici parce que l'Office de la Voirie de Djibouti (OVD), chargé de la signalisation des routes urbaines, est membre du comité.",
}
JO_ECARTES = {
    211688: "décret 2026-105 attributions des ministères : déjà en base (lot gouvernement)",
    62947: "décret 2019-116 attributions des ministères : remplacé par le décret 2026-105",
    63381: "décret 2021-114 attributions des ministères : remplacé par le décret 2026-105",
    62866: "décret 2019-022 réorganisation des établissements publics : concerne tous les établissements (lot institutions)",
    59101: "loi 122/AN/05 statut de la Ville de Djibouti : à traiter dans un lot collectivités",
    59985: "loi 174/AN/02 décentralisation : à traiter dans un lot collectivités",
    61592: "décret 2010-0230 Code de la route : lot transport routier",
    62187: "arrêté 2016-052 transfert de droit : nomme un particulier (donnée personnelle), intérêt faible",
    81377: "loi 146/AN/85 redevances de la voirie du District : remplacée par le barème de 2007 (citée dans la fiche tarifs)",
    138897: "arrêté 1934 règlement de voirie et de police : texte colonial remplacé",
    143775: "arrêté 1927 service d'enlèvement d'ordures : historique",
    137143: "arrêté 1937 service d'enlèvement des ordures : historique",
    110512: "délibération 1970 taxe d'enlèvement des ordures ménagères : historique",
    108817: "arrêté 1972 location de barrières de la voirie : historique",
    63678: "arrêté 96-0729 sacs plastiques fins : déjà en base (lot métiers, recueil commerce)",
    63699: "arrêté 99-0059 rectificatif sacs plastiques : déjà en base (lot métiers, recueil commerce)",
    60902: "arrêté 1992 indemnité d'insalubrité des éboueurs : 20 mots, intérêt faible",
    79019: "Code général des impôts 2009 : simple mention des permissions de voirie",
    62083: "décret 2015-289 SIG de la Ville de Djibouti : mention de la voirie seulement",
    81318: "décret 1984 attributions du ministère des Travaux publics : ancien",
    61460: "arrêté 2012-0468 comité consultatif de l'urbanisme : sans lien direct",
}
ACTU_SOURCES = ("adds.dj", "lanation.dj", "adi.dj", "afd.fr", "eeas.europa.eu", "ovddjiboutiblog")


# ══════════════════════════════════════════════════════════════════════════════════════════
# 1. COLLECT
# ══════════════════════════════════════════════════════════════════════════════════════════
def collect():
    jo_raw = json.loads((RAW / "jo_textes.json").read_text(encoding="utf-8"))
    col = {"jo": {}, "date": TODAY}
    for tid in JO:
        if str(tid) not in jo_raw:
            for a in range(4):
                try:
                    jo_raw[str(tid)] = jo_text(tid); break
                except Exception as ex:
                    print(f"  ! JO {tid} : {ex}"); time.sleep(10)
        col["jo"][str(tid)] = jo_raw.get(str(tid))
    print(f"  JO : {sum(1 for v in col['jo'].values() if v)}/{len(JO)} textes")
    # articles de presse et de l'ADDS : mis à part
    web = json.loads((RAW / "web_index.json").read_text(encoding="utf-8"))
    actus = []
    for u, v in web.items():
        if any(s in u for s in ACTU_SOURCES) and v.get("texte"):
            t = re.split(r"\n(?:Previous Article|ARTICLES CONNEXES|Related articles|Partager :)", v["texte"])[0]
            actus.append({"url": u, "titre": v.get("titre"), "date": v.get("date"), "texte": t, "releve_le": TODAY,
                          "note": "article sur l'OVD et les déchets solides (non indexé ; faits stables repris dans les fiches data_ovd/fiches)"})
    actus.append({"url": None, "fichier": "ovd/LADDS-confie-a-lINSTAD-une-etude-dimpact-du-programme-PDUI2-ver_arabe.pdf",
                  "titre": "L'ADDS confie à l'INSTAD une étude d'impact du programme PDUI2 (version arabe)", "releve_le": TODAY,
                  "note": "scan d'une page en arabe, sans texte extractible ; actualité ADDS sans lien direct avec l'OVD"})
    ACTUS.write_text("\n".join(json.dumps(a, ensure_ascii=False) for a in actus), encoding="utf-8")
    print(f"  {len(actus)} actualités -> {ACTUS.name}")
    COLLECT.write_text(json.dumps(col, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"→ {COLLECT}")


# ══════════════════════════════════════════════════════════════════════════════════════════
# 2. BUILD
# ══════════════════════════════════════════════════════════════════════════════════════════
def chunk(kind, key, i, document, *, theme, title, source, type_, url=None) -> dict:
    p = {"document": document.strip(), "title": title, "source": source, "type": type_, "category": THEMES[theme],
         "original_id": f"ovd:{kind}:{key}:{i}", "theme": theme, "url": url, "chunk_index": i}
    return S.normalize_payload(p, date=TODAY)


def urls_jo_en_base() -> set:
    cache = RAW / "base_jo_urls.json"
    if cache.exists():
        return set(json.loads(cache.read_text(encoding="utf-8")))
    import os
    from dotenv import load_dotenv
    from qdrant_client import QdrantClient
    load_dotenv(ROOT / ".env")
    c = QdrantClient(url=os.environ["QDRANT_URL"], api_key=os.environ["QDRANT_API_KEY"], timeout=120)
    off, urls = None, set()
    while True:
        pts, off = c.scroll("djibouti_knowledge", limit=1000, offset=off, with_payload=["url", "theme"], with_vectors=False)
        for p in pts:
            th = p.payload.get("theme") or ""
            if "journalofficiel" in (p.payload.get("url") or "") and th not in THEMES:
                urls.add(p.payload["url"])
        if off is None:
            break
    cache.write_text(json.dumps(sorted(urls), ensure_ascii=False), encoding="utf-8")
    return urls


def normaliser_articles(texte: str) -> str:
    texte = re.sub(r"(?m)^Art\.\s*ler", "Art. 1er", texte)   # « ler » mal lu pour « 1er »
    texte = re.sub(r"(?m)^Art\.\s*(\d+\s*(?:er|bis|ter)?)\s*[:.]?\s*[‑\-–—]?\s*", r"Article \1 : ", texte)
    texte = re.sub(r"(?m)^(Article\s+\d+\s*(?:er|bis|ter)?)\s*\n\s*[:.]\s*", r"\1 : ", texte)
    texte = re.sub(r"(?m)^(Article\s+(?:\d+|premier)\s*(?:er)?)\s*:?\s*\n", r"\1 : ", texte)
    texte = re.sub(r"(?m)^(Article\s+\d+)\s*\n\s*(er)\s*\n?\s*:?\s*", r"\1\2 : ", texte)   # « Article 1 / er / : »
    return texte


def build():
    col = json.loads(COLLECT.read_text(encoding="utf-8"))
    out, stats, notes = [], Counter(), []

    # 1. fiches rédigées
    for fp in sorted((DATA / "fiches").glob("*.md")):
        meta, body = lire_md(fp)
        parts = decouper(body, cible=400, max_=500)
        for i, part in enumerate(parts):
            doc = f"{meta['titre']}\n\n{part}" if i == 0 else f"{meta['titre']} (suite)\n\n{part}"
            out.append(chunk("fiche", fp.stem, i, doc, theme=meta["theme"], type_="fiche_pratique", source=meta.get("source", "ovd"),
                             url=meta.get("url"), title=meta["titre"][:120] + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
            stats["fiche"] += 1

    # 2. Journal officiel (sauf textes déjà indexés par un autre lot)
    en_base = urls_jo_en_base()
    for tid, theme in JO.items():
        t = col["jo"].get(str(tid))
        if not t:
            notes.append(f"JO {tid} absent de la collecte"); continue
        if t["link"] in en_base:
            notes.append(f"JO déjà en base (autre lot) : {t['titre'][:100]}"); continue
        texte = t["texte"]
        if words(texte) < 30:
            notes.append(f"JO sans texte en ligne : {t['titre'][:100]}"); continue
        titre = re.sub(r"\s+", " ", t["titre"]).strip()
        if tid == 124908:
            titre = "Arrêté n° 80 du 23 janvier 1950 réglementant l'hygiène et la voirie à Djibouti"
        head = f"{titre} (Journal officiel de la République de Djibouti, publié le {fr(t['date'])})"
        if tid in NOTE_JO:
            head += "\n" + NOTE_JO[tid]
        texte = normaliser_articles(texte)
        if tid == 59757:   # article 2 découpé par catégorie de quartiers, pour garder chaque liste avec son tarif
            texte = re.sub(r"\n(I|II|III|IV)- Pour les ménages", lambda m: f"\nArticle 2 : (catégorie {m.group(1)}) Pour les ménages", texte)
        if t.get("signature") and t["signature"][:40] not in texte:
            texte += "\n" + t["signature"]
        arts = split_articles(texte, garder_hors=True)
        groupes = group_articles(arts) if len(arts) >= 2 else [[("", "", p)] for p in decouper(texte)]
        for gi, g in enumerate(groupes):
            ctx, a0, a1 = g[0][0], g[0][1], g[-1][1]
            body = "\n".join(a[2] for a in g)
            doc = f"{head}\n{('[' + ctx + ']') if ctx else ''}\n\n{body}"
            ref = (f" | Art. {a0}" + (f" à {a1}" if a1 != a0 else "")) if a0 else (f" ({gi + 1}/{len(groupes)})" if len(groupes) > 1 else "")
            p = chunk(f"jo{tid}", "texte", gi, doc, theme=theme, type_="loi_article", source="journalofficiel.dj", url=t["link"],
                      title=f"{titre[:110]}{ref}")
            p.update({"loi": titre, "contexte": ctx, "article_debut": a0, "article_fin": a1})
            out.append(S.normalize_payload(p, date=TODAY))
            stats["jo"] += 1
        couvert = sum(words(a[2]) for a in arts) if len(arts) >= 2 else words(texte)
        if couvert < 0.9 * words(texte):
            notes.append(f"JO {tid} : seuls {couvert}/{words(texte)} mots repris par le découpage en articles")

    ids = Counter(c["original_id"] for c in out)
    dup = [k for k, v in ids.items() if v > 1]
    if dup:
        sys.exit(f"original_id en double : {dup[:5]}")
    CHUNKS.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in out), encoding="utf-8")
    th = Counter(c["theme"] for c in out)
    rep = [f"# Lot OVD (voirie, ordures, propreté) — {TODAY}", "",
           f"**{len(out)} fiches** : " + ", ".join(f"{k} {v}" for k, v in stats.most_common()), "",
           "| Thème | Fiches |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in th.most_common()]
    rep += ["", "## Points d'attention"] + ([f"- {n}" for n in notes] or ["- aucun"])
    rep += ["", "## Textes du JO écartés"] + [f"- {k} : {v}" for k, v in JO_ECARTES.items()]
    rep += ["", "## Non indexé", "- page OVD de interieur.gouv.dj : déjà en base (lot gouvernement, 2 fiches)",
            "- articles de presse, ADDS, AFD, UE et blog OVD : data_ovd/actualites.jsonl (faits repris dans les fiches)",
            "- ovd/…PDUI2-ver_arabe.pdf : scan arabe d'une actualité ADDS, sans lien direct avec l'OVD",
            "", "## Remplacé dans la base",
            "- Code de l'environnement : les 37 anciens morceaux (scraping d'avril, source « Code de l Environnement Djiboutien ») "
            "portaient le texte de la loi 51/AN/09 sous l'étiquette de la loi-cadre 106/AN/00, abrogée par son article 148, et "
            "n'avaient ni le titre I, ni les articles 148-149, ni une partie des sanctions maritimes. La version du JO les remplace ; "
            "comparaison mot à mot : aucun passage de l'ancienne version n'est absent de la nouvelle."]
    REPORT.write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(rep[:6 + len(th)]))
    for n in notes:
        print("  !", n)


# ══════════════════════════════════════════════════════════════════════════════════════════
# 3. INGEST
# ══════════════════════════════════════════════════════════════════════════════════════════
def ingest(dry_run: bool):
    import os, subprocess, uuid
    import requests
    from dotenv import load_dotenv
    from qdrant_client import QdrantClient
    from qdrant_client.models import FieldCondition, Filter, MatchAny, MatchValue, PointStruct
    load_dotenv(ROOT / ".env")
    COL = "djibouti_knowledge"
    c = QdrantClient(url=os.environ["QDRANT_URL"], api_key=os.environ["QDRANT_API_KEY"], timeout=120)
    chunks = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines()]
    filters = {
        "lot précédent (thèmes ovd_* et environnement_code)": Filter(must=[FieldCondition(key="theme", match=MatchAny(any=list(THEMES)))]),
        # ancien Code de l'environnement (scraping d'avril, 37 morceaux) : texte de la loi 51/AN/09 étiqueté par erreur
        # « loi 106/AN/00 » (abrogée par l'article 148 du Code) et incomplet ; copie dans data_ovd/raw/base_code_env_ancien.json
        "ancien Code de l'environnement mal étiqueté": Filter(must=[FieldCondition(key="source", match=MatchValue(value="Code de l Environnement Djiboutien"))]),
    }
    S.ensure_indexes(c, COL)
    before = c.get_collection(COL).points_count
    for label, f in filters.items():
        print(f"  à supprimer — {label} : {c.count(COL, count_filter=f, exact=True).count}")
    print(f"  à ajouter : {len(chunks)} | base actuelle : {before}")
    if dry_run:
        print("[DRY RUN] rien n'a été écrit."); return
    subprocess.run([sys.executable, str(ROOT / "tools" / "qdrant_backup.py"), "backup"], check=True)
    for f in filters.values():
        c.delete(COL, points_selector=f, wait=True)
    tokens = 0
    for i in range(0, len(chunks), 32):
        batch = chunks[i:i + 32]
        for a in range(5):
            try:
                r = requests.post("https://api.jina.ai/v1/embeddings", headers={"Authorization": f"Bearer {os.environ['JINA_API_KEY']}"},
                                  json={"model": "jina-embeddings-v3", "input": [b["document"] for b in batch], "task": "retrieval.passage"}, timeout=120)
            except requests.RequestException:
                time.sleep(15 * (a + 1)); continue
            if r.status_code == 429:
                time.sleep(60 * (a + 1)); continue
            r.raise_for_status(); break
        d = r.json(); tokens += d.get("usage", {}).get("total_tokens", 0)
        pts = [PointStruct(id=str(uuid.uuid5(uuid.NAMESPACE_URL, "amiin:" + b["original_id"])), vector=e["embedding"], payload=b)
               for b, e in zip(batch, d["data"])]
        for a in range(4):
            try:
                c.upsert(COL, pts, wait=True); break
            except Exception:
                if a == 3:
                    raise
                time.sleep(10 * (a + 1))
        print(f"  {min(i + 32, len(chunks))}/{len(chunks)}", flush=True)
    print(f"TERMINÉ | base : {before} → {c.get_collection(COL).points_count} points | {tokens} tokens Jina")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etape", choices=["collect", "build", "ingest"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"collect": collect, "build": build}.get(a.etape, lambda: ingest(a.dry_run))()
