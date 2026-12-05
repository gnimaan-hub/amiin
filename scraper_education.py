# -*- coding: utf-8 -*-
"""
scraper_education.py — lot « Éducation, système scolaire, examens, université » de la base Amiin (créé le 02/12/2026).

Sources (officielles) :
  - Journal officiel : loi d'orientation du système éducatif (2000, modifiée en 2006), organisation du MENFOP,
    baccalauréat (règlement 2015, épreuves anticipées), BEF (2024), bac professionnel, CFP, BTS, uniforme,
    enseignement privé, Université de Djibouti (création, statut), équivalences de diplômes, accréditation du
    supérieur privé, bourses (excellence, taux à l'étranger 2023), droits d'inscription, formation des enseignants ;
  - univ.edu.dj : présentation, facultés, IUT, système LMD, école doctorale, inscriptions eCampus ;
  - fiches pratiques rédigées (data_education/fiches/*.md).
  Les démarches egouv.dj du MENFOP et du MESR sont dans le lot egouv.
  education.gov.dj (inaccessible ; copies web.archive.org) : actualités, appels d'offres et menus, rien d'indexable.

Étapes
  python scraper_education.py build
  python scraper_education.py ingest [--dry-run]
"""
from __future__ import annotations

import argparse, json, re, sys
from collections import Counter
from pathlib import Path

import lot_commun as L
from scraper_cnss import decouper
from scraper_gouvernement import words

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data_education"
RAW = DATA / "raw"
CHUNKS = DATA / "chunks.jsonl"
REPORT = DATA / "rapport.md"
PREFIX = "education"

THEMES = {"education_fiches": "education", "education_textes": "education", "education_universite": "education"}
JO = [60146, 58891, 61465, 61847, 62154, 62155, 104959, 63002, 63004, 79920, 62769, 81598, 58792, 59769, 61476,
      61836, 63061, 59907, 61696, 63214, 71772, 61520, 62276, 59047]
NOTE_JO = {
    58891: "Cette loi modifie la loi n° 96/AN/00 d'orientation du système éducatif (enseignement supérieur).",
    104959: "Le BEF (Brevet de l’Enseignement Fondamental) est l’examen de fin de collège (fin du cycle fondamental), recréé en 2024.",
    63214: "Taux remplacés par l'arrêté n° 2023-025 du 26 janvier 2023.",
    59047: "Montant fixé en 2006 ; vérifier auprès de l'Université le montant en vigueur.",
    61847: "Le titre officiel cite par erreur la « loi n° 64/AN/12 » ; il s'agit de la loi n° 164/AN/12 portant organisation du MENFOP.",
}
JO_ECARTES = {
    "63100": "arrêté 2020-015 (cahier des charges des accréditations) : 52 mots en ligne, le cahier lui-même n'est pas publié",
    "textes de 1978 à 1999 sur le CEP, l'examen d'entrée en 6e, les anciens bacs": "remplacés par les textes récents (BEF 2024, bac 2015, bac pro 2019)",
    "arrêtés de création de chaque spécialité de BTS ou de bac pro, dates de rentrée, contributions à la bourse d'excellence, nominations": "trop ponctuels ; les règlements généraux sont indexés",
}
UNIV_EXCLUES = ("Term Conditions", "ICEA 2025", "Livret ICEA 2025", "EAIE 2024", "Revue Universitaire", "Concours 2024", "Université",
                "Instituts Universitaire de Technologies Industrielles", "Accueil")


def recoller(t: str) -> str:
    """Le constructeur de pages du site coupe les mots (« L / icence ») : on recolle les lignes."""
    out = []
    for l in (x.strip() for x in t.split("\n")):
        if not l:
            continue
        if out and re.search(r"(^|[\s(,])[A-ZÉ]$", out[-1]) and re.match(r"^[a-zé]", l):   # « L » + « icence »
            out[-1] += l
        elif out and (re.match(r"^[a-zà-ÿ,.;:)–\-]", l) or (len(l) == 1 and l.isalpha()) or out[-1].endswith(("(", "’", "'"))):
            out[-1] += ("" if out[-1].endswith(("(", "’", "'")) else " ") + l
        else:
            out.append(l)
    return "\n".join(out)


def build():
    out, notes, stats = [], [], Counter()
    f = L.fiches_md(PREFIX, DATA / "fiches", THEMES)
    out += f; stats["fiches rédigées"] += len(f)

    jo = json.loads((RAW / "jo_textes.json").read_text(encoding="utf-8"))
    en_base = L.urls_jo_en_base(RAW / "base_jo_urls.json", set(THEMES))
    for tid in JO:
        t = jo.get(str(tid))
        if not t or words(t["texte"]) < 30:
            notes.append(f"JO {tid} sans texte"); continue
        if t["link"] in en_base:
            notes.append(f"JO déjà en base (autre lot) : {t['titre'][:100]}"); continue
        f = L.jo_fiches(PREFIX, tid, t, theme="education_textes", category="education", note=NOTE_JO.get(tid), notes=notes)
        out += f; stats["Journal officiel"] += len(f)

    univ = json.loads((RAW / "web" / "univ_pages.json").read_text(encoding="utf-8"))
    for u, v in univ.items():
        if v["titre"] in UNIV_EXCLUES:
            continue
        texte = recoller(v["texte"] if words(v["texte"]) >= 50 else v.get("texte_html", ""))
        texte = "\n".join(l for l in texte.split("\n") if not re.search(r"[؀-ۿ]", l))   # version arabe en double
        if words(texte) < 50:
            notes.append(f"univ.edu.dj : « {v['titre']} » trop courte"); continue
        titre = f"Université de Djibouti — {v['titre']}"
        parts = decouper(texte, cible=400, max_=500)
        for i, p in enumerate(parts):
            doc = f"{titre} (site univ.edu.dj, page mise à jour le {L.fr(v['modified'])})\n\n{p}"
            out.append(L.fiche(PREFIX, "univ", u.split("=")[-1] if "=" in u else "accueil", i, doc, theme="education_universite",
                               category="education", type_="page_web", source="univ.edu.dj", url=u,
                               title=titre + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
            stats["pages univ.edu.dj"] += 1

    L.verifier_ids(out)
    CHUNKS.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in out), encoding="utf-8")
    th = Counter(c["theme"] for c in out)
    rep = [f"# Lot éducation, système scolaire, examens et université — {L.TODAY}", "",
           f"**{len(out)} fiches** : " + ", ".join(f"{k} {v}" for k, v in stats.most_common()), "",
           "| Thème | Fiches |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in th.most_common()]
    rep += ["", "## Points d'attention"] + ([f"- {n}" for n in notes] or ["- aucun"])
    rep += ["", "## Textes du JO écartés"] + [f"- {k} : {v}" for k, v in JO_ECARTES.items()]
    rep += ["", "## Non indexé", "- education.gov.dj : site injoignable ; copies archivées = actualités, appels d'offres, menus",
            "- menfop.dj : refus d'accès (403)", "- cripen.dj : ressources pédagogiques (manuels, annales), pas de procédures"]
    REPORT.write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(rep[:8 + len(th)]))
    for n in notes:
        print("  !", n)


def ingest(dry_run):
    from qdrant_client.models import FieldCondition, Filter, MatchAny
    chunks = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines()]
    L.ingest(chunks, {"lot précédent (thèmes education_*)": Filter(must=[FieldCondition(key="theme", match=MatchAny(any=list(THEMES)))])}, dry_run)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etape", choices=["build", "ingest"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    build() if a.etape == "build" else ingest(a.dry_run)
