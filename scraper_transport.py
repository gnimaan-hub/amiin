# -*- coding: utf-8 -*-
"""
scraper_transport.py — lot « Transport routier : véhicules, immatriculation, permis, accident, vol » (créé le 02/12/2026).

Déjà en base avant ce lot (CONSERVÉ, non touché) :
  - Code de la route, partie législative (loi n° 80/AN/10, 117 fiches, source indexer_code_route.py) ;
  - arrêtés 97-0760 (volant à droite), 2009-0356 (bus/minibus), 2009-0357 (taxis) via ccd.dj ;
  - démarches egouv.dj (ancien portail et catalogue PROC, thème egouv_transport).

Sources ajoutées (officielles) :
  - Journal officiel : décret 2010-0230 (partie réglementaire du Code de la route, articles R1 à R138), modifié par
    le décret 2023-292 (plaques), Direction des Mines et de la Sécurité Routière (2007, 2016), âge limite des
    véhicules d'occasion importés (2018), interdiction des minibus (2018), contrôle technique (2010, 2012),
    indemnisation des victimes d'accident (2000), tarification automobile et bonus-malus (2019), carte jaune COMESA
    (2005), sécurité routière de la gendarmerie, E-Traffic, stationnement payant, poids des véhicules, ADR,
    transports en commun (1980) ;
  - fiches pratiques rédigées (data_transport/fiches/*.md).

Étapes
  python scraper_transport.py build
  python scraper_transport.py ingest [--dry-run]
"""
from __future__ import annotations

import argparse, json, re, sys
from collections import Counter
from pathlib import Path

import lot_commun as L
from scraper_gouvernement import group_articles, words

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data_transport"
RAW = DATA / "raw"
CHUNKS = DATA / "chunks.jsonl"
REPORT = DATA / "rapport.md"
PREFIX = "transport"

THEMES = {"transport_fiches": "transport", "transport_textes": "transport", "transport_code_route_reglementaire": "transport"}
CODE_R = 61592
JO = [104253, 59619, 62160, 62710, 62782, 61029, 61401, 61398, 60138, 63066, 59122, 59177, 59592, 60317, 60642,
      62067, 61700, 61751, 82014, 81354]
NOTE_JO = {
    104253: "Ce décret modifie l'article R10 du décret n° 2010-0230 (partie réglementaire du Code de la route) : nouveau format des plaques des véhicules privés.",
    59619: "Depuis le décret n° 2016-005, la Direction des Mines et de la Sécurité Routière est rattachée à la Préfecture de Djibouti et les attributions du Directeur des Mines sont exercées par le Préfet.",
    82014: "Texte de 1980 : les dispositions contraires au décret n° 2010-0230 (partie réglementaire du Code de la route) sont abrogées ; voir aussi les arrêtés de 2009 sur les bus, minibus et taxis.",
    81354: "Modification d'un article de l'ancien Code de la route de 1980, remplacé par la loi n° 80/AN/10.",
    61398: "Le titre officiel porte la mention « projet de décret » ; le texte est publié au Journal officiel.",
}
JO_ECARTES = {
    "61019 (loi 80/AN/10, Code de la route)": "déjà en base (117 fiches, 91 % de recouvrement ; les écarts ne sont que l'ordre de tableaux)",
    "82026, 81327, 64312, 82025, 82009, 81711 (décrets de 1980-1985 d'application de l'ancien Code)": "abrogés par le décret 2010-0230 (« toutes dispositions antérieures contraires »)",
    "62771, 62772, 105188 (auto-écoles)": "agréments individuels, sans règle générale",
    "82006": "175 mots, sans contenu pratique",
    "arrêtés 97-0760, 2009-0356, 2009-0357": "déjà en base via ccd.dj",
}

RE_ART = re.compile(r"^\s*Article\s+(R\s*\d+(?:[-.]\d+)*|\d+(?:[-.]\d+)*\s*(?:er)?)\s*[:.\-–]?\s*(.*)$")
RE_DIV = re.compile(r"^\s*(LIVRE|CHAPITRE|PARAGRAPHE)\b", re.I)


def articles_code_r(texte: str) -> list[tuple[str, str, str]]:
    """Découpe du décret 2010-0230 : articles « R104 », « R3-1 », « 7-13 », contexte LIVRE > CHAPITRE > PARAGRAPHE.
    Le texte placé avant le premier article (visas) est écarté ; le texte hors article ensuite (tableaux, annexes)
    est gardé comme suite du dernier article."""
    ctx = {"LIVRE": "", "CHAPITRE": "", "PARAGRAPHE": ""}
    arts, num, cur, last = [], None, [], None

    def flush():
        if num is not None and cur:
            arts.append((" > ".join(v for v in ctx.values() if v), num, "\n".join(cur).strip()))

    for l in texte.split("\n"):
        m, d = RE_ART.match(l), RE_DIV.match(l)
        if m:
            flush()
            num = last = re.sub(r"\s+", "", m.group(1))
            cur = [f"Article {num}"] + ([m.group(2)] if m.group(2) else [])
        elif d and len(l) < 160:
            flush(); num, cur = None, []
            lvl = d.group(1).upper()
            ctx[lvl] = l.strip()
            if lvl == "LIVRE":
                ctx["CHAPITRE"] = ctx["PARAGRAPHE"] = ""
            elif lvl == "CHAPITRE":
                ctx["PARAGRAPHE"] = ""
        elif num is not None:
            cur.append(l)
        elif last is not None and l.strip():
            num, cur = f"{last} (suite)", [l]
    flush()
    return arts


def code_r(t: dict, notes: list) -> list[dict]:
    titre = "Code de la route, partie réglementaire — Décret n° 2010-0230/PR/MID du 4 décembre 2010"
    head = (f"{titre} (Journal officiel de la République de Djibouti)\n"
            "Complète la loi n° 80/AN/10 portant Code de la route (partie législative, articles L). L'article R10 "
            "(séries d'immatriculation) a été modifié par le décret n° 2023-292 (format des plaques des véhicules privés). "
            "Le « Directeur des Mines » est, depuis 2016, le Préfet de Djibouti (décret n° 2016-005).")
    arts = articles_code_r(t["texte"])
    out = []
    for gi, g in enumerate(group_articles(arts)):
        ctx, a0, a1 = g[0][0], g[0][1], g[-1][1]
        body = "\n".join(a[2] for a in g)
        doc = f"{head}\n{('[' + ctx + ']') if ctx else ''}\n\n{body}"
        ref = f" | Art. {a0}" + (f" à {a1}" if a1 != a0 else "")
        out.append(L.fiche(PREFIX, f"jo{CODE_R}", "texte", gi, doc, theme="transport_code_route_reglementaire",
                           category="transport", type_="loi_article", source="journalofficiel.dj", url=t["link"],
                           title=f"Code de la route (partie réglementaire, décret 2010-0230){ref}",
                           loi=titre, contexte=ctx, article_debut=a0, article_fin=a1))
    couvert = sum(words(a[2]) for a in arts)
    notes.append(f"décret 2010-0230 : {len(arts)} articles, {couvert}/{words(t['texte'])} mots repris (le reste : visas)")
    return out


def build():
    out, notes, stats = [], [], Counter()
    f = L.fiches_md(PREFIX, DATA / "fiches", THEMES)
    out += f; stats["fiches rédigées"] += len(f)

    jo = json.loads((RAW / "jo_textes.json").read_text(encoding="utf-8"))
    f = code_r(jo[str(CODE_R)], notes)
    out += f; stats["Code de la route, partie réglementaire"] += len(f)

    en_base = L.urls_jo_en_base(RAW / "base_jo_urls.json", set(THEMES))
    for tid in JO:
        t = jo.get(str(tid))
        if not t or words(t["texte"]) < 30:
            notes.append(f"JO {tid} sans texte"); continue
        if t["link"] in en_base:
            notes.append(f"JO déjà en base (autre lot) : {t['titre'][:100]}"); continue
        f = L.jo_fiches(PREFIX, tid, t, theme="transport_textes", category="transport", note=NOTE_JO.get(tid), notes=notes)
        out += f; stats["Journal officiel"] += len(f)

    L.verifier_ids(out)
    CHUNKS.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in out), encoding="utf-8")
    th = Counter(c["theme"] for c in out)
    rep = [f"# Lot transport routier — {L.TODAY}", "",
           f"**{len(out)} fiches** : " + ", ".join(f"{k} {v}" for k, v in stats.most_common()), "",
           "| Thème | Fiches |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in th.most_common()]
    rep += ["", "## Points d'attention"] + ([f"- {n}" for n in notes] or ["- aucun"])
    rep += ["", "## Textes du JO écartés"] + [f"- {k} : {v}" for k, v in JO_ECARTES.items()]
    rep += ["", "## Conservé tel quel", "- Code de la route, partie législative (loi 80/AN/10) : 117 fiches",
            "- démarches egouv.dj (thème egouv_transport et ancien portail)",
            "- ancien script scraper_transport_routier.py (jamais exécuté en base) : archivé dans data_transport/"]
    REPORT.write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(rep[:8 + len(th)]))
    for n in notes:
        print("  !", n)


def ingest(dry_run):
    from qdrant_client.models import FieldCondition, Filter, MatchAny
    chunks = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines()]
    L.ingest(chunks, {"lot précédent (thèmes transport_*)": Filter(must=[FieldCondition(key="theme", match=MatchAny(any=list(THEMES)))])}, dry_run)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etape", choices=["build", "ingest"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    build() if a.etape == "build" else ingest(a.dry_run)
