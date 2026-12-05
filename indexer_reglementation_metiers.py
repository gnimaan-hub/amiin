# -*- coding: utf-8 -*-
"""
indexer_reglementation_metiers.py — Réglementation par secteur d'activité → base Amiin.

Source : « Base de données juridique » de la Chambre de commerce de Djibouti (CCD),
16 recueils sectoriels publiés sur https://ccd.dj/wp-content/uploads/2022/06/ (copie locale :
./Reglementation_metiers). Ce sont des compilations de textes du Journal officiel (vers 2012).

Remplace l'ancien indexer du 29/08 (copie : data_metiers/indexer_reglementation_metiers_ancien.py),
dont les 1 033 fiches ont été perdues le 25/11.

Étapes :
  python indexer_reglementation_metiers.py collect          # sommaires + textes des recueils, JO, base actuelle
  python indexer_reglementation_metiers.py build            # → data_metiers/chunks.jsonl + rapport.md
  python indexer_reglementation_metiers.py compare          # ancien découpage (régénéré) vs nouveau lot
  python indexer_reglementation_metiers.py ingest --dry-run
  python indexer_reglementation_metiers.py ingest

Principes :
  - un texte = une entrée du sommaire, repéré dans le corps du recueil ;
  - lois, décrets et ordonnances retrouvés au Journal officiel : texte et lien officiels (journalofficiel.dj) ;
    arrêtés et textes absents du JO en ligne : texte du recueil, lien vers le PDF ccd.dj ;
  - textes publiés depuis au JO qui modifient, complètent ou abrogent un texte : signalés dans sa fiche ;
  - un texte présent dans plusieurs recueils n'est indexé qu'une fois (secteurs listés) ;
  - textes déjà en base (codes complets, textes JO des lots CNSS / gouvernement) : non repris ;
  - agréments au Code des investissements d'une société et nominations : écartés (liste dans le rapport) ;
  - une fiche de synthèse par secteur liste les textes applicables.
Les fiches portent theme = metiers_<secteur> : un nouvel `ingest` remplace le lot entier.
Python : amiin_env, PYTHONPATH=D:/pip/packages (fitz, truststore).
"""
from __future__ import annotations

import argparse, json, re, sys, time, unicodedata, uuid
from collections import Counter, defaultdict
from pathlib import Path

import fitz
import requests

import kb_schema as S
from scraper_gouvernement import fr, group_articles, jo_text, split_articles, words

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent
PDF_DIR = ROOT / "Reglementation_metiers"
DATA = ROOT / "data_metiers"
COLLECT = DATA / "collect.json"
CHUNKS = DATA / "chunks.jsonl"
REPORT = DATA / "rapport.md"
COMPARE = DATA / "comparaison.md"
JO_INDEX = ROOT / "data_gouvernement" / "jo_index_titres.json"
TODAY = S.today()
CCD_URL = "https://ccd.dj/wp-content/uploads/2022/06/"

# fichier -> (clé, libellé, category kb_schema)
SECTEURS = {
    "activites-artisanales.pdf": ("artisanat", "Activités artisanales", "economie"),
    "activites-financieres-et-assurances.pdf": ("finance", "Activités financières et assurances", "economie"),
    "activites-immobilieres.pdf": ("immobilier", "Activités immobilières", "urbanisme"),
    "agriculture-peche-elevage.pdf": ("agriculture", "Agriculture, pêche et élevage", "economie"),
    "alimentation-generale.pdf": ("alimentation", "Alimentation générale", "economie"),
    "ameublement.pdf": ("ameublement", "Ameublement", "economie"),
    "automobiles-et-produits-connexes.pdf": ("automobile", "Automobiles et produits connexes", "transport"),
    "commerce.pdf": ("commerce", "Commerce", "economie"),
    "construction-btp.pdf": ("btp", "Construction et BTP", "urbanisme"),
    "hotellerie-tourisme-restauration.pdf": ("hotellerie", "Hôtellerie, tourisme et restauration", "tourisme"),
    "iaa.pdf": ("iaa", "Industries agroalimentaires", "economie"),
    "prestataires-de-services.pdf": ("services", "Prestataires de services", "economie"),
    "production-et-distribution-energies.pdf": ("energie", "Production et distribution d'énergies", "energie"),
    "sante.pdf": ("sante", "Santé", "sante"),
    "tic.pdf": ("tic", "Technologies de l'information et de la communication", "numerique"),
    "transport-logistique-et-entreposage.pdf": ("transport", "Transport, logistique et entreposage", "transport"),
}
THEMES = {f"metiers_{k}": cat for k, _, cat in SECTEURS.values()}

# Textes déjà présents en base sous forme complète (codes) : clé de référence -> code en base
DEJA_EN_BASE = {
    "loi:134/2011": "Code de commerce (437 fiches)",
    "loi:133/2005": "Code du travail",
    "loi:106/2000": "Code de l'environnement",
    "loi:101/2011": "Code des douanes",
}
ECARTER = [   # (motif sur le titre, raison)
    (r"agr[ée]ment au code des investissements", "agrément accordé à une société précise (cité dans la fiche de synthèse du secteur, texte non indexé)"),
    (r"portant nomination|nommant", "nomination de personnes, périmée (citée dans la synthèse, texte non indexé)"),
]

RE_TOC = re.compile(r"\.{4,}\s*(\d+)\s*$")
RE_INSTR = re.compile(r"(Loi|D[ée]cret|Arr[êe]t[ée]e?|Ordonnance|Circulaire|Instruction|D[ée]cision|D[ée]lib[ée]ration|Convention)\b", re.I)
SECTIONS = re.compile(r"^(LOIS?|D[EÉ]CRETS?|ARR[EÊ]T[EÉ]S?|ORDONNANCES?|CIRCULAIRES?|D[EÉ]CISIONS?|INSTRUCTIONS?)$", re.I)
FIN_TITRE = re.compile(r"^(L'ASSEMBL|LE PR[EÉ]SIDENT|LE MINISTRE|LE PREMIER|VU\b|Vu\b|Article\s|ARTICLE\s|SUR (LA )?PROPOSITION|Sur (la )?proposition|LE CONSEIL|Le Conseil)")


# ══════════════════════════════════════════════════════════════════════════════════════════
# Références de textes : « Loi n°72/AN/09/6ème L » -> loi:72/2009 ; « Décret n°2011-030/PR/MCI » -> decret:2011-30
# ══════════════════════════════════════════════════════════════════════════════════════════
def ascii_low(t: str) -> str:
    return unicodedata.normalize("NFKD", t.replace("’", "'")).encode("ascii", "ignore").decode().lower()


def _annee(y: str) -> int:
    y = int(y)
    return y if y > 1000 else (2000 + y if y <= 30 else 1900 + y)


RE_REF = re.compile(r"\b(loi|decret|arrete|ordonnance)s?\b(?:\s+(?:d'application|interministeriel|organique|de finances))?"
                    r"\s*(?:n\s*[°o]?\s*\.?|numero)?\s*(\d[\d\s]*?)\s*(?:/\s*an\s*/\s*(\d{1,4})|[-/‑]\s*(\d+))")


def refs(titre: str) -> list[str]:
    """Toutes les références citées dans un titre, dans l'ordre."""
    out = []
    for m in RE_REF.finditer(ascii_low(titre)):
        nat, num = m.group(1), re.sub(r"\s", "", m.group(2))
        nat = "loi" if nat in ("loi", "ordonnance") else nat
        if m.group(3):
            out.append(f"loi:{int(num)}/{_annee(m.group(3))}")
        elif m.group(4) and len(num) in (2, 4):
            out.append(f"{nat}:{_annee(num)}-{int(m.group(4))}")
        elif m.group(4):
            out.append(f"{nat}:{int(num)}-{int(m.group(4))}")
    return out


def mots_titre(t: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{4,}", ascii_low(t)) if w not in {"portant", "relatif", "relative", "fixant", "republique", "djibouti"}}


def sim(a: str, b: str) -> float:
    x, y = mots_titre(a), mots_titre(b)
    return len(x & y) / max(1, min(len(x), len(y)))


# ══════════════════════════════════════════════════════════════════════════════════════════
# 1. COLLECT
# ══════════════════════════════════════════════════════════════════════════════════════════
def lire_pdf(path: Path) -> tuple[list[tuple[str, int]], list[tuple[int, str]]]:
    """(sommaire [(titre, page)], corps [(page, ligne)]) sans en-têtes de page."""
    d = fitz.open(path)
    toc, buf, corps = [], [], []
    for i, page in enumerate(d):
        lines = [l.strip() for l in page.get_text().split("\n") if l.strip()]
        if sum(1 for l in lines if RE_TOC.search(l)) >= 3 or (toc and i <= 1 + len(toc) // 12 and any(RE_TOC.search(l) for l in lines)):
            for l in lines:
                if l.startswith(("P a g e", "BASE DE DONNEES")) or l.lower() in ("sommaire",):
                    continue
                m = RE_TOC.search(l)
                if m:
                    t = " ".join(buf + [RE_TOC.sub("", l)]).strip(" .")
                    buf = []
                    mi = RE_INSTR.search(t)
                    if mi and len(t[mi.start():]) >= 15:
                        toc.append((t[mi.start():].strip(" ."), int(m.group(1))))
                else:
                    buf.append(l)
            continue
        if i == 0:
            continue   # page de garde
        # en-tête : « P a g e N de M » / « BASE DE DONNEES ... » / libellé du secteur
        k = 0
        while k < len(lines) and k < 4 and (lines[k].startswith(("P a g e", "BASE DE DONNEES")) or (k >= 1 and lines[k - 1].startswith("BASE DE DONNEES"))):
            k += 1
        for l in lines[k:]:
            if not SECTIONS.match(l):
                corps.append((i + 1, l))
    return toc, corps


def localiser(toc, corps):
    """Position (indice de ligne) de chaque texte du sommaire dans le corps."""
    pos = []
    for t, p in toc:
        rs = refs(t)
        cle = rs[0] if rs else None
        debut = ascii_low(t)[:45]
        found = None
        ordre = sorted(range(len(corps)), key=lambda j: (corps[j][0] < p - 1, abs(corps[j][0] - p)))
        for j in ordre:
            l = corps[j][1]
            if not RE_INSTR.match(l):
                continue
            if l.rstrip().endswith(";") or ascii_low(l).startswith("vu"):
                continue
            if cle:
                r2 = refs(" ".join(x[1] for x in corps[j:j + 2]))
                if r2 and r2[0] == cle:
                    found = j; break
            elif ascii_low(" ".join(x[1] for x in corps[j:j + 3]))[:45] == debut:
                found = j; break
        pos.append(found)
    return pos


def textes_du_recueil(fichier: str) -> list[dict]:
    toc, corps = lire_pdf(PDF_DIR / fichier)
    pos = localiser(toc, corps)
    ordre = sorted((p, i) for i, p in enumerate(pos) if p is not None)
    fin = {i: (ordre[k + 1][0] if k + 1 < len(ordre) else len(corps)) for k, (p, i) in enumerate(ordre)}
    out = []
    for i, (t, p) in enumerate(toc):
        e = {"titre": re.sub(r"\s+", " ", t), "page": p, "refs": refs(t), "texte": ""}
        if pos[i] is not None:
            lignes = [l for _, l in corps[pos[i]:fin[i]]]
            k = 0   # saute les lignes du titre
            while k < len(lignes) and k < 6 and not FIN_TITRE.match(lignes[k]):
                k += 1
            e["texte"] = "\n".join(lignes[k:]).strip()
        out.append(e)
    return out


def collect():
    import os
    from dotenv import load_dotenv
    from qdrant_client import QdrantClient
    DATA.mkdir(exist_ok=True)
    col = {"recueils": {}, "jo": {}, "base": {}}
    if COLLECT.exists():
        old = json.loads(COLLECT.read_text(encoding="utf-8"))
        col["jo"] = old.get("jo", {})
    for f in SECTEURS:
        col["recueils"][f] = textes_du_recueil(f)
        vides = sum(1 for e in col["recueils"][f] if not e["texte"])
        print(f"  {f[:42]:42} {len(col['recueils'][f]):3} textes | non localisés {vides}")

    # correspondances JO : (même référence) et titres proches
    jo = json.loads(JO_INDEX.read_text(encoding="utf-8"))
    par_ref = defaultdict(list)
    for x in jo:
        rs = refs(x["titre"])
        if rs:
            par_ref[rs[0]].append(x)
    ids = set()
    for f, ents in col["recueils"].items():
        for e in ents:
            e["jo"] = None
            if e["refs"] and not e["refs"][0].startswith("arrete"):
                cands = sorted(par_ref.get(e["refs"][0], []), key=lambda x: -sim(x["titre"], e["titre"]))
                if cands and sim(cands[0]["titre"], e["titre"]) >= 0.34:
                    e["jo"] = cands[0]["id"]; ids.add(cands[0]["id"])
    # textes modificatifs : citent la référence et modifient / complètent / abrogent
    verbe = re.compile(r"modifi|complet|abrog|rectifi|remplac|amend|revis", re.I)
    modifs = defaultdict(list)
    for x in jo:
        rs = refs(x["titre"])
        if len(rs) >= 2 and verbe.search(ascii_low(x["titre"])):
            for r in rs[1:]:
                modifs[r].append({k: x[k] for k in ("id", "titre", "date", "link")})
    col["modifs"] = modifs
    for tid in sorted(ids):
        if str(tid) in col["jo"]:
            continue
        for a in range(5):
            try:
                col["jo"][str(tid)] = jo_text(tid); break
            except Exception as ex:
                if a == 4:
                    print(f"  ! JO {tid} : {ex}")
                time.sleep(5 * (a + 1))
    print(f"  JO : {len(ids)} textes ({sum(1 for k in ids if str(k) in col['jo'])} en cache)")

    # ce que la base contient déjà (liens JO)
    load_dotenv(ROOT / ".env")
    c = QdrantClient(url=os.environ["QDRANT_URL"], api_key=os.environ["QDRANT_API_KEY"], timeout=120)
    off, urls = None, Counter()
    while True:
        pts, off = c.scroll("djibouti_knowledge", limit=1000, offset=off, with_payload=["url", "theme"], with_vectors=False)
        for p in pts:
            if (p.payload.get("url") or "").startswith("https://www.journalofficiel.dj") and not (p.payload.get("theme") or "").startswith("metiers_"):
                urls[p.payload["url"]] += 1
        if off is None:
            break
    col["base"] = dict(urls)
    COLLECT.write_text(json.dumps(col, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"→ {COLLECT}")


# ══════════════════════════════════════════════════════════════════════════════════════════
# 2. BUILD
# ══════════════════════════════════════════════════════════════════════════════════════════
def chunk(key, i, document, *, theme, title, source, url, extra=None) -> dict:
    p = {"document": document.strip(), "title": title, "source": source, "type": "reglementation",
         "category": THEMES[theme], "original_id": f"metiers:{key}:{i}", "theme": theme, "url": url, "chunk_index": i}
    if extra:
        p.update(extra)
    return S.normalize_payload(p, date=TODAY)


def decouper(texte: str, cible=360, max_=460) -> list[str]:
    parts, cur, n = [], [], 0
    for l in texte.split("\n"):
        w = words(l)
        if w > max_:
            if cur:
                parts.append("\n".join(cur)); cur, n = [], 0
            ws = l.split()
            for i in range(0, len(ws), cible - 30):
                parts.append(" ".join(ws[i:i + cible]))
            continue
        if cur and n + w > cible:
            parts.append("\n".join(cur)); cur, n = [], 0
        cur.append(l); n += w
    if cur:
        parts.append("\n".join(cur))
    if len(parts) > 1 and words(parts[-1]) < 60:
        dernier = parts.pop()
        parts[-1] += "\n" + dernier
    return [p for p in parts if words(p) >= 8]


def recoller(t: str) -> str:
    """Recolle les lignes coupées par la mise en page du PDF (garde les débuts d'article / d'alinéa)."""
    out = []
    for l in t.split("\n"):
        if out and not re.match(r"^(Article|ARTICLE|Art\.|TITRE|CHAPITRE|SECTION|[-•*–]|\d+[°.)]|[a-z]\)|[A-Z]\)|VU|Vu)\b", l) \
                and not re.search(r"[.:;]$", out[-1]):
            out[-1] += " " + l
        else:
            out.append(l)
    return "\n".join(out)


def articles_complets(texte: str) -> list[tuple[str, str, str]]:
    """Découpe en articles SANS PERTE (contrairement à split_articles) : le texte placé sous un intitulé
    TITRE / CHAPITRE / SECTION hors de tout article (annexes, cahiers des charges, tableaux) est gardé,
    découpé en blocs dont le contexte est l'intitulé. Le préambule (avant l'article 1er) est omis."""
    re_art = re.compile(r"^Article\s+(\d+\s*(?:er|ème|bis|ter)?|premier)\b\s*[:.\-–]?\s*(.*)$", re.I)
    re_div = re.compile(r"^(TITRE|CHAPITRE|SECTION)\b", re.I)
    ctx = {"TITRE": "", "CHAPITRE": "", "SECTION": ""}
    arts, st = [], {"num": None, "cur": [], "hors": []}
    vu_article = False

    def flush():
        c = " > ".join(v for v in ctx.values() if v)
        if st["num"] is not None and st["cur"]:
            arts.append((c, st["num"], "\n".join(st["cur"]).strip()))
        if words("\n".join(st["hors"])) >= 8:
            for p in decouper("\n".join(st["hors"]), cible=360, max_=460):
                arts.append((c or "Annexe", "", p))
        st["num"], st["cur"], st["hors"] = None, [], []

    for l in texte.split("\n"):
        m = re_art.match(l)
        d = re_div.match(l)
        if m:
            flush()
            vu_article = True
            st["num"] = re.sub(r"\s+", "", m.group(1)).replace("premier", "1er")
            st["cur"] = [f"Article {st['num']}"] + ([m.group(2)] if m.group(2) else [])
        elif d:
            flush()
            lvl = d.group(1).upper()
            ctx[lvl] = l.strip()
            if lvl == "TITRE":
                ctx["CHAPITRE"] = ctx["SECTION"] = ""
            elif lvl == "CHAPITRE":
                ctx["SECTION"] = ""
        elif st["num"] is not None:
            st["cur"].append(l)
        elif vu_article:
            st["hors"].append(l)
    flush()
    return arts


def build():
    col = json.loads(COLLECT.read_text(encoding="utf-8"))
    out, stats, notes, ecartes = [], Counter(), [], []
    # 1. regroupe les textes par identité (référence ou titre) -> secteurs
    textes = {}
    for f, ents in col["recueils"].items():
        sk, sl, _ = SECTEURS[f]
        for e in ents:
            ident = e["refs"][0] if e["refs"] else ascii_low(e["titre"])[:80]
            if ident.startswith(("loi:", "decret:", "arrete:")) and ident in textes and sim(textes[ident]["titre"], e["titre"]) < 0.34:
                ident += ":" + sk
            t = textes.setdefault(ident, {**e, "secteurs": [], "fichiers": []})
            t["secteurs"].append(sk); t["fichiers"].append(f)
            if len(e["texte"]) > len(t["texte"]):
                t["texte"] = e["texte"]
    # modifications et abrogations entre textes des recueils (les arrêtés ne sont pas dans l'index du JO)
    verbe = re.compile(r"modifi|complet|abrog|rectifi|remplac|amend|revis")
    for ident, t in textes.items():
        if len(t["refs"]) >= 2 and verbe.search(ascii_low(t["titre"])):
            for r in t["refs"][1:]:
                if r in textes and r != ident and all((refs(m["titre"]) or [m["titre"]])[0] != ident for m in col["modifs"].get(r, [])):
                    col["modifs"].setdefault(r, []).append({"titre": t["titre"], "date": "", "link": None})
    # tarifs de l'électricité : l'article 33 de l'arrêté 2016-199/PR/MERN abroge tous les textes tarifaires antérieurs
    # (arrêtés absents de l'index du JO ; texte en vigueur indexé par le lot EDD, scraper_edd.py)
    for ident, t in textes.items():
        if re.search(r"tarifs? de vente d.{1,2}energie", ascii_low(t["titre"])):
            col["modifs"].setdefault(ident, []).append({
                "titre": "Arrêté n° 2016-199/PR/MERN du 22 mars 2016 (article 33 : tous les textes antérieurs relatifs au tarif d'électricité "
                         "sont abrogés ; tarifs en vigueur depuis juillet 2020 : arrêté n° 2020-071/PR/MERN)",
                "date": "2016-03-22",
                "link": "https://www.journalofficiel.dj/texte-juridique/arrete-n2016-199-pr-mern-portant-modification-des-tarifs-de-vente-denergie-electrique-et-des-redevances-accessoires/"})
    # tarifs de l'eau : l'article 5 de l'arrêté 2014-738/PR/MAEPE-RH abroge tous les textes contraires relatifs au tarif
    # d'eau et d'assainissement (texte en vigueur indexé par le lot ONEAD, scraper_onead.py)
    for ident, t in textes.items():
        if re.search(r"(tarif\w*|prix).{0,40}(cessions? d.{1,2}eau|vente d.{1,2}(l.{1,2})?eau)", ascii_low(t["titre"])):
            col["modifs"].setdefault(ident, []).append({
                "titre": "Arrêté n° 2014-738/PR/MAEPE-RH du 6 décembre 2014 fixant la tarification de l'ONEAD (article 5 : tous les textes "
                         "contraires relatifs au tarif d'eau et d'assainissement sont abrogés ; c'est la grille en vigueur)",
                "date": "2014-12-06",
                "link": "https://www.journalofficiel.dj/texte-juridique/arrete-n2014-738-pr-maepe-rh-fixant-nouvelle-tarification-de-lonead-pour-la-vente-de-leau-et-la-collecte-de-lassainissement-liquide/"})
    par_secteur = defaultdict(list)
    for ident, t in textes.items():
        sk = t["secteurs"][0]
        theme = f"metiers_{sk}"
        libelles = ", ".join(dict.fromkeys(SECTEURS[f][1] for f in t["fichiers"]))
        jo = col["jo"].get(str(t["jo"])) if t.get("jo") else None
        url_jo = jo["link"] if jo else None
        statut = []
        for m in sorted(col["modifs"].get(ident, []), key=lambda x: x["date"]):
            v = "abrogé" if re.search(r"abrog", ascii_low(m["titre"])) else "modifié"
            statut.append(f"{v} ou complété par : {m['titre'].strip()}" + (f" (JO du {fr(m['date'])})" if m['date'] else ""))
        info = {"titre": t["titre"], "ident": ident, "secteurs": t["secteurs"], "jo": url_jo,
                "ccd": CCD_URL + t["fichiers"][0], "statut": statut, "etat": ""}
        par_secteur_cles = t["secteurs"]
        raison = next((r for pat, r in ECARTER if re.search(pat, ascii_low(t["titre"]))), None)
        if ident in DEJA_EN_BASE:
            raison = f"déjà en base : {DEJA_EN_BASE[ident]}"
        elif url_jo and url_jo in col["base"]:
            raison = "déjà en base (texte du Journal officiel indexé par un autre lot)"
        if raison:
            ecartes.append((t["titre"], libelles, raison)); info["etat"] = raison
            for s in par_secteur_cles:
                par_secteur[s].append(info)
            continue
        if jo and words(jo["texte"]) >= max(40, 0.5 * words(t["texte"])):
            texte = jo["texte"] + ((chr(10) + jo["signature"]) if jo.get("signature") and jo["signature"][:40] not in jo["texte"] else "")
            source, url, origine = "journalofficiel.dj", url_jo, f"Journal officiel de la République de Djibouti, publié le {fr(jo['date'])}"
            titre = jo["titre"].strip()
        elif words(t["texte"]) >= 25:
            texte, source, url = recoller(t["texte"]), "ccd.dj", url_jo or CCD_URL + t["fichiers"][0]
            origine = "Base de données juridique de la Chambre de commerce de Djibouti (textes du Journal officiel, recueil de 2012). Texte reproduit tel qu'il figurait en 2012 : des textes plus récents ont pu le modifier (tarifs, prix, montants notamment)"
            titre = t["titre"]
        else:
            notes.append(f"texte introuvable dans le recueil ({t['fichiers'][0]}, p. {t['page']}) : {t['titre'][:110]}")
            info["etat"] = "titre seul (texte absent du recueil)"
            for s in par_secteur_cles:
                par_secteur[s].append(info)
            continue
        for s in par_secteur_cles:
            par_secteur[s].append(info)
        head = f"{titre}\nSecteur(s) : {libelles}. Source : {origine}."
        if statut:
            head += "\nAttention, texte " + " ; ".join(statut) + "."
        texte = re.sub(r"(?m)^(?:Art\.|ARTICLE)\s*(\d+\s*(?:er|bis|ter)?)\s*[:.]?\s*[‑\-–]?\s*", r"Article \1 : ", texte)
        arts = articles_complets(texte)
        groupes = group_articles(arts) if len(arts) >= 2 else [[("", "", p)] for p in decouper(texte)]
        key = re.sub(r"[^a-z0-9]+", "-", ident)[:60]
        for gi, g in enumerate(groupes):
            ctx, a0, a1 = g[0][0], g[0][1], g[-1][1]
            body = "\n".join(a[2] for a in g)
            doc = f"{head}\n{('[' + ctx + ']') if ctx else ''}\n\n{body}"
            ref = (f" | Art. {a0}" + (f" à {a1}" if a1 != a0 else "")) if a0 else (f" ({gi + 1}/{len(groupes)})" if len(groupes) > 1 else "")
            out.append(chunk(key, gi, doc, theme=theme, title=f"{titre[:115]}{ref}", source=source, url=url,
                             extra={"loi": titre, "contexte": ctx, "article_debut": a0, "article_fin": a1}))
            stats["jo" if source == "journalofficiel.dj" else "recueil"] += 1

    # 2. une fiche de synthèse par secteur
    for f, (sk, sl, _) in SECTEURS.items():
        infos = par_secteur.get(sk, [])
        lignes = []
        for x in infos:
            l = f"- {x['titre']}"
            if x["statut"]:
                l += " — " + " ; ".join(x["statut"])
            if x["etat"]:
                l += f" [{x['etat'].split(' (')[0]}]"
            if x["jo"]:
                l += f" (texte officiel : {x['jo']})"
            lignes.append(l)
        intro = (f"Réglementation du secteur « {sl} » à Djibouti : liste des lois, décrets et arrêtés applicables, "
                 f"d'après la base de données juridique de la Chambre de commerce de Djibouti (recueil de 2012, {len(infos)} textes). "
                 "Les textes signalés « modifié » ou « abrogé » ont été changés depuis au Journal officiel : vérifier la version en vigueur. "
                 "Pour créer une entreprise dans ce secteur, s'adresser au Guichet unique de l'ANPI.")
        parts = decouper("\n".join(lignes), cible=380, max_=480)
        for i, p in enumerate(parts):
            titre = f"Réglementation du secteur {sl} : textes applicables" + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")
            out.append(chunk(f"synthese-{sk}", i, f"{titre}\n{intro}\n\n{p}", theme=f"metiers_{sk}", title=titre,
                             source="ccd.dj", url=CCD_URL + f, extra={"type": "fiche_pratique"}))
            stats["synthese"] += 1
    for c in out:   # type fiche_pratique pour les synthèses
        if c["original_id"].startswith("metiers:synthese-"):
            c["type"] = "fiche_pratique"

    ids = Counter(c["original_id"] for c in out)
    dup = [k for k, v in ids.items() if v > 1]
    if dup:
        sys.exit(f"original_id en double : {dup[:5]}")
    CHUNKS.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in out), encoding="utf-8")
    th = Counter(c["theme"] for c in out)
    nmod = sum(1 for t in textes if col["modifs"].get(t))
    rep = [f"# Lot réglementation métiers — {TODAY}", "",
           f"**{len(out)} fiches** : " + ", ".join(f"{k} {v}" for k, v in stats.most_common()),
           f"Textes distincts : {len(textes)} | signalés modifiés ou abrogés au JO : {nmod} | écartés : {len(ecartes)}", "",
           "| Thème | Fiches |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in th.most_common()]
    rep += ["", "## Points d'attention"] + ([f"- {n}" for n in notes] or ["- aucun"])
    rep += ["", "## Textes écartés"] + [f"- {t} ({s}) : {r}" for t, s, r in ecartes]
    rep += ["", "## Textes signalés modifiés ou abrogés"] + [f"- {textes[k]['titre'][:120]} → " + " ; ".join(m["titre"][:100] for m in col["modifs"][k])
                                                         for k in textes if col["modifs"].get(k)]
    REPORT.write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(rep[:6 + len(th)]))
    print(f"  points d'attention : {len(notes)} | écartés : {len(ecartes)} → {REPORT}")


# ══════════════════════════════════════════════════════════════════════════════════════════
# 3. COMPARE : ancien découpage (1 033 fiches du 29/08, régénérées hors ligne) vs nouveau lot
# ══════════════════════════════════════════════════════════════════════════════════════════
def _norm(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", ascii_low(s))


def _shingles(tokens, n=4):
    return {" ".join(tokens[i:i + n]) for i in range(max(1, len(tokens) - n + 1))}


def compare():
    sys.path.insert(0, str(DATA))
    import indexer_reglementation_metiers_ancien as A
    ancien = []
    for f in SECTEURS:
        ancien += A.traiter_pdf(str(PDF_DIR / f), SECTEURS[f][1])
    new = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines()]
    kb = set().union(*(_shingles(_norm(c["document"])) for c in new))
    rapport = (REPORT.read_text(encoding="utf-8") if REPORT.exists() else "")
    par_loi, bilan, lignes, detail = defaultdict(list), Counter(), [], []
    for c in ancien:
        par_loi[(c["metadata"]["secteur"], c["metadata"]["loi"])].append(c)
    for (sect, loi), cs in sorted(par_loi.items()):
        texte = "\n".join(c["document"].split("\n", 1)[-1] for c in cs)
        phrases = [p for p in re.split(r"(?<=[.!?;:])\s+|\n", texte) if len(_norm(p)) >= 6]
        tot = cov = 0; manq = []
        for p in phrases:
            sh = _shingles(_norm(p)); n = len(_norm(p)); tot += n
            if len(sh & kb) / len(sh) >= 0.6:
                cov += n
            else:
                manq.append(p.strip())
        taux = cov / tot if tot else 1.0
        ecarte = any(ascii_low(loi)[:40] in ascii_low(l) for l in rapport.split("## Textes écartés", 1)[-1].split("\n") if l.startswith("- ")) \
            if "## Textes écartés" in rapport else False
        statut = "repris" if taux >= 0.85 else ("écarté (voir rapport)" if ecarte else ("partiel" if taux >= 0.5 else "À EXAMINER"))
        bilan[statut] += len(cs)
        lignes.append(f"| {statut} | {len(cs)} | {taux:.0%} | {sect} | {loi[:100]} |")
        if statut in ("partiel", "À EXAMINER"):
            detail.append(f"\n### {sect} — {loi[:120]}\n" + "\n".join(f"- {p[:250]}" for p in manq[:12]))
    rep = [f"# Comparaison ancien lot réglementation métiers ({len(ancien)} fiches) / nouveau lot — {TODAY}", "",
           "Couverture = part des phrases de l'ancienne fiche retrouvées (≥ 60 % des 4-grammes) dans le nouveau lot.", "",
           "**Bilan (fiches anciennes)** : " + ", ".join(f"{k} {v}" for k, v in bilan.most_common()), "",
           "| Statut | Fiches | Couverture | Secteur | Texte |", "|---|---:|---:|---|---|"] + lignes
    rep += ["", "## Phrases absentes (textes partiels ou à examiner)"] + detail
    COMPARE.write_text("\n".join(rep), encoding="utf-8")
    print(f"ancien : {len(ancien)} fiches | bilan : {dict(bilan)} → {COMPARE}")


# ══════════════════════════════════════════════════════════════════════════════════════════
# 4. INGEST
# ══════════════════════════════════════════════════════════════════════════════════════════
def ingest(dry_run: bool):
    import os, subprocess
    from dotenv import load_dotenv
    from qdrant_client import QdrantClient
    from qdrant_client.models import FieldCondition, Filter, MatchAny, MatchValue, PointStruct
    load_dotenv(ROOT / ".env")
    COL = "djibouti_knowledge"
    c = QdrantClient(url=os.environ["QDRANT_URL"], api_key=os.environ["QDRANT_API_KEY"], timeout=120)
    chunks = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines()]
    filters = {
        "lot précédent (thèmes metiers_*)": Filter(must=[FieldCondition(key="theme", match=MatchAny(any=list(THEMES)))]),
        "anciennes fiches (category reglementation_metiers)": Filter(must=[FieldCondition(key="category", match=MatchValue(value="reglementation_metiers"))]),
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
                                  json={"model": "jina-embeddings-v3", "input": [b["document"] for b in batch],
                                        "task": "retrieval.passage"}, timeout=120)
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
    ap.add_argument("etape", choices=["collect", "build", "compare", "ingest"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"collect": collect, "build": build, "compare": compare}.get(a.etape, lambda: ingest(a.dry_run))()
