# -*- coding: utf-8 -*-
"""
scraper_gouvernement.py — Organes du gouvernement de Djibouti (composition, attributions,
organisation, sites officiels) → base de connaissances Amiin.

Remplace maj_gouvernement.py et fix_composition.py (incident du 25/11/2026).

Étapes (séparées pour pouvoir relire avant d'écrire en base) :
  python scraper_gouvernement.py collect          # télécharge → data_gouvernement/collect.json
  python scraper_gouvernement.py build            # fabrique → data_gouvernement/chunks.jsonl + rapport.md
  python scraper_gouvernement.py ingest --dry-run # ce qui serait supprimé / ajouté
  python scraper_gouvernement.py ingest           # sauvegarde Qdrant, remplace le lot, indexe

Sources :
  - presidence.dj : composition du gouvernement (contacts), institutions, Président
  - journalofficiel.dj (API WordPress) : décret 2026-105/PRE (attributions, 1 article / organe),
    lois et décrets d'organisation de chaque ministère (texte le plus récent publié)
  - sites des ministères accessibles (pages institutionnelles, sans les actualités)

Toutes les fiches portent theme="organes_gouvernement" : un nouvel `ingest` remplace le lot entier.
Python : amiin_env (bs4). Certificats : magasin Windows via `truststore` (PYTHONPATH=D:/pip/packages).
"""
from __future__ import annotations

import argparse, datetime, hashlib, html, json, re, sys, time, unicodedata, uuid
from collections import Counter
from pathlib import Path
from urllib.parse import urljoin, urlparse, urldefrag

try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

import requests
from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import kb_schema as S  # noqa: E402

DATA = ROOT / "data_gouvernement"
COLLECT = DATA / "collect.json"
CHUNKS = DATA / "chunks.jsonl"
REPORT = DATA / "rapport.md"
THEME = "organes_gouvernement"
TODAY = datetime.date.today().isoformat()
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 AmiinBot/1.0"}
JO_API = "https://www.journalofficiel.dj/wp-json/wp/v2/texte-juridique"
DECRET_ATTRIB = 211688            # Décret n° 2026-105/PRE fixant les attributions des Ministères
DECRET_GOUV = 211696              # Décret n° 2026-092/PRE portant nomination des membres du Gouvernement (17/05/2026)
DECRET_PM = 211651                # Décret n° 2026-091/PRE portant nomination du Premier Ministre (14/05/2026)
URL_COMPOSITION = "https://www.presidence.dj/composition"

# ── Les 26 organes (ordre = articles 1 à 26 du décret 2026-105/PRE) ──────────────────────────
# jo : textes d'organisation retenus (les plus récents publiés au JO pour cet organe)
# site : site officiel ; acces : "wp" (API WordPress), "crawl", "sitemap", "accueil", ou None
# etat_site : constat du 30/11/2026 quand le site n'est pas exploitable
ORGANES = [
    dict(n=1, key="primature", nom="Primature (Premier Ministre)", rang="Premier Ministre", cat="gouvernement",
         jo=[61725, 62056], site="https://primature.gouv.dj/", acces="wp"),
    dict(n=2, key="justice", nom="Ministère de la Justice et des Affaires Pénitentiaires, chargé des Droits de l'Homme, chargé des Relations avec le Parlement",
         cat="juridique", jo=[61495], site="https://justice.gouv.dj/", acces=None, etat_site="hors service (certificat expiré, erreur 503)"),
    dict(n=3, key="economie", nom="Ministère de l'Économie et des Finances, chargé de l'Industrie", cat="economie",
         jo=[61416], site="https://economie.gouv.dj/", acces=None, etat_site="hors service (certificat expiré, erreur 503)"),
    dict(n=4, key="affaires_etrangeres", nom="Ministère des Affaires Étrangères et de la Coopération Internationale, Porte-Parole du Gouvernement",
         cat="gouvernement", jo=[61488], site="https://diplomatie.gouv.dj/", acces="crawl"),
    dict(n=5, key="defense", nom="Ministère de la Défense", cat="securite", jo=[], site=None, acces=None),
    dict(n=6, key="interieur", nom="Ministère de l'Intérieur", cat="administration", jo=[],
         site="https://interieur.gouv.dj/", acces="wp"),
    dict(n=7, key="budget", nom="Ministère du Budget", cat="economie", jo=[61850, 63233],
         site="https://budget.gouv.dj/", acces=None, etat_site="hors service (erreur 500)"),
    dict(n=8, key="sante", nom="Ministère de la Santé", cat="sante", jo=[80410], site="https://sante.gouv.dj/", acces="crawl"),
    dict(n=9, key="education", nom="Ministère de l'Éducation Nationale et de la Formation Professionnelle", cat="education",
         jo=[105169], site="https://education.gouv.dj/", acces=None, etat_site="injoignable"),
    dict(n=10, key="enseignement_superieur", nom="Ministère de l'Enseignement Supérieur et de la Recherche", cat="education",
         jo=[61417], site="https://mensur.gouv.dj/", acces=None, etat_site="injoignable"),
    dict(n=11, key="femme_famille", nom="Ministère de la Femme et de la Famille", cat="gouvernement",
         jo=[62485], site="https://famille.gouv.dj/", acces=None, etat_site="hors service (certificat expiré, erreur 503)"),
    dict(n=12, key="agriculture", nom="Ministère de l'Agriculture, de l'Eau, de la Pêche, de l'Élevage et des Ressources Halieutiques",
         cat="economie", jo=[], site="http://www.maem.dj/", acces="accueil"),
    dict(n=13, key="infrastructures", nom="Ministère des Infrastructures et de l'Équipement", cat="transport",
         jo=[61954, 62313], site=None, acces=None),
    dict(n=14, key="affaires_musulmanes", nom="Ministère des Affaires Musulmanes et des Biens Wakfs", cat="culture",
         jo=[63230], site=None, acces=None),
    dict(n=15, key="affaires_sociales", nom="Ministère des Affaires Sociales et des Solidarités", cat="protection_sociale",
         jo=[62392], site="https://sociales.gouv.dj/", acces=None, etat_site="pas de contenu lisible (application JavaScript)"),
    dict(n=16, key="energie", nom="Ministère de l'Énergie, chargé des Ressources Naturelles", cat="energie",
         jo=[63500], site="http://www.mern.dj/", acces="crawl"),
    dict(n=17, key="travail", nom="Ministère du Travail, chargé de la Formalisation et de la Protection Sociale", cat="travail",
         jo=[62900], site="https://travail.gouv.dj/", acces=None, etat_site="pas de contenu lisible (application JavaScript)"),
    dict(n=18, key="environnement", nom="Ministère de l'Environnement et du Développement Durable", cat="geographie",
         jo=[63476], site=None, acces=None),
    dict(n=19, key="ville_habitat", nom="Ministère de la Ville, de l'Urbanisme et de l'Habitat", cat="urbanisme",
         jo=[61848], site="https://logement.gouv.dj/", acces=None, etat_site="hors service (certificat expiré, erreur 503)"),
    dict(n=20, key="communication", nom="Ministère de la Communication, chargé des Postes et des Télécommunications", cat="numerique",
         jo=[62608], site="https://communication.gouv.dj/", acces="sitemap"),
    dict(n=21, key="commerce_tourisme", nom="Ministère du Commerce et du Tourisme", cat="economie",
         jo=[71179], site=None, acces=None),
    dict(n=22, key="jeunesse_culture", nom="Ministère de la Jeunesse et de la Culture", cat="culture",
         jo=[63499], site=None, acces=None),
    dict(n=23, key="decentralisation", nom="Ministère Délégué chargé de la Décentralisation", rang="Ministère délégué", cat="administration",
         jo=[62394], site="https://decentralisation.gouv.dj/", acces=None, etat_site="hors service (certificat expiré, erreur 503)"),
    dict(n=24, key="numerique", nom="Ministère Délégué chargé de l'Économie Numérique et de l'Innovation", rang="Ministère délégué", cat="numerique",
         jo=[63501], site="https://numerique.gouv.dj/", acces=None, etat_site="pas de contenu lisible (application JavaScript)"),
    dict(n=25, key="investissements", nom="Ministère Délégué chargé des Investissements et du Développement du Secteur Privé", rang="Ministère délégué",
         cat="economie", jo=[63474], site="https://investissement.gouv.dj/", acces="wp",
         note_site="Le site présente encore l'organe sous son ancien statut de Secrétariat d'État ; il est devenu Ministère délégué avec le gouvernement du 17 mai 2026."),
    dict(n=26, key="sports", nom="Secrétariat d'État chargé des Sports", rang="Secrétariat d'État", cat="culture", jo=[], site=None, acces=None),
]
BY_N = {o["n"]: o for o in ORGANES}

# ── Changements postérieurs au décret 2026-092/PRE (vérifiés, avec sources) ─────────────────
# presidence.dj/composition n'est pas toujours tenue à jour : à revoir à chaque relance.
CORRECTIONS = {
    5: dict(
        nom_brut="M. Aden Ali Mahamade", fonction="Ministre de la Défense", depuis="5 novembre 2026",
        nomination="décret présidentiel immédiatement exécutoire du 5 novembre 2026 (installé le 8 novembre 2026 ; "
                   "décret pas encore publié au Journal officiel en ligne au 30/11/2026)",
        contexte="Il succède à Hassan Omar Mohamed Bourhan, ministre de la Défense depuis 2019 et reconduit le 17 mai 2026, "
                 "décédé en juillet 2026 alors qu'il était en fonction ; l'intérim avait été assuré par le ministre de l'Intérieur, "
                 "Omar Abdi Said. Diplomate de carrière, Aden Ali Mahamade a notamment été directeur de la Coopération internationale "
                 "au ministère des Affaires étrangères, puis ambassadeur de Djibouti en Érythrée.",
        source="adi.dj", url="https://www.adi.dj/article/139076",
        sources=["https://www.adi.dj/article/139070", "https://www.adi.dj/article/139076",
                 "https://interieur.gouv.dj/deces-de-son-excellence-hassan-omar-mohamed-bourhan-le-ministere-de-linterieur-rend-hommage-a-un-grand-serviteur-de-letat/"],
    ),
}


def fr(d: str) -> str:
    """2026-06-11 -> 11/06/2026"""
    return "/".join(reversed(d[:10].split("-"))) if re.match(r"\d{4}-\d\d-\d\d", d or "") else d


TODAY_FR = fr(TODAY)

# Pages institutionnelles de presidence.dj (la Constitution, déjà en base, n'est pas reprise ici)
PAGES_PRESIDENCE = {
    "presentation-generale": "gouvernement", "biographie-du-president": "gouvernement", "regions": "geographie",
    "assemblee-nationale": "institution", "conseil-constitutionnel": "institution",
    "conseil-superieur-de-la-magistrature": "institution", "mediateur-de-la-republique": "institution",
    "commission-nationale-de-la-communication": "institution", "les-symboles": "culture",
    "investir-a-djibouti": "economie",
}

# URLs à ne pas collecter : actualités (iront dans une collection séparée), médias, pages techniques
SKIP_URL = re.compile(r"/(actualit|article|articles|news|evenement|agenda|video|videos|type-video|galerie|gallery|photo|media|tag|category|"
                      r"author|feed|wp-|search|recherche|login|header-\d|sample-page|rencontre-|lang/)|[?&](page|p|s|tmpl|print)=|"
                      r"/\d+-joomla|joomla|/components/|"
                      r"\.(pdf|jpe?g|png|gif|zip|docx?|xlsx?|pptx?|mp4|mp3)$", re.I)
SKIP_WP_SLUGS = {"attributions-des-ministeres", "composition", "videos", "type-video", "agenda", "projets", "actualite",
                 "actualites", "lien-utile", "sample-page"}


# ══════════════════════════════════════════════════════════════════════════════════════════
# Outils
# ══════════════════════════════════════════════════════════════════════════════════════════

def get(url, **kw):
    for a in range(3):
        try:
            r = requests.get(url, headers=H, timeout=45, **kw)
            if r.status_code in (429, 502, 503, 504):
                time.sleep(4 * (a + 1)); continue
            r.encoding = r.apparent_encoding if r.encoding in (None, "ISO-8859-1") else r.encoding
            return r
        except requests.RequestException:
            time.sleep(3 * (a + 1))
    return None


def html_to_text(fragment: str) -> str:
    s = BeautifulSoup(fragment, "html.parser")
    for t in s(["script", "style", "noscript", "iframe", "svg", "form"]):
        t.decompose()
    for br in s.find_all("br"):
        br.replace_with("\n")
    txt = s.get_text("\n", strip=True)
    txt = re.sub(r"[ \t\u00a0]+", " ", txt)
    return re.sub(r"\n{2,}", "\n", txt).strip()


def page_text(raw_html: str) -> tuple[str, str]:
    """(titre, texte principal) d'une page HTML."""
    s = BeautifulSoup(raw_html, "html.parser")
    title = (s.find("h1").get_text(" ", strip=True) if s.find("h1") else
             (s.title.get_text(" ", strip=True) if s.title else ""))
    for t in s(["script", "style", "noscript", "nav", "header", "footer", "aside", "form", "iframe", "svg"]):
        t.decompose()
    cands = s.find_all(["main", "article"]) + s.find_all(class_=re.compile(r"(entry-content|page-content|main-content|item-page|content)", re.I))
    best = max(cands, key=lambda e: len(e.get_text(" ", strip=True).split()), default=None)
    body = s.body or s
    if best is None or len(best.get_text(" ", strip=True).split()) < 0.3 * len(body.get_text(" ", strip=True).split()):
        best = body
    return title, html_to_text(str(best))


def words(t: str) -> int:
    return len(t.split())


def jo_text(tid: int) -> dict:
    r = get(f"{JO_API}/{tid}")
    j = r.json()
    acf = j.get("acf") or {}
    return {
        "id": tid, "titre": html.unescape(j["title"]["rendered"]), "date": j["date"][:10], "link": j["link"],
        "reference": acf.get("reference"), "signature": html_to_text(acf.get("signature") or ""),
        "texte": html_to_text(j["content"]["rendered"]),
    }


# ══════════════════════════════════════════════════════════════════════════════════════════
# 1. COLLECT
# ══════════════════════════════════════════════════════════════════════════════════════════

def parse_composition(raw_html: str) -> list[dict]:
    s = BeautifulSoup(raw_html, "html.parser")
    for t in s(["script", "style", "nav", "header", "footer"]):
        t.decompose()
    lines = [l.strip() for l in s.get_text("\n", strip=True).split("\n") if l.strip() and l.strip() not in ("Composition du gouvernement", "×")]
    re_nom = re.compile(r"^(M\.|Mme|Dr\.?)\s+\S")
    membres, cur = [], None
    for l in lines:
        if re_nom.match(l):
            cur = {"nom_brut": l, "fonction": "", "telephone": "", "email": "", "site_web": ""}
            membres.append(cur)
        elif cur is not None:
            if "@" in l and not cur["email"]:
                cur["email"] = l
            elif l.startswith("http") and not cur["site_web"]:
                cur["site_web"] = l
            elif re.match(r"^[\(\+\d][\d\s\(\)\+\-/]{6,}$", l) and not cur["telephone"]:
                cur["telephone"] = re.sub(r"\s+", " ", l)
            elif not cur["fonction"]:
                cur["fonction"] = re.sub(r"\s+", " ", l)
    return membres


def crawl_site(start: str, max_pages: int = 60, sitemap: bool = False) -> list[dict]:
    host = urlparse(start).netloc
    queue, seen, pages = [start], set(), []
    if sitemap:
        sm = get(urljoin(start, "/sitemap.xml"))
        if sm is not None and sm.ok:
            queue += re.findall(r"<loc>(.*?)</loc>", sm.text)
    while queue and len(pages) < max_pages:
        url = urldefrag(queue.pop(0))[0].rstrip("/") or start
        if url in seen or (SKIP_URL.search(url) and url.rstrip("/") != start.rstrip("/")):
            continue
        seen.add(url)
        r = get(url)
        if r is None or not r.ok or "html" not in r.headers.get("content-type", ""):
            continue
        title, text = page_text(r.text)
        pages.append({"url": r.url, "titre": title, "texte": text})
        if not sitemap:
            for a in BeautifulSoup(r.text, "html.parser").find_all("a", href=True):
                u = urldefrag(urljoin(r.url, a["href"]))[0]
                if urlparse(u).netloc == host and u.rstrip("/") not in seen:
                    queue.append(u)
        time.sleep(0.8)
    return pages


def wp_pages(site: str) -> list[dict]:
    r = get(urljoin(site, "/wp-json/wp/v2/pages"), params={"per_page": 100, "_fields": "slug,link,title,content"})
    out = []
    for p in r.json():
        if p["slug"] in SKIP_WP_SLUGS or SKIP_URL.search(p["link"]):
            continue
        out.append({"url": p["link"], "titre": html.unescape(p["title"]["rendered"]), "texte": html_to_text(p["content"]["rendered"])})
    return out


def collect():
    DATA.mkdir(exist_ok=True)
    out = {"date": TODAY}

    print("[1/5] Composition du gouvernement (presidence.dj)")
    r = get(URL_COMPOSITION)
    out["composition"] = parse_composition(r.text)
    print(f"      {len(out['composition'])} membres")

    print("[2/5] Décrets 2026-091, 2026-092 et 2026-105/PRE (Journal officiel)")
    out["decret_attributions"] = jo_text(DECRET_ATTRIB)
    out["decret_gouvernement"] = jo_text(DECRET_GOUV)
    out["decret_pm"] = jo_text(DECRET_PM)

    print("[3/5] Textes d'organisation (Journal officiel)")
    out["jo"] = {}
    for o in ORGANES:
        for tid in o["jo"]:
            t = jo_text(tid)
            out["jo"][str(tid)] = t
            print(f"      {o['key']:22} {t['date']} {words(t['texte']):6} mots  {t['titre'][:80]}")
            time.sleep(0.5)

    print("[4/5] Pages institutionnelles (presidence.dj)")
    out["presidence"] = {}
    for slug in PAGES_PRESIDENCE:
        rr = get(f"https://www.presidence.dj/page/{slug}")
        if rr is not None and rr.ok:
            title, text = page_text(rr.text)
            out["presidence"][slug] = {"url": rr.url, "titre": title, "texte": text}
            print(f"      {slug:40} {words(text):5} mots")

    print("[5/5] Sites des ministères")
    out["sites"] = {}
    for o in ORGANES:
        if not o.get("acces"):
            continue
        try:
            if o["acces"] == "wp":
                pages = wp_pages(o["site"])
            elif o["acces"] == "accueil":
                rr = get(o["site"]); t, x = page_text(rr.text); pages = [{"url": rr.url, "titre": t, "texte": x}]
            else:
                pages = crawl_site(o["site"], sitemap=(o["acces"] == "sitemap"))
        except Exception as e:  # un site en panne ne bloque pas les autres
            print(f"      {o['key']:22} ERREUR {e}"); pages = []
        out["sites"][o["key"]] = pages
        print(f"      {o['key']:22} {len(pages):3} pages, {sum(words(p['texte']) for p in pages):6} mots")

    COLLECT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ {COLLECT}")


# ══════════════════════════════════════════════════════════════════════════════════════════
# 2. BUILD
# ══════════════════════════════════════════════════════════════════════════════════════════

def split_articles(text: str, garder_hors: bool = False) -> list[tuple[str, str, str]]:
    """Découpe un texte juridique en (contexte, numéro d'article, texte de l'article).
    garder_hors=True : le texte placé sous un intitulé (SECTION…) sans « Article » (listes d'attributions,
    annexes) est gardé comme suite du dernier article (« 12 (suite) ») au lieu d'être perdu."""
    lines = text.split("\n")
    ctx = {"TITRE": "", "CHAPITRE": "", "SECTION": ""}
    arts, cur_num, cur, last_num = [], None, [], None
    re_art = re.compile(r"^Article\s+(\d+\s*(?:er|ème|bis|ter)?|premier)\b\s*[:.\-–]?\s*(.*)$", re.I)
    re_div = re.compile(r"^(TITRE|CHAPITRE|SECTION)\b", re.I)

    def flush():
        if cur_num is not None and cur:
            c = " > ".join(v for v in ctx.values() if v)
            arts.append((c, cur_num, "\n".join(cur).strip()))

    pending_div = None
    for l in lines:
        m = re_art.match(l)
        d = re_div.match(l)
        if m:
            flush()
            cur_num = last_num = re.sub(r"\s+", "", m.group(1)).replace("premier", "1er")
            cur = [f"Article {cur_num}"] + ([m.group(2)] if m.group(2) else [])
            pending_div = None
        elif d:
            flush(); cur_num, cur = None, []
            level = d.group(1).upper()
            ctx[level] = l.strip()
            if level == "TITRE":
                ctx["CHAPITRE"] = ctx["SECTION"] = ""
            elif level == "CHAPITRE":
                ctx["SECTION"] = ""
            pending_div = level
        elif pending_div and cur_num is None and len(l) < 160:
            ctx[pending_div] += " : " + l.strip()   # intitulé de la division sur la ligne suivante
            pending_div = None
        elif cur_num is not None:
            cur.append(l)
        elif garder_hors and last_num is not None:
            cur_num, cur = f"{last_num} (suite)", [l]
    flush()
    return arts


def group_articles(arts, target=380, hard=480):
    """Regroupe des articles consécutifs (même contexte) en morceaux de ~target mots."""
    groups, cur, cur_w = [], [], 0
    for a in arts:
        w = words(a[2])
        if cur and (cur_w + w > target or a[0] != cur[0][0]):
            groups.append(cur); cur, cur_w = [], 0
        if w > hard:  # article très long : découpé
            ws = a[2].split()
            for i in range(0, len(ws), target - 40):
                groups.append([(a[0], a[1], " ".join(ws[i:i + target]))])
            continue
        cur.append(a); cur_w += w
    if cur:
        groups.append(cur)
    return groups


STRUCT_RE = re.compile(
    r"\b((?:Direction|Inspection|Secrétariat|Agence|Office|Centre|Institut|Bureau|Cellule|Fonds|Autorité|Observatoire|Caisse|"
    r"Programme|Division|Département|Préfecture|Commission|Conseil|Délégation|Haut[- ]Commissariat|Établissement|Etablissement|Service)"
    r"(?:\s+(?:Générale?|Nationale?|Centrale?|Régionale?|Technique|Exécutif|Permanent))?"
    r"\s+(?:de\s+la|de\s+l['’]|des|du|de|d['’]|pour\s+la|pour\s+le|pour\s+les|chargée?\s+(?:de\s+la|de\s+l['’]|des|du|de))\s*"
    r"[A-ZÉÈÊÀÂÎÔÛÇ][\w'’\-]*(?:\s+(?:et|de|des|du|la|le|les|l['’]|d['’]|à|aux|en|pour)?\s*[A-ZÉÈÊÀÂÎÔÛÇa-zéèêàâîôûç][\w'’\-]*){0,9})")
STRUCT_STOP = re.compile(
    r"\s+(?:est|sont|qui|dont|a|ont|lui|leur|leurs|il|ils|elle|elles|se|y|que|comporte|comportent|comprennent|"
    r"les\s+(?:directions|services|structures|organes)|suivante?s?|composée?s?|regroupe|regroupent|relève|relèvent|relevant|auprès|constitue|participe|vise|met|deux|trois|quatre|cinq|chargée?s?|placée?s?|dirigée?s?|rattachée?s?|comprend|assure|veille|exerce|peut|doit|sera|seront|"
    r"contribue|s['’]appuie|s['’]engage|dans|sa|son|ses|cette|ce|par|sur|avec|selon|Article|Art|Monsieur|Madame|Mme|M|Dr|"
    r"À|A|La|Le|Les|L['’]\w*|Cit[ée]|Cite|Ministerielle|Learn|More)\b.*$")
STRUCT_EXCLU = re.compile(r"\b(Ministres?|présente? loi|présent décret|Nations Unies|OPEP|Banque Mondiale)\b", re.I)
_PETITS = {"de", "des", "du", "la", "le", "les", "et", "à", "aux", "en", "pour", "d", "l", "sur"}


def _decapitaliser(ligne: str) -> str:
    """« INSPECTION GENERALE DES SERVICES » -> « Inspection Generale des Services » (lignes en majuscules)."""
    lettres = [c for c in ligne if c.isalpha()]
    if len(lettres) < 8 or sum(c.isupper() for c in lettres) / len(lettres) < 0.9:
        return ligne
    return " ".join(w.lower() if w.lower() in _PETITS else w.capitalize() for w in ligne.split())


def _cle(s: str) -> str:
    s = unicodedata.normalize("NFKD", re.sub(r"['’`]", " ", s)).encode("ascii", "ignore").decode().lower()
    return " ".join(w for w in re.sub(r"[^a-z]+", " ", s).split() if w not in _PETITS)


STRUCT_LIGNE = re.compile(
    r"^[\s–\-•·*\d.)]*(?:la |le |l['’]|une |un )?((?:sous-direction|direction|inspection|service|division|cellule|office|agence|centre|institut|"
    r"secrétariat|bureau|département|commission|conseil|fonds|observatoire)\b(?:\s+(?:générale?|nationale?|centrale?|technique))?\s+"
    r"(?:de la|de l['’]|des|du|d['’]|de)\s*.{3,110}?)\s*[;:.,]?\s*$", re.I)


def extract_structures(*texts: str) -> list[str]:
    c = Counter()
    for t in texts:
        # Énumérations en minuscules : « – la direction des services judiciaires ; »
        for l in t.split("\n"):
            m = STRUCT_LIGNE.match(l)
            if m:
                s = STRUCT_STOP.sub("", m.group(1)).strip(" ,;:.-’'")
                s = re.sub(r"\s*\(.*$", "", s)
                if 3 <= len(s.split()) <= 10 and not STRUCT_EXCLU.search(s):
                    c[s[0].upper() + s[1:]] += 1
        t = " ".join(_decapitaliser(l) for l in t.split("\n"))
        for m in STRUCT_RE.finditer(t):
            s = STRUCT_STOP.sub("", m.group(1)).strip(" ,;:.-’'")
            for _ in range(3):
                s = re.sub(r"\s+(et|de|des|du|la|le|les|à|aux|en|pour|d|l)$", "", s, flags=re.I)
            if 3 <= len(s.split()) <= 10 and not STRUCT_EXCLU.search(s):
                c[s] += 1
    # Dédoublonne sans tenir compte de la casse, des accents ni des apostrophes ; garde la forme la plus fréquente
    best = {}
    for s, n in c.most_common():
        best.setdefault(_cle(s), s)
    return sorted(best.values(), key=_cle)


def civilite(nom_brut: str) -> tuple[str, str]:
    civ = "Madame" if nom_brut.startswith("Mme") else ("Docteur" if nom_brut.startswith("Dr") else "Monsieur")
    nom = re.sub(r"^(M\.|Mme\.?|Dr\.?)\s+", "", nom_brut).strip()
    nom = " ".join(w if w.isupper() is False else w.capitalize() for w in nom.split())
    return civ, nom


def chunk(kind, key, i, document, *, type_, category, title, source, url=None, extra=None) -> dict:
    p = {"document": document.strip(), "title": title, "source": source, "type": type_, "category": category,
         "original_id": f"gouv:{kind}:{key}:{i}", "theme": THEME, "url": url}
    if extra:
        p.update(extra)
    return S.normalize_payload(p, date=TODAY)


def build():
    col = json.loads(COLLECT.read_text(encoding="utf-8"))
    out, notes = [], []

    # ── Attributions (décret 2026-105/PRE) : article n ↔ organe n ──────────────────────────
    dec = col["decret_attributions"]
    art_by_n = {}
    for ctx, num, txt in split_articles(dec["texte"]):
        n = int(re.match(r"\d+", num).group()) if re.match(r"\d+", num) else 1
        art_by_n[n] = txt
    dec_label = f"Décret n° {dec['reference']} du Président de la République fixant les attributions des Ministères (publié au Journal officiel le {fr(dec['date'])})"

    # ── Composition : décret 2026-092/PRE (noms et fonctions officiels) + presidence.dj (contacts) ──
    dg, dpm = col["decret_gouvernement"], col["decret_pm"]
    officiels = [(int(m.group(1)), m.group(2), m.group(3).strip(), m.group(4).strip())
                 for m in re.finditer(r"(?m)^(\d{1,2})\.\s*\n?\s*(M\.|Mme\.?|Dr\.?)\s+(.+)\n(.+)$", dg["texte"])]
    contacts = col["composition"]
    if len(officiels) != 26 or len(contacts) != 26:
        sys.exit(f"Composition : {len(officiels)} membres au décret, {len(contacts)} sur presidence.dj (26 attendus) — vérifier avant d'aller plus loin.")
    def toks(s):
        s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
        return {w for w in re.findall(r"[a-z]{3,}", s)}
    membres = []
    for (num, civ, nom, fonction), ct in zip(officiels, contacts):
        if not toks(nom) <= toks(ct["nom_brut"]):
            sys.exit(f"Décret et presidence.dj divergent au rang {num} : {nom!r} ≠ {ct['nom_brut']!r}")
        membres.append({**ct, "nom_brut": f"{civ} {nom}", "fonction": fonction})
    date_gouv = re.search(r"Fait à Djibouti, le (.+)$", dg["texte"], re.M).group(1).strip()
    date_pm = re.search(r"Fait à Djibouti, le (.+)$", dpm["texte"], re.M).group(1).strip()
    ref_gouv = f"Décret n° {dg['reference']} du {date_gouv} portant nomination des membres du Gouvernement"
    ref_pm = f"Décret n° {dpm['reference']} du {date_pm} portant nomination du Premier Ministre"
    def mots(s):
        s = re.sub(r"[’']", " ", s.lower())
        return {w for w in re.findall(r"[a-zàâçéèêëîïôûùüœ]{5,}", s)} - {"ministre", "ministere", "ministère", "charge", "chargé", "délégué", "delegue"}
    for o, m in zip(ORGANES, membres):
        if o["n"] > 1 and not (mots(o["nom"]) & mots(m["fonction"])):
            sys.exit(f"Ordre inattendu : organe {o['n']} ({o['nom']}) ≠ membre « {m['fonction']} »")
        o["membre"] = m
    # Changements postérieurs au décret (contacts du ministère conservés)
    for n, corr in CORRECTIONS.items():
        o = BY_N[n]
        o["correction"] = corr
        o["membre"] = {**o["membre"], "nom_brut": corr["nom_brut"], "fonction": corr["fonction"]}

    recap = []
    for o in ORGANES:
        m = o["membre"]
        civ, nom = civilite(m["nom_brut"])
        fonction = m["fonction"]
        o["titulaire"] = f"{civ} {nom}"
        if o["n"] == 1:
            phrase = f"Le Premier Ministre de la République de Djibouti est {civ} {nom}."
        elif o["n"] == 26:
            phrase = f"{civ} {nom} est {fonction} du gouvernement de Djibouti."
        else:
            m_ = re.match(r"^Ministre\s+(Délégué(e)?\s+)?(.*)$", fonction, flags=re.I)
            role = m_.group(3).strip() if m_ else fonction
            delegue = bool(m_ and m_.group(1))
            if civ == "Madame":
                pref = "La Ministre Déléguée" if delegue else "La Ministre"
            else:
                pref = "Le Ministre Délégué" if delegue else "Le Ministre"
            phrase = f"{pref} {role} de la République de Djibouti est {civ} {nom}."
        o["phrase"] = phrase
        contacts = " | ".join(x for x in [f"Téléphone : {m['telephone']}" if m["telephone"] else "",
                                          f"E-mail : {m['email']}" if m["email"] else "",
                                          f"Site : {m['site_web']}" if m["site_web"] else ""] if x)
        corr = o.get("correction")
        if corr:
            o["nomination_txt"] = f"Nommé(e) par {corr['nomination']}."
            doc = (f"{phrase}\n{civ} {nom} ({fonction}) a été nommé(e) par {corr['nomination']}. {corr['contexte']}\n"
                   f"Le gouvernement est dirigé par le Président de la République, Chef du Gouvernement, Ismaïl Omar Guelleh.\n"
                   f"Coordonnées du ministère publiées par la Présidence : {contacts}\nSources : " + " ; ".join(corr["sources"]))
            src, url = corr["source"], corr["url"]
        else:
            nomination = ref_pm if o["n"] == 1 else ref_gouv
            o["nomination_txt"] = f"Nommé(e) par le {nomination}."
            doc = (f"{phrase}\n{civ} {nom} ({fonction}) est membre du gouvernement de la République de Djibouti, nommé(e) par le {nomination} "
                   f"(Journal officiel). Le gouvernement est dirigé par le Président de la République, Chef du Gouvernement, Ismaïl Omar Guelleh.\n"
                   f"Coordonnées publiées par la Présidence : {contacts}")
            src, url = "journalofficiel.dj", dg["link"]
        out.append(chunk("membre", o["key"], 0, doc, type_="page_web", category="gouvernement",
                         title=f"Gouvernement | {fonction[:90]} : {civ} {nom}", source=src, url=url))
        recap.append(f"{o['n']}. {civ} {nom} — {fonction}" + (f" (nommé le {corr['depuis']})" if corr else ""))

    notes_recap = "".join(f"\nNote : {BY_N[n]['nom']} — {c['contexte']}" for n, c in CORRECTIONS.items())
    out.append(chunk("composition", "recap", 0,
                     f"Composition du gouvernement de la République de Djibouti au {TODAY_FR} — liste complète des 26 membres ({ref_gouv}, "
                     f"mis à jour des changements intervenus depuis ; Premier Ministre nommé par le {ref_pm}).\n"
                     "Le Président de la République, Ismaïl Omar Guelleh, est Chef du Gouvernement.\n" + "\n".join(recap) + notes_recap,
                     type_="page_web", category="gouvernement", title="Gouvernement | Liste complète des membres", source="journalofficiel.dj", url=dg["link"]))

    # ── Par organe : attributions, textes d'organisation, site, fiche de synthèse ─────────
    for o in ORGANES:
        nom_org = o["nom"]
        att = art_by_n.get(o["n"], "")
        if not att:
            notes.append(f"{o['key']} : article {o['n']} introuvable dans le décret")
        att_body = att.split("\n", 2)[-1] if att.count("\n") >= 2 else att
        intro = f"Attributions — {nom_org} ({o['titulaire']}, {o['membre']['fonction']})\nSource : {dec_label}, article {o['n']}."
        ws = att_body.split()
        parts = [" ".join(ws[i:i + 380]) for i in range(0, len(ws), 340)] or [""]
        for i, part in enumerate(parts):
            out.append(chunk("attributions", o["key"], i, f"{intro}\n\n{part}", type_="reglementation", category=o["cat"],
                             title=f"Attributions | {nom_org[:90]}" + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else ""),
                             source="journalofficiel.dj", url=dec["link"],
                             extra={"loi": f"Décret n° {dec['reference']}", "article_debut": str(o["n"]), "article_fin": str(o["n"])}))

        org_texts = [col["jo"][str(t)] for t in o["jo"]]
        for t in org_texts:
            arts = split_articles(t["texte"], garder_hors=True)
            if not arts:
                notes.append(f"{o['key']} : texte {t['id']} sans article détecté")
                continue
            head = (f"{t['titre']} (Journal officiel, publié le {fr(t['date'])})\n"
                    f"Texte d'organisation le plus récent publié au Journal officiel pour l'actuel {nom_org}"
                    f" — dirigé par {o['titulaire']}. L'intitulé du ministère a pu changer depuis l'adoption du texte.")
            for gi, g in enumerate(group_articles(arts)):
                ctx = g[0][0]
                a0, a1 = g[0][1], g[-1][1]
                body = "\n".join(a[2] for a in g)
                doc = f"{head}\n{('[' + ctx + ']') if ctx else ''}\n\n{body}"
                out.append(chunk(f"organisation{t['id']}", o["key"], gi, doc, type_="loi_article", category=o["cat"],
                                 title=f"Organisation | {nom_org[:70]} | Art. {a0}" + (f" à {a1}" if a1 != a0 else ""),
                                 source="journalofficiel.dj", url=t["link"],
                                 extra={"loi": t["titre"], "contexte": ctx, "article_debut": a0, "article_fin": a1}))

        pages = [p for p in col["sites"].get(o["key"], []) if words(p["texte"]) >= 50]
        # retire les lignes répétées sur la majorité des pages (menus, pieds de page)
        if len(pages) >= 4:
            freq = Counter(l for p in pages for l in set(p["texte"].split("\n")))
            boiler = {l for l, n in freq.items() if n >= max(3, len(pages) * 0.5)}
            for p in pages:
                p["texte"] = "\n".join(l for l in p["texte"].split("\n") if l not in boiler)
        seen_h = set()
        titres = Counter(p["titre"] for p in pages)
        nom_tokens = toks(o["titulaire"]) - {"monsieur", "madame", "docteur"}
        kept_pages = []
        for pi, p in enumerate(pages):
            h = hashlib.md5(re.sub(r"\W+", "", p["texte"].lower()).encode()).hexdigest()
            if h in seen_h or words(p["texte"]) < 50:
                continue
            seen_h.add(h)
            # Pages d'accueil = vitrines d'actualités (souvent anciennes) : écartées sauf si c'est la seule page
            if len(pages) > 1 and urlparse(p["url"]).path.rstrip("/") in ("", "/index.php", "/fr/accueil"):
                notes.append(f"{o['key']} : page d'accueil écartée (actualités) — {p['url']}")
                continue
            # Page personnelle (biographie, mot du ministre…) : gardée seulement si elle concerne le titulaire actuel
            if re.search(r"biograph|mot[-\s]du[-\s](premier[-\s])?ministre|secr[ée]taire[-\s]d|la-secretaire", p["url"] + " " + p["titre"], re.I):
                if not nom_tokens <= toks(p["texte"]):
                    notes.append(f"{o['key']} : page écartée car elle ne concerne pas le titulaire actuel ({o['titulaire']}) — {p['url']}")
                    continue
            titre = p["titre"] if titres[p["titre"]] == 1 else f"{p['titre']} — {urlparse(p['url']).path.strip('/').replace('-', ' ') or 'accueil'}"
            kept_pages.append(p)
            head = f"{titre} — {nom_org}\nPage du site officiel {urlparse(p['url']).netloc}, consultée le {TODAY_FR}."
            if o.get("note_site"):
                head += " " + o["note_site"]
            ws = p["texte"].split()
            parts = [" ".join(ws[i:i + 380]) for i in range(0, len(ws), 340)]
            for i, part in enumerate(parts):
                out.append(chunk("site", o["key"], f"{pi}_{i}", f"{head}\n\n{part}", type_="page_web", category=o["cat"],
                                 title=f"{titre[:80]} | {urlparse(p['url']).netloc}", source=urlparse(p["url"]).netloc,
                                 url=p["url"], extra={"chunk_index": i}))
        pages = kept_pages

        # Fiche de synthèse de l'organe
        structures = extract_structures(*(t["texte"] for t in org_texts), *(p["texte"] for p in pages))
        o["structures"] = structures
        m = o["membre"]
        site = m["site_web"] or o.get("site") or ""
        etat = o.get("etat_site")
        lignes = [
            f"{nom_org} — fiche de synthèse (gouvernement de la République de Djibouti, informations au {TODAY_FR}).",
            o["phrase"],
            f"Rang : {o.get('rang', 'Ministère')}. {o['nomination_txt']}",
            "Contacts officiels : " + " | ".join(x for x in [m["telephone"] and f"téléphone {m['telephone']}", m["email"] and f"e-mail {m['email']}"] if x) + ".",
            (f"Site web : {site}" + (f" (constat du {TODAY_FR} : {etat})" if etat else "") + ".") if site else "Site web : aucun site officiel connu.",
            f"Attributions : fixées par l'article {o['n']} du {dec_label}.",
            "Résumé des attributions : " + " ".join(att_body.split()[:90]) + ("…" if words(att_body) > 90 else ""),
        ]
        if org_texts:
            lignes.append("Textes d'organisation publiés au Journal officiel : " + " ; ".join(f"{t['titre']} (publié le {fr(t['date'])})" for t in org_texts) + ".")
        else:
            lignes.append("Aucune loi ni aucun décret d'organisation de ce ministère n'est publié au Journal officiel en ligne.")
        if structures:
            lignes.append(f"Organisation interne : {len(structures)} directions, services et organismes recensés (voir la fiche « Structures »).")
            src_txt = ", ".join([t["titre"].split(" portant")[0] for t in org_texts] + ([urlparse(site).netloc] if pages and site else []))
            out.append(chunk("structures", o["key"], 0,
                             f"Structures du {nom_org} (dirigé par {o['titulaire']}) : directions, services et organismes rattachés.\n"
                             f"Liste établie à partir de : {src_txt}. Les textes anciens peuvent citer des structures depuis "
                             f"renommées ou transférées à un autre ministère.\n\n" + "\n".join(f"- {s}" for s in structures[:90]),
                             type_="fiche_pratique", category=o["cat"], title=f"Structures | {nom_org[:100]}",
                             source="Gouvernement de Djibouti (synthèse Amiin)"))
        out.append(chunk("fiche", o["key"], 0, "\n".join(lignes), type_="fiche_pratique", category="gouvernement",
                         title=f"Fiche | {nom_org[:100]}", source="Gouvernement de Djibouti (synthèse Amiin)",
                         url=site if site.startswith("http") else None))

    # ── Président et institutions (presidence.dj) ────────────────────────────────────────
    out.append(chunk("president", "pr", 0,
                     "Le Président de la République de Djibouti est Monsieur Ismaïl Omar Guelleh. Il est Chef de l'État et Chef du Gouvernement : "
                     "il préside le Conseil des Ministres et nomme les membres du gouvernement. "
                     f"Il a nommé le Premier Ministre, Monsieur Abdoulkader Kamil Mohamed, par le {ref_pm}, "
                     f"puis les 26 membres du gouvernement actuel par le {ref_gouv}.\nSite officiel : https://www.presidence.dj",
                     type_="fiche_pratique", category="gouvernement", title="Président de la République de Djibouti",
                     source="presidence.dj", url="https://www.presidence.dj"))
    NOTES_PRESIDENCE = {
        "biographie-du-president": "Texte de présentation publié par la Présidence ; certaines mentions (par exemple le gouvernement "
                                   "de mai 2021) sont antérieures au gouvernement actuel, nommé le 17 mai 2026.",
    }
    for slug, cat in PAGES_PRESIDENCE.items():
        p = col["presidence"].get(slug)
        if not p or words(p["texte"]) < 40:
            notes.append(f"presidence.dj/{slug} : vide ou absent"); continue
        ws = p["texte"].split()
        parts = [" ".join(ws[i:i + 380]) for i in range(0, len(ws), 340)]
        head = f"{p['titre']} — Présidence de la République de Djibouti\nPage de presidence.dj consultée le {TODAY_FR}."
        if slug in NOTES_PRESIDENCE:
            head += " " + NOTES_PRESIDENCE[slug]
        for i, part in enumerate(parts):
            out.append(chunk("presidence", slug, i, f"{head}\n\n{part}", type_="page_web",
                             category=cat, title=f"{p['titre'][:90]} | presidence.dj", source="presidence.dj", url=p["url"],
                             extra={"chunk_index": i}))

    # ── Écriture + rapport ───────────────────────────────────────────────────────────────
    ids = Counter(c["original_id"] for c in out)
    dup = [k for k, v in ids.items() if v > 1]
    if dup:
        sys.exit(f"original_id en double : {dup[:5]}")
    with CHUNKS.open("w", encoding="utf-8") as f:
        for c in out:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    kinds = Counter(c["original_id"].split(":")[1].rstrip("0123456789") for c in out)
    rep = [f"# Lot « organes du gouvernement » — {TODAY}", "", f"**{len(out)} fiches** : " + ", ".join(f"{k} {v}" for k, v in kinds.most_common()), ""]
    rep += ["| # | Organe | Titulaire | Attrib. | Textes d'organisation | Pages site | Structures |", "|---|---|---|---|---|---|---|"]
    for o in ORGANES:
        nat = sum(1 for c in out if c["original_id"].startswith(f"gouv:attributions:{o['key']}:"))
        norg = sum(1 for c in out if c["original_id"].startswith("gouv:organisation") and f":{o['key']}:" in c["original_id"])
        nsite = sum(1 for c in out if c["original_id"].startswith(f"gouv:site:{o['key']}:"))
        txts = ", ".join(col["jo"][str(t)]["titre"].split(" portant")[0] for t in o["jo"]) or "—"
        rep.append(f"| {o['n']} | {o['nom'][:60]} | {o['titulaire']} | {nat} | {txts} ({norg}) | {nsite or (o.get('etat_site') or '—')} | {len(o['structures'])} |")
    rep += ["", "## Points d'attention"] + [f"- {n}" for n in notes] + ["", "## Fiches de synthèse (aperçu)"]
    for c in out:
        if c["type"] == "fiche_pratique":
            rep += ["", "```", c["document"], "```"]
    REPORT.write_text("\n".join(rep), encoding="utf-8")
    print(f"{len(out)} fiches → {CHUNKS}\nRapport → {REPORT}")
    for n in notes:
        print("  !", n)


# ══════════════════════════════════════════════════════════════════════════════════════════
# 3. INGEST
# ══════════════════════════════════════════════════════════════════════════════════════════

def ingest(dry_run: bool):
    import os
    from dotenv import load_dotenv
    from qdrant_client import QdrantClient
    from qdrant_client.models import FieldCondition, Filter, MatchAny, MatchValue, PointStruct
    load_dotenv(ROOT / ".env")
    COL = "djibouti_knowledge"
    c = QdrantClient(url=os.environ["QDRANT_URL"], api_key=os.environ["QDRANT_API_KEY"], timeout=120)
    chunks = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines()]

    # Ce qui est remplacé : le lot précédent + les anciennes fiches presidence.dj (composition, attributions 2021,
    # accueil, présentation) + sante.gouv.dj (recollecté). La Constitution (presidence.dj) est conservée.
    old_presidence = ["https://www.presidence.dj/composition", "https://www.presidence.dj/page/attributions-des-ministeres",
                      "https://www.presidence.dj/page/attributions-des-ministeres-2", "https://www.presidence.dj",
                      "https://www.presidence.dj/page/presentation-generale"]
    filters = {
        "lot précédent": Filter(must=[FieldCondition(key="theme", match=MatchValue(value=THEME))]),
        "presidence.dj obsolète": Filter(must=[FieldCondition(key="source", match=MatchValue(value="presidence.dj")),
                                               FieldCondition(key="url", match=MatchAny(any=old_presidence))]),
    }
    if any(c_["source"] == "sante.gouv.dj" for c_ in chunks):
        filters["sante.gouv.dj (avril)"] = Filter(must=[FieldCondition(key="source", match=MatchValue(value="sante.gouv.dj"))])
    S.ensure_indexes(c, COL)
    before = c.get_collection(COL).points_count
    for label, f in filters.items():
        print(f"  à supprimer — {label} : {c.count(COL, count_filter=f, exact=True).count}")
    print(f"  à ajouter : {len(chunks)} | base actuelle : {before}")
    if dry_run:
        print("[DRY RUN] rien n'a été écrit."); return

    import subprocess
    subprocess.run([sys.executable, str(ROOT / "tools" / "qdrant_backup.py"), "backup"], check=True)
    for label, f in filters.items():
        c.delete(COL, points_selector=f, wait=True)
    tokens = 0
    for i in range(0, len(chunks), 32):
        batch = chunks[i:i + 32]
        for a in range(4):
            r = requests.post("https://api.jina.ai/v1/embeddings", headers={"Authorization": f"Bearer {os.environ['JINA_API_KEY']}"},
                              json={"model": "jina-embeddings-v3", "input": [b["document"] for b in batch], "task": "retrieval.passage"}, timeout=90)
            if r.status_code == 429:
                time.sleep(60 * (a + 1)); continue
            r.raise_for_status(); break
        d = r.json(); tokens += d.get("usage", {}).get("total_tokens", 0)
        pts = [PointStruct(id=str(uuid.uuid5(uuid.NAMESPACE_URL, "amiin:" + b["original_id"])), vector=e["embedding"], payload=b)
               for b, e in zip(batch, d["data"])]
        c.upsert(COL, pts, wait=True)
        print(f"  {min(i + 32, len(chunks))}/{len(chunks)}")
    print(f"TERMINÉ | base : {before} → {c.get_collection(COL).points_count} points | {tokens} tokens Jina")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etape", choices=["collect", "build", "ingest"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"collect": collect, "build": build}.get(a.etape, lambda: ingest(a.dry_run))()
