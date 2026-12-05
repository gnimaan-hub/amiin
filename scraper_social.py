# -*- coding: utf-8 -*-
"""
scraper_social.py — lot « Affaires sociales, ADDS, aides à la personne » de la base Amiin (créé le 02/12/2026).

Sources (officielles) :
  - adds.dj : pages institutionnelles et programmes de l'Agence Djiboutienne de Développement Social
    (les actualités du site ne sont pas collectées) ;
  - Journal officiel : ADDS, personnes handicapées (loi 151/AN/22, ANPH, quota d'emploi), personnes âgées,
    Fonds de Solidarité Nationale, Diwan Az-Zakat, économie sociale et solidaire, VIH, enfance, logement social
    (ARULOS), CASAF, Code de la famille (titres 6 et 7 réécrits en 2014), tarification AMU ;
  - Stratégie Nationale de Protection Sociale non Contributive 2023-2027 (MASS), PDF publié sur journalofficiel.dj :
    police de caractères mal encodée -> texte obtenu par OCR Windows (tools/ocr_windows.ps1), pages de garde,
    sommaire et sigles exclus ;
  - fiches pratiques rédigées (data_social/fiches/*.md).
  Les démarches egouv.dj du MASS, de l'Action sociale (ANPH) et du ministère de la Femme sont dans le lot egouv.

Étapes
  python scraper_social.py build
  python scraper_social.py ingest [--dry-run]
"""
from __future__ import annotations

import argparse, glob, json, re, sys
from collections import Counter
from pathlib import Path

import lot_commun as L
from scraper_cnss import decouper
from scraper_gouvernement import words

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data_social"
RAW = DATA / "raw"
CHUNKS = DATA / "chunks.jsonl"
REPORT = DATA / "rapport.md"
PREFIX = "social"

THEMES = {"social_fiches": "protection_sociale", "social_adds": "protection_sociale", "social_textes": "protection_sociale",
          "social_strategie": "protection_sociale"}
JO = [59846, 59865, 62541, 63494, 62703, 62787, 63240, 62657, 60683, 61467, 61509, 61920, 62037, 62961, 59644, 59765,
      63417, 63416, 71144, 62714, 62839, 61537, 61883, 62121, 60542]
NOTE_JO = {
    61883: ("Cette loi réécrit les titres 6 (filiation) et 7 (tutelle, adoption-protection) du Code de la famille de 2002 ; "
            "pour ces articles, elle remplace la version d'origine du Code de la famille."),
    63494: "Cette loi abroge et remplace la loi n° 207/AN/17 relative aux droits des personnes à besoins spéciaux.",
    60542: "Comité créé en 2009 ; la coordination de la protection de l'enfance relève aujourd'hui de la plateforme nationale (décret 2021-194).",
}
JO_ECARTES = {
    "62655": "loi 207/AN/17 (personnes à besoins spéciaux) : abrogée et remplacée par la loi 151/AN/22",
    "59238": "décret 2004-0126 créant la Fondation Diwan Az-Zakat : 31 mots en ligne ; remplacé par le décret 2015-204",
    "61261": "décret d'application de l'aide judiciaire : ajouté au lot sécurité",
    "comptes financiers ADDS/ANPH/ARULOS, nominations, exonérations, textes coloniaux": "sans intérêt pour l'usager",
}
ADDS_EXCLUES = ("https://www.adds.dj/", "https://www.adds.dj/histoires-de-reussite/", "https://www.adds.dj/contact/",
                "https://www.adds.dj/agence/textes-et-lois/")
SNPS_URL = "https://www.journalofficiel.dj/wp-content/uploads/2026/04/SNPS-23-27.pdf"
SNPS_TITRE = "Stratégie Nationale de Protection Sociale non Contributive pour le Renforcement du Capital Humain 2023-2027 (MASS)"
SNPS_DEBUT = 5   # pages 1-4 : couverture, sommaire, sigles


TITRES_ADDS = {
    "organisation-adds": "Organisation de l'Agence Djiboutienne de Développement Social",
    "programme-des-filets-sociaux-de-developpement": "Programme des filets sociaux (assistance sociale aux ménages pauvres)",
    "le-ministere-des-affaires-sociales-et-des-solidarites": "Le Ministère des Affaires Sociales et des Solidarités : missions",
    "financement-international": "Financements internationaux de l'ADDS",
    "presentation-adds": "Présentation de l'ADDS",
    "presentation-inds": "Présentation de l'Initiative Nationale de Développement Social (INDS)",
    "paer-projet-dappui-a-lentrepreneuriat-des-refugies": "PAER — Projet d'appui à l'entrepreneuriat des réfugiés",
    "drdip-projet-reponse-en-developpement-aux-deplacements-dans-la-corne-de-lafrique": "DRDIP — Projet de réponse aux déplacements dans la Corne de l'Afrique",
    "forje-projet-de-formation-des-jeunes-a-lentreprenariat": "FORJE — Projet de formation des jeunes à l'entrepreneuriat",
    "fdc-fond-de-developpement-communautaire": "FDC — Fonds de développement communautaire",
    "propeja": "PROPEJA — Projet de promotion de l'emploi des jeunes et de l'artisanat",
    "secretariat-etat": "Le Secrétariat d'État aux Affaires sociales",
    "entrepreneuriat-et-moyens-de-subsistances": "Entrepreneuriat et moyens de subsistance",
    "mot-du-directeur-general": "Mot du Directeur général de l'ADDS",
    "financement-national": "Financement national de l'ADDS",
    "agence": "L'Agence Djiboutienne de Développement Social",
    "formulaire-de-depot-des-plaintes": "Déposer une plainte auprès de l'ADDS (mécanisme de plaintes)",
    "himo": "HIMO — Travaux à haute intensité de main-d'œuvre",
    "fond-de-developpement-communautaire-de-obock": "Fonds de développement communautaire d'Obock",
    "fond-de-developpement-communautaire-de-tadjourah": "Fonds de développement communautaire de Tadjourah",
    "fond-de-developpement-communautaire-de-dikhil": "Fonds de développement communautaire de Dikhil",
    "fond-de-developpement-communautaire-ali-sabieh": "Fonds de développement communautaire d'Ali Sabieh",
    "fond-de-developpement-communautaire-arta": "Fonds de développement communautaire d'Arta",
    "zone-dintervention": "Zones d'intervention de l'ADDS",
    "structure-institutionnelle": "Structure institutionnelle de l'ADDS",
    "contexte": "Contexte social de Djibouti (ADDS)",
    "financement": "Financement de l'ADDS",
}


def titre_adds(url: str, texte: str) -> str:
    slug = url.rstrip("/").split("/")[-1]
    return "ADDS — " + TITRES_ADDS.get(slug, slug.replace("-", " "))


def nettoyer_adds(t: str) -> str:
    if "Main Menu" in t:   # menu complet en tête et en pied de page
        t = re.split(r"\n›\n[^\n]*\n", t, maxsplit=1)[-1]
        t = t.split("\nAccueil\nLe Ministére\nL’agence")[0]
    t = re.sub(r"\n(?=[a-zà-ÿ,.;:)])", " ", t)
    return t.strip()


def build():
    out, notes, stats = [], [], Counter()
    f = L.fiches_md(PREFIX, DATA / "fiches", THEMES)
    out += f; stats["fiches rédigées"] += len(f)

    # ADDS
    pages = json.loads((RAW / "adds_pages.json").read_text(encoding="utf-8"))
    for u, v in pages.items():
        if u in ADDS_EXCLUES or v["status"] != 200:
            continue
        texte = nettoyer_adds(v["texte"])
        if words(texte) < 60:
            notes.append(f"adds.dj : page trop courte, non reprise ({u})"); continue
        titre = titre_adds(u, texte)
        parts = decouper(texte, cible=400, max_=500)
        for i, p in enumerate(parts):
            doc = f"{titre} (site de l'Agence Djiboutienne de Développement Social, adds.dj, relevé le 2 décembre 2026)\n\n{p}"
            out.append(L.fiche(PREFIX, "adds", re.sub(r"\W+", "_", u.split("adds.dj/")[-1]).strip("_") or "accueil", i, doc,
                               theme="social_adds", category="protection_sociale", type_="page_web", source="adds.dj", url=u,
                               title=titre + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
            stats["pages adds.dj"] += 1

    # Journal officiel
    jo = json.loads((RAW / "jo_textes.json").read_text(encoding="utf-8"))
    en_base = L.urls_jo_en_base(RAW / "base_jo_urls.json", set(THEMES))
    for tid in JO:
        t = jo.get(str(tid))
        if not t or words(t["texte"]) < 30:
            notes.append(f"JO {tid} sans texte"); continue
        if t["link"] in en_base:
            notes.append(f"JO déjà en base (autre lot) : {t['titre'][:100]}"); continue
        f = L.jo_fiches(PREFIX, tid, t, theme="social_textes", category="protection_sociale", note=NOTE_JO.get(tid), notes=notes)
        out += f; stats["Journal officiel"] += len(f)

    # Stratégie nationale (OCR)
    pages_ocr = []
    for fp in sorted(glob.glob(str(RAW / "pdf" / "snps_png" / "p*.png.txt"))):
        n = int(re.search(r"p(\d+)\.png", fp).group(1))
        if n >= SNPS_DEBUT:
            pages_ocr.append(Path(fp).read_text(encoding="utf-8-sig"))
    texte = "\n".join(pages_ocr)
    texte = re.sub(r"-\n(?=[a-zà-ÿ])", "", texte)                      # césures
    texte = re.sub(r"(?m)^Stratégie Nationale De Protection Sociale non Contributive.*$", "", texte)   # en-tête courant
    texte = re.sub(r"\n(?=[a-zà-ÿ,;:)])", " ", texte)
    parts = decouper(texte, cible=400, max_=500)
    for i, p in enumerate(parts):
        out.append(L.fiche(PREFIX, "snps", "2023_2027", i, f"{SNPS_TITRE} — extrait {i + 1}/{len(parts)}\n\n{p}",
                           theme="social_strategie", category="protection_sociale", type_="document_pdf",
                           source="Ministère des Affaires Sociales et des Solidarités (journalofficiel.dj)", url=SNPS_URL,
                           title=f"{SNPS_TITRE} ({i + 1}/{len(parts)})"))
        stats["stratégie nationale 2023-2027 (OCR)"] += 1

    L.verifier_ids(out)
    CHUNKS.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in out), encoding="utf-8")
    th = Counter(c["theme"] for c in out)
    rep = [f"# Lot affaires sociales, ADDS et aides à la personne — {L.TODAY}", "",
           f"**{len(out)} fiches** : " + ", ".join(f"{k} {v}" for k, v in stats.most_common()), "",
           "| Thème | Fiches |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in th.most_common()]
    rep += ["", "## Points d'attention"] + ([f"- {n}" for n in notes] or ["- aucun"])
    rep += ["- plusieurs pages adds.dj décrivent l'organisation de l'époque de l'INDS (2008-2011) ; le site n'est pas tenu à jour",
            "- Stratégie 2023-2027 : texte issu d'OCR ; les tableaux (budgets, cibles) sont lus ligne à ligne et peu lisibles"]
    rep += ["", "## Textes du JO écartés"] + [f"- {k} : {v}" for k, v in JO_ECARTES.items()]
    rep += ["", "## Non indexé", "- adds.dj : accueil, histoires de réussite, contact (adresse reprise dans la fiche), liste des textes ; "
            "versions anglaise et arabe ; actualités", "- mass.gouv.dj : site inaccessible"]
    REPORT.write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(rep[:8 + len(th)]))
    for n in notes:
        print("  !", n)


def ingest(dry_run):
    from qdrant_client.models import FieldCondition, Filter, MatchAny
    chunks = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines()]
    L.ingest(chunks, {"lot précédent (thèmes social_*)": Filter(must=[FieldCondition(key="theme", match=MatchAny(any=list(THEMES)))])}, dry_run)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etape", choices=["build", "ingest"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    build() if a.etape == "build" else ingest(a.dry_run)
