# -*- coding: utf-8 -*-
"""
lot_commun.py — briques partagées par les scripts de lot de la base Amiin (créé le 02/12/2026).

Reprend le code éprouvé des lots CNSS / EDD / ONEAD / OVD :
  - fiche(...)          : fiche normalisée kb_schema
  - fiches_md(...)      : fiches rédigées data_X/fiches/*.md
  - jo_fiches(...)      : texte du Journal officiel découpé par groupes d'articles
  - urls_jo_en_base(...): URL JO déjà indexées par d'autres lots (pour éviter les doublons)
  - ingest(...)         : suppression filtrée + sauvegarde Qdrant + embeddings Jina + upsert
"""
from __future__ import annotations

import json, os, re, subprocess, sys, time, uuid
from pathlib import Path

import kb_schema as S
from scraper_cnss import decouper, lire_md
from scraper_gouvernement import fr, group_articles, split_articles, words  # noqa: F401 (words réexporté)

ROOT = Path(__file__).resolve().parent
COL = "djibouti_knowledge"
TODAY = S.today()


def fiche(prefix, kind, key, i, document, *, theme, category, title, source, type_, url=None, **extra) -> dict:
    p = {"document": document.strip(), "title": title, "source": source, "type": type_, "category": category,
         "original_id": f"{prefix}:{kind}:{key}:{i}", "theme": theme, "url": url, "chunk_index": i, **extra}
    return S.normalize_payload(p, date=TODAY)


def fiches_md(prefix, dossier: Path, categories: dict) -> list[dict]:
    out = []
    for fp in sorted(dossier.glob("*.md")):
        meta, body = lire_md(fp)
        parts = decouper(body, cible=400, max_=500)
        for i, part in enumerate(parts):
            doc = f"{meta['titre']}\n\n{part}" if i == 0 else f"{meta['titre']} (suite)\n\n{part}"
            out.append(fiche(prefix, "fiche", fp.stem, i, doc, theme=meta["theme"], category=categories[meta["theme"]],
                             type_="fiche_pratique", source=meta.get("source", prefix), url=meta.get("url"),
                             title=meta["titre"][:120] + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
    return out


def normaliser_articles(texte: str) -> str:
    texte = re.sub(r"(?m)^Art\.\s*ler", "Art. 1er", texte)   # « ler » mal lu pour « 1er »
    texte = re.sub(r"(?m)^(?:ARRÊTE\s*:\s*)?Alrtice\b", "Article", texte)   # coquille du JO (arrêté 2023-025)
    texte = re.sub(r"(?m)^Art\.\s*(\d+\s*(?:er|bis|ter)?)\s*[:.]?\s*[‑\-–—]?\s*", r"Article \1 : ", texte)
    texte = re.sub(r"(?m)^(Article\s+\d+\s*(?:er|bis|ter)?)\s*\n\s*[:.]\s*", r"\1 : ", texte)
    texte = re.sub(r"(?m)^(Article\s+(?:\d+|premier)\s*(?:er)?)\s*:?\s*\n", r"\1 : ", texte)
    texte = re.sub(r"(?m)^(Article\s+\d+)\s*\n\s*(er)\s*\n?\s*:?\s*", r"\1\2 : ", texte)
    return texte


def jo_fiches(prefix, tid, t, *, theme, category, titre=None, note=None, source="journalofficiel.dj", url=None,
              date_label="Journal officiel de la République de Djibouti, publié le", notes=None) -> list[dict]:
    """t = {'titre','date','texte','link', 'signature'?}. Renvoie les fiches loi_article d'un texte."""
    titre = titre or re.sub(r"\s+", " ", t["titre"]).strip()
    head = f"{titre} ({date_label} {fr(t['date'])})" if t.get("date") else titre
    if note:
        head += "\n" + note
    texte = normaliser_articles(t["texte"])
    if t.get("signature") and t["signature"][:40] not in texte:
        texte += "\n" + t["signature"]
    arts = split_articles(texte, garder_hors=True)
    groupes = group_articles(arts) if len(arts) >= 2 else [[("", "", p)] for p in decouper(texte)]
    out = []
    for gi, g in enumerate(groupes):
        ctx, a0, a1 = g[0][0], g[0][1], g[-1][1]
        body = "\n".join(a[2] for a in g)
        doc = f"{head}\n{('[' + ctx + ']') if ctx else ''}\n\n{body}"
        ref = (f" | Art. {a0}" + (f" à {a1}" if a1 != a0 else "")) if a0 else (f" ({gi + 1}/{len(groupes)})" if len(groupes) > 1 else "")
        out.append(fiche(prefix, f"jo{tid}", "texte", gi, doc, theme=theme, category=category, type_="loi_article",
                         source=source, url=url or t.get("link"), title=f"{titre[:110]}{ref}",
                         loi=titre, contexte=ctx, article_debut=a0, article_fin=a1))
    if notes is not None:
        couvert = sum(words(a[2]) for a in arts) if len(arts) >= 2 else words(texte)
        if couvert < 0.9 * words(texte):
            notes.append(f"{titre[:80]} : seuls {couvert}/{words(texte)} mots repris par le découpage en articles")
    return out


def jo_collecte(ids, cache: Path) -> dict:
    """Télécharge (avec cache JSON) les textes du JO demandés. Renvoie {str(id): texte|None}."""
    import truststore
    truststore.inject_into_ssl()
    from scraper_gouvernement import jo_text
    raw = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    for tid in ids:
        if raw.get(str(tid)):
            continue
        for a in range(4):
            try:
                raw[str(tid)] = jo_text(tid); break
            except Exception as ex:
                print(f"  ! JO {tid} : {ex}"); time.sleep(10)
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
    return {str(t): raw.get(str(t)) for t in ids}


def client():
    from dotenv import load_dotenv
    from qdrant_client import QdrantClient
    load_dotenv(ROOT / ".env")
    return QdrantClient(url=os.environ["QDRANT_URL"], api_key=os.environ["QDRANT_API_KEY"], timeout=180)


def urls_jo_en_base(cache: Path, themes_du_lot) -> set:
    """URL journalofficiel.dj déjà en base hors des thèmes du lot (mise en cache)."""
    if cache.exists():
        return set(json.loads(cache.read_text(encoding="utf-8")))
    c = client()
    off, urls = None, set()
    while True:
        pts, off = c.scroll(COL, limit=1000, offset=off, with_payload=["url", "theme"], with_vectors=False)
        for p in pts:
            if "journalofficiel" in (p.payload.get("url") or "") and (p.payload.get("theme") or "") not in themes_du_lot:
                urls.add(p.payload["url"])
        if off is None:
            break
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(sorted(urls), ensure_ascii=False), encoding="utf-8")
    return urls


def verifier_ids(chunks):
    from collections import Counter
    dup = [k for k, v in Counter(c["original_id"] for c in chunks).items() if v > 1]
    if dup:
        sys.exit(f"original_id en double : {dup[:5]}")


def ingest(chunks: list[dict], filters: dict, dry_run: bool):
    """filters = {libellé: qdrant Filter} des points à supprimer avant l'ajout (lot précédent, doublons remplacés)."""
    import requests
    from qdrant_client.models import PointStruct
    c = client()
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
        r = None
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
