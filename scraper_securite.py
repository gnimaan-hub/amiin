# -*- coding: utf-8 -*-
"""
scraper_securite.py — lot « Sécurité, forces de l'ordre, plainte, recours » de la base Amiin (créé le 02/12/2026).

Sources (toutes officielles) :
  - Code de procédure pénale, PDF publié par le ministère de la Justice (justice.gouv.dj, copie archivée par
    web.archive.org ; le site est inaccessible depuis l'extérieur) — absent de la base jusque-là ;
  - « Recueil de textes de base régissant la justice » (ministère de la Justice, même provenance) : organisation
    du ministère, Cour suprême, Cour d'appel et tribunal de première instance, tribunal administratif, juridictions
    de statut personnel, magistrature, Code pénitentiaire, avocats, notaires, huissiers ;
  - Journal officiel : police nationale, gendarmerie, protection civile, Médiateur, CNDH, aide judiciaire,
    mineurs, violences faites aux femmes et aux enfants, traite, cybercriminalité, règlement des prisons ;
  - fiches pratiques rédigées (data_securite/fiches/*.md) : porter plainte, garde à vue, aide judiciaire,
    recours, victimes de violences, forces de l'ordre.
  - Nettoyage : 4 pages de interieur.gouv.dj déjà en base contiennent un texte parasite « situs slot »
    (injection publicitaire sur le site du ministère) ; il est retiré et ces fiches sont ré-indexées.

Étapes
  python scraper_securite.py collect      # textes JO -> data_securite/raw/jo_textes.json
  python scraper_securite.py build        # -> data_securite/chunks.jsonl + rapport.md
  python scraper_securite.py ingest [--dry-run]
"""
from __future__ import annotations

import argparse, json, re, sys
from collections import Counter
from pathlib import Path

import lot_commun as L
from scraper_gouvernement import words

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data_securite"
RAW = DATA / "raw"
CHUNKS = DATA / "chunks.jsonl"
REPORT = DATA / "rapport.md"
PREFIX = "securite"

THEMES = {   # thème -> catégorie
    "securite_fiches": "securite",
    "securite_police": "securite",
    "securite_procedure_penale": "juridique",
    "securite_justice_organisation": "juridique",
    "securite_penitentiaire": "juridique",
    "securite_recours": "juridique",
    "securite_victimes": "juridique",
}
JO = {
    # police, gendarmerie, protection civile
    60787: "securite_police", 59182: "securite_police", 61364: "securite_police", 60675: "securite_police",
    64844: "securite_police", 63889: "securite_police", 59236: "securite_police", 82072: "securite_police",
    62578: "securite_police",
    # procédure pénale
    61556: "securite_procedure_penale",
    # recours
    63641: "securite_recours", 60115: "securite_recours", 60246: "securite_recours", 61381: "securite_recours",
    61910: "securite_recours", 62040: "securite_recours", 61235: "securite_recours", 61261: "securite_recours",
    # victimes, mineurs
    62016: "securite_victimes", 63108: "securite_victimes", 62234: "securite_victimes", 72177: "securite_victimes",
    62284: "securite_victimes", 79927: "securite_victimes",
    # prisons
    61290: "securite_penitentiaire",
}
JO_ECARTES = {
    "62279": "doublon de la loi 59/AN/14 sur la CNDH (même texte publié deux fois ; on garde 61910)",
    "81965": "loi 30/78 sur la garde à vue : modifiait l'ancien Code d'instruction criminelle, remplacé par le Code de procédure pénale (art. 64 à 66)",
    "64061": "décret 95-0038 (livre V du Code pénal) : pas de texte en ligne au JO",
    "104745": "loi 106/AN/24 contre le blanchiment (22 000 mots) : relève de la réglementation financière, pas de la sécurité des personnes",
    "59177, 59592, 60138": "contrôle de la circulation par la gendarmerie, unité de sécurité routière, indemnisation des victimes d'accident : repris dans le lot transport",
    "examens d'OPJ, régies, indemnités, nominations, stages": "textes internes aux services, sans intérêt pour l'usager",
}
NOTE_JO = {
    61556: "Cette loi modifie les articles 18 et 24 du Code de procédure pénale (liste des officiers et agents de police judiciaire).",
    60246: "Décret de 2008 ; l'organisation de la CNDH est aujourd'hui fixée par la loi n° 59/AN/14 et le décret n° 2015-210.",
    60787: "Texte publié au JO sous forme d'extrait.",
}
CPP_URL = "http://www.justice.gouv.dj/images/Telechargements/Code_de_procedure_penale.pdf"
RECUEIL_URL = "http://www.justice.gouv.dj/images/Telechargements/LESTEXTESDEBASESDELAJUSTICE.pdf"
CPP_NOTE = ("Texte publié par le ministère de la Justice (justice.gouv.dj). Les articles 18 et 24 (officiers et agents de police "
            "judiciaire) ont été modifiés par la loi n° 192/AN/12 du 30 décembre 2012, qui y ajoute la police nationale, le Service "
            "de documentation et de sécurité et les Garde-côtes.")
# Recueil : (début du titre dans le PDF, titre propre, thème) — dans l'ordre du document
RECUEIL = [
    ("Loi n°100/AN/00/4ème L relative aux attributions", "Loi n° 100/AN/00/4ème L relative aux attributions et à l'organisation du Ministère de la Justice", "securite_justice_organisation"),
    ("LOI N°77/AN/10/6ème L modifiant", "Loi n° 77/AN/10/6ème L modifiant et complétant la loi n° 100/AN/00 relative au Ministère de la Justice", "securite_justice_organisation"),
    ("LOI n°63/AN/10/6ème L portant réforme", "Loi n° 63/AN/10/6ème L portant réforme de la Cour suprême", "securite_justice_organisation"),
    ("Loi n°52/AN/94/3e L portant création", "Loi n° 52/AN/94/3ème L portant création d'une Cour d'Appel et d'un Tribunal de Première Instance", "securite_justice_organisation"),
    ("LOI n°82/AN/95/3ème L modifiant", "Loi n° 82/AN/95/3ème L modifiant la loi n° 52/AN/94 (Cour d'Appel et Tribunal de Première Instance)", "securite_justice_organisation"),
    ("Loi n°79/AN/10/6ème L modifiant", "Loi n° 79/AN/10/6ème L modifiant la loi n° 52/AN/94 (Cour d'Appel et Tribunal de Première Instance)", "securite_justice_organisation"),
    ("Décret n°95-0027/PR/MJ, relatif", "Décret n° 95-0027/PR/MJ relatif à l'application de la loi portant création d'une Cour d'Appel et d'un Tribunal de Première Instance", "securite_justice_organisation"),
    ("Loi Constitutionnelle n°215/AN/08", None, None),   # révision constitutionnelle : hors sujet ici
    ("LOI N°136/AN/97/3°L PORTANT CRÉATION", "Loi n° 136/AN/97/3ème L portant création d'une Chambre des Comptes et de Discipline Budgétaire", "securite_justice_organisation"),
    ("Loi n°122/AN/01/4ème L modifiant", "Loi n° 122/AN/01/4ème L modifiant la loi n° 136/AN/97 (Chambre des Comptes et de Discipline Budgétaire)", "securite_justice_organisation"),
    ("Loi n°56/AN/09/6ème L portant création", "Loi n° 56/AN/09/6ème L portant création d'un Tribunal Administratif", "securite_justice_organisation"),
    ("Loi n°8/AN/03/5ème L Relative", "Loi n° 8/AN/03/5ème L relative à l'organisation des juridictions de statut personnel, à leurs compétences et aux règles de procédure", "securite_justice_organisation"),
    ("Loi n°169/AN/02/4ème L Portant", "Loi n° 169/AN/02/4ème L portant organisation et compétence d'Al-Ma'adoun al chari", "securite_justice_organisation"),
    ("LOI ORGANIQUE N°3 /AN/93", "Loi organique n° 3/AN/93/3ème L relative au Conseil Supérieur de la Magistrature", "securite_justice_organisation"),
    ("Loi Organique n° 10/AN/01", "Loi organique n° 10/AN/01/4ème L modifiant la loi organique n° 3/AN/93 (Conseil Supérieur de la Magistrature)", "securite_justice_organisation"),
    ("Loi Organique n° 9/AN/01/4ème L portant Statut", "Loi organique n° 9/AN/01/4ème L portant Statut de la Magistrature", "securite_justice_organisation"),
    ("Décret n°2002-0062/PR/MJAPM", "Décret n° 2002-0062/PR/MJAPM fixant les modalités d'application du Statut de la Magistrature", "securite_justice_organisation"),
    ("Loi n°144/AN/80 portant Code", "Loi n° 144/AN/80 portant Code Pénitentiaire", "securite_penitentiaire"),
    ("Loi n°35/AN/09/6ème L portant Statut", "Loi n° 35/AN/09/6ème L portant Statut du Personnel de la Sécurité Pénitentiaire", "securite_penitentiaire"),
    ("Décret n°2011-006/PR/MJAP portant", "Décret n° 2011-006/PR/MJAP portant réorganisation des Établissements Pénitentiaires", "securite_penitentiaire"),
    ("Décret n°2011-007/PR/MJAP portant", "Décret n° 2011-007/PR/MJAP portant application de la loi relative au statut du personnel de la sécurité pénitentiaire", "securite_penitentiaire"),
    ("Loi n°236/AN/87/1ère L relative", "Loi n° 236/AN/87/1ère L relative à la profession d'Avocat", "securite_justice_organisation"),
    ("Loi n°170/AN/02/4ème L portant Statut", "Loi n° 170/AN/02/4ème L portant Statut du Notariat", "securite_justice_organisation"),
    ("Loi n°199/AN/07/5ème L portant", "Loi n° 199/AN/07/5ème L modifiant la loi n° 170/AN/02 portant Statut du Notariat", "securite_justice_organisation"),
    ("Loi n°36/AN/09/6ème L portant", "Loi n° 36/AN/09/6ème L portant Organisation de la Profession d'Huissier de Justice", "securite_justice_organisation"),
]
SPAM = re.compile(r"\s*\bsitus slot\b", re.I)


def collect():
    ids = list(JO) + [int(x) for x in ("62279", "81965", "64061", "104745", "59177", "59592", "60138")]
    d = L.jo_collecte(ids, RAW / "jo_textes.json")
    print(f"JO : {sum(1 for v in d.values() if v)}/{len(ids)} textes")


def nettoyer_pdf(t: str) -> str:
    t = re.sub(r"(?m)^\s*\d{1,3}\s*$", "", t)            # numéros de page seuls
    # une ligne qui commence par « titre », « chapitre »… en minuscule est la suite d'une phrase, pas un intitulé
    t = re.sub(r"\s*\n(?=(?:titre|chapitre|section|livre|paragraphe)\b)", " ", t)
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t


def build():
    jo = json.loads((RAW / "jo_textes.json").read_text(encoding="utf-8"))
    out, notes, stats = [], [], Counter()

    # 1. fiches
    f = L.fiches_md(PREFIX, DATA / "fiches", THEMES)
    out += f; stats["fiches rédigées"] += len(f)

    # 2. Code de procédure pénale
    cpp = nettoyer_pdf((RAW / "cpp" / "cpp.txt").read_text(encoding="utf-8"))
    f = L.jo_fiches(PREFIX, "cpp", {"titre": "Code de procédure pénale de Djibouti", "texte": cpp, "link": CPP_URL},
                    theme="securite_procedure_penale", category="juridique", note=CPP_NOTE, source="justice.gouv.dj", notes=notes)
    out += f; stats["Code de procédure pénale"] += len(f)

    # 3. Recueil des textes de base de la justice
    rec = (RAW / "cpp" / "textes_base_justice.txt").read_text(encoding="utf-8")
    pos = []
    start = rec.find(RECUEIL[0][0], 3000)   # après le sommaire
    for needle, titre, theme in RECUEIL:
        i = rec.find(needle, start)
        if i < 0:
            sys.exit(f"Recueil : titre introuvable « {needle} »")
        pos.append((i, needle, titre, theme)); start = i + len(needle)
    pos.append((len(rec), None, None, None))
    for k, (i, needle, titre, theme) in enumerate(pos[:-1]):
        if not titre:
            notes.append(f"Recueil : « {needle}… » non repris (révision constitutionnelle)"); continue
        seg = nettoyer_pdf(rec[i:pos[k + 1][0]])
        seg = seg.split("\n", 1)[1] if "\n" in seg else seg   # le titre est repris dans l'en-tête
        f = L.jo_fiches(PREFIX, f"recueil{k:02d}", {"titre": titre, "texte": seg, "link": RECUEIL_URL}, theme=theme,
                        category=THEMES[theme], source="justice.gouv.dj", notes=notes,
                        note="Recueil de textes de base régissant la justice (ministère de la Justice, Direction de la législation).")
        out += f; stats["recueil justice"] += len(f)

    # 4. Journal officiel
    en_base = L.urls_jo_en_base(RAW / "base_jo_urls.json", set(THEMES))
    for tid, theme in JO.items():
        t = jo.get(str(tid))
        if not t or words(t["texte"]) < 30:
            notes.append(f"JO {tid} sans texte"); continue
        if t["link"] in en_base:
            notes.append(f"JO déjà en base (autre lot) : {t['titre'][:100]}"); continue
        f = L.jo_fiches(PREFIX, tid, t, theme=theme, category=THEMES[theme], note=NOTE_JO.get(tid), notes=notes)
        out += f; stats["Journal officiel"] += len(f)

    L.verifier_ids(out)
    CHUNKS.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in out), encoding="utf-8")
    th = Counter(c["theme"] for c in out)
    rep = [f"# Lot sécurité, forces de l'ordre, plainte et recours — {L.TODAY}", "",
           f"**{len(out)} fiches** : " + ", ".join(f"{k} {v}" for k, v in stats.most_common()), "",
           "| Thème | Fiches |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in th.most_common()]
    rep += ["", "## Points d'attention"] + ([f"- {n}" for n in notes] or ["- aucun"])
    rep += ["", "## Textes du JO écartés"] + [f"- {k} : {v}" for k, v in JO_ECARTES.items()]
    rep += ["", "## Non indexé",
            "- code_protection_mineurs.pdf (justice.gouv.dj) : même texte que la loi 95/AN/15 du JO, indexée depuis le JO",
            "- aide_judiciaire.pdf : repris dans la fiche « Aide judiciaire » ; le nom, le téléphone mobile et l'e-mail personnels "
            "de la magistrate présidant le Bureau d'aide judiciaire ne sont PAS repris (données personnelles)",
            "- publication_2022.pdf (justice.gouv.dj) : scan illisible",
            "", "## Nettoyage", "- 4 pages interieur.gouv.dj (lot gouvernement) : texte parasite « situs slot » retiré, fiches ré-indexées"]
    REPORT.write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(rep[:8 + len(th)]))
    for n in notes:
        print("  !", n)


def nettoyer_spam(dry_run: bool):
    """Retire « situs slot » des fiches existantes et les ré-indexe (même identifiant Qdrant)."""
    import os, requests
    from qdrant_client.models import PointStruct
    c = L.client()
    pts, off, cibles = [], None, []
    while True:
        pts, off = c.scroll(L.COL, limit=1000, offset=off, with_payload=True, with_vectors=False)
        cibles += [p for p in pts if SPAM.search(p.payload.get("document") or "")]
        if off is None:
            break
    print(f"  texte parasite « situs slot » : {len(cibles)} fiches")
    if dry_run or not cibles:
        return
    for p in cibles:
        p.payload["document"] = SPAM.sub("", p.payload["document"]).strip()
    r = requests.post("https://api.jina.ai/v1/embeddings", headers={"Authorization": f"Bearer {os.environ['JINA_API_KEY']}"},
                      json={"model": "jina-embeddings-v3", "input": [p.payload["document"] for p in cibles], "task": "retrieval.passage"}, timeout=120)
    r.raise_for_status()
    c.upsert(L.COL, [PointStruct(id=p.id, vector=e["embedding"], payload=p.payload) for p, e in zip(cibles, r.json()["data"])], wait=True)
    print(f"  {len(cibles)} fiches nettoyées et ré-indexées : " + " ; ".join(p.payload.get("title", "")[:60] for p in cibles))


def ingest(dry_run):
    from qdrant_client.models import FieldCondition, Filter, MatchAny
    chunks = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines()]
    L.ingest(chunks, {"lot précédent (thèmes securite_*)": Filter(must=[FieldCondition(key="theme", match=MatchAny(any=list(THEMES)))])}, dry_run)
    nettoyer_spam(dry_run)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etape", choices=["collect", "build", "ingest"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"collect": collect, "build": build}.get(a.etape, lambda: ingest(a.dry_run))()
