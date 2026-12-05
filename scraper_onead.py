# -*- coding: utf-8 -*-
"""
scraper_onead.py — lot « Office National de l'Eau et de l'Assainissement de Djibouti (ONEAD) » de la base Amiin
(réécrit le 01/12/2026 ; ancien script archivé dans data_onead/scraper_onead_ancien.py).

Sources
  - nouveau site onead.dj (Next.js, mis en ligne en 2026) : seules les pages institutionnelles sont reprises
    (à propos, gouvernance, projets, marchés). Le site contient encore des données de démonstration (factures,
    réclamations, coupures fictives, documents « bientôt disponibles ») qui ne sont pas indexées ;
  - ancien site WordPress onead.dj (démarches, chiffres clés, projets, contacts) : dernière capture sur
    web.archive.org (data_onead/raw/wb/) ;
  - PDF publiés par l'ONEAD (./onead/ et data_onead/raw/wb/) ;
  - Journal officiel (journalofficiel.dj) : loi de création, statuts, organisation, cahier des charges, tarifs,
    Code de l'eau et ses décrets, financements ; l'arrêté tarifaire 2014-738, dont les tableaux sont illisibles
    en ligne, est repris de sa transcription vérifiée sur le scan publié par l'ONEAD (data_onead/textes/) ;
  - fiches pratiques rédigées (data_onead/fiches/*.md).
  Les actualités du nouveau site sont mises à part (data_onead/actualites.jsonl), non indexées.

Étapes
  python scraper_onead.py collect          # -> data_onead/collect.json
  python scraper_onead.py build            # -> data_onead/chunks.jsonl + rapport.md
  python scraper_onead.py ingest [--dry-run]
"""
from __future__ import annotations

import argparse, json, re, sys, time
from collections import Counter
from pathlib import Path

import fitz
from bs4 import BeautifulSoup

import kb_schema as S
from scraper_gouvernement import fr, group_articles, jo_text, split_articles, words
from scraper_cnss import decouper, lire_md
from scraper_edd import reflow, texte_doc, cle

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent
PDF_DIR = ROOT / "onead"
DATA = ROOT / "data_onead"
RAW = DATA / "raw"
COLLECT = DATA / "collect.json"
CHUNKS = DATA / "chunks.jsonl"
REPORT = DATA / "rapport.md"
ACTUS = DATA / "actualites.jsonl"
TODAY = S.today()
TODAY_FR = fr(TODAY)
SITE = "https://onead.dj"
SOURCE = "onead.dj"

THEMES = {   # theme -> category (kb_schema)
    "onead_clientele": "energie",        # branchement, abonnement, résiliation, facture, paiement, dépannage, contacts
    "onead_tarifs": "energie",           # prix de l'eau et de l'assainissement, frais, pénalités
    "onead_entreprise": "energie",       # présentation, statuts, organisation, chiffres clés
    "onead_projets": "energie",          # projets eau potable et assainissement
    "onead_reglementation": "energie",   # Code de l'eau, décrets, cahier des charges
    "onead_marches": "energie",          # avis d'appels d'offres publiés par l'ONEAD
}

# ── nouveau site : url -> (titre, thème, début, fin) ; le texte gardé va du marqueur début au marqueur fin (exclu)
NOUVEAU = {
    "/fr/a-propos": ("Présentation, mot du directeur général, directions et missions", "onead_entreprise", "Notre histoire", None),
    "/fr/gouvernance": ("Gouvernance : statut, cadre légal, conseil d'administration et organigramme", "onead_entreprise", "Statut & cadre légal", None),
    "/fr/projets": ("Projets structurants en cours et réalisés", "onead_projets", "Projets en cours & réalisés", None),
    "/fr/marches-publics": ("Marchés publics : comment répondre aux appels d'offres de l'ONEAD", "onead_marches", "Cadre & transparence", None),
}
NOUVEAU_ECARTEES = {
    "/fr": "accueil : chiffres animés à 0, actualités ; contacts et éco-gestes repris dans les fiches",
    "/fr/services": "repris dans la fiche contacts et paiement",
    "/fr/faq": "trois questions, reprises dans les fiches",
    "/fr/contact": "repris dans la fiche contacts",
    "/fr/info-reseau": "coupures de démonstration (juin 2026) ; seul le numéro d'urgence est repris",
    "/fr/publications": "documents « bientôt disponibles »",
    "/fr/medias": "légendes de photos",
    "/fr/actualites": "actualités : mises à part dans data_onead/actualites.jsonl",
    "/fr/accessibilite": "mentions techniques", "/fr/mentions-legales": "mentions techniques", "/fr/confidentialite": "mentions techniques",
}
# phrase interne publiée par erreur sur le nouveau site (éco-gestes)
FUITE = re.compile(r"\"?\s*NE PAS NOUS CONTACTER C'EST CHEZ LE CLIENT LA FUITE NOUS NE SOMMES PAS RESPONSABLES", re.I)

# ── ancien site (captures web.archive.org) : chemin -> (titre, thème)
#   quand une page existe en deux versions (www.onead.dj avant 2026, onead.dj en 2026), la plus récente est gardée
PAGES = {
    # démarches et vie de l'abonné
    "/branchement-neuf/": ("Branchement neuf : pièces à fournir, délai, coût", "onead_clientele"),
    "/labonnement/": ("Abonnement : pièces à fournir et coût", "onead_clientele"),
    "/resiliation/": ("Résiliation du contrat d'eau, défaut d'abonnement, facture de régularisation", "onead_clientele"),
    "/facturation/": ("Facturation : catégories de tarifs et pénalités", "onead_clientele"),
    "/abonnes-paires-impaires/": ("Factures des mois pairs et impairs selon les quartiers", "onead_clientele"),
    "/foire-aux-questions/": ("Foire aux questions : facturation, minimum facturé, pression, factures excessives", "onead_clientele"),
    "/installation-du-supresseur/": ("Surpresseur branché sur le réseau : interdiction et pénalité", "onead_clientele"),
    "/les-bonnes-gestes/": ("Les bons gestes : fuites, accès au compteur, conservation de l'eau", "onead_clientele"),
    "/contrat-de-vente-deau/": ("Contrat de vente d'eau (camions-citernes) : pièces à fournir", "onead_clientele"),
    "/nous-contacter/": ("Nous contacter : standard, dépannage, téléphones des agences", "onead_clientele"),
    "/standard-du-depannage/": ("Standard du dépannage : numéros", "onead_clientele"),
    "/vacuvide/": ("Assainissement sous vide (Vacuvide) : fonctionnement et rejets interdits", "onead_clientele"),
    # l'office
    "/lhistoire-du-service-public-de-leau/": ("Historique du service public de l'eau à Djibouti", "onead_entreprise"),
    "/le-mot-du-directeur-generale/": ("Le mot du directeur général (2025)", "onead_entreprise"),
    "/mission-commerciale/": ("Missions de la direction commerciale et agences", "onead_entreprise"),
    "/chiffres-cles-eau/": ("Chiffres clés de l'eau (2022)", "onead_entreprise"),
    "/chiffres-cles-assainissement/": ("Chiffres clés de l'assainissement", "onead_entreprise"),
    "/chiffres-cles-commercial/": ("Chiffres clés commerciaux : agences et abonnés (2022)", "onead_entreprise"),
    "/activites/": ("Activités d'assainissement : réseaux, stations, exploitation", "onead_entreprise"),
    "/station-depuration-de-douda/": ("Station d'épuration de Douda : capacité, traitement, qualité de l'eau traitée", "onead_entreprise"),
    "/usine-de-dessalement-2/": ("Usine de dessalement de Doraleh", "onead_projets"),
    "/mini-stepstationt-depuration-des-eaux-usees-capacite-10-000-eauivalent-habitant-eh/": ("Mini-station d'épuration SBR (10 000 équivalents-habitants)", "onead_projets"),
    # projets
    "/projet-dappui-strategique-a-lonead-et-contrat-de-performance-cdj-1103-dit-projet-prospero/": ("Projet PROSPERO : appui stratégique et contrat de performance (AFD/UE)", "onead_projets"),
    "/projet-prospero/": ("Projet PERRAD : extension et réhabilitation du réseau d'assainissement (quartiers 5, 6, 7, 7 bis, Cité Stade) et STEP de Douda phase 2", "onead_projets"),
    "/programme-dextension-et-de-rehabilitation-du-reseau-dassainissement-de-djibouti-perrad-des-quartiers-7-7-bis-cite-state-q5-et-q6/": ("Programme PERRAD : maîtrise d'œuvre (AFD, 20,2 millions d'euros)", "onead_projets"),
    "/projet-fades-phase-iii-2/": ("Projet FADES phase III : réhabilitation et extension du réseau d'eau potable de Djibouti-ville", "onead_projets"),
    "/projet-aep-fades2/": ("Projet FADES phase 2 : réhabilitation et extension du réseau d'eau potable (spécificités)", "onead_projets"),
    "/rehabilitation-et-dextension-du-systeme-dalimentation-eau-potable-de-la-ville-de-djibouti-phase-2/": ("Projets FADES 1 et 2 : réalisations 2011-2017", "onead_projets"),
    "/projet-peper/": ("Projet PEPER 2 : doublement de l'usine de dessalement, parc solaire, STEP de Doraleh (BEI)", "onead_projets"),
    "/adduction-transfrontaliere-deau-potable-ethiopie-djibouti/": ("Adduction d'eau potable Éthiopie–Djibouti : réalisations", "onead_projets"),
    "/projet-transfrontalier-dapprovisionnement-deau-potable-ethiopie-djibouti/": ("Adduction d'eau potable Éthiopie–Djibouti : spécificités techniques", "onead_projets"),
    "/paeparc/": ("Projet PAEPARC : eau potable et assainissement à Tadjourah, Arta, Ali-Sabieh et en milieu rural", "onead_projets"),
    "/pin/": ("Projet PIN : réhabilitation des conduites d'adduction de Djibouti-ville (2015-2018)", "onead_projets"),
    "/projet-pin-travaux-damelioration-de-la-distribution-et-du-rendement-de-reseau-potable-de-la-ville-de-djibouti/": ("Projet PIN : spécificités techniques", "onead_projets"),
    "/projet-step-de-balbala-30-000-eh/": ("Station d'épuration de Balbala (30 000 équivalents-habitants)", "onead_projets"),
    "/projet-de-realisation-dun-collecteur-eaux-usees-balbala-sud/": ("Collecteur d'eaux usées de Balbala Sud", "onead_projets"),
    "/projet-step-douda/": ("Programme d'assainissement liquide de Djibouti-ville : STEP de Douda (UE, 2015)", "onead_projets"),
    "/projet-alb/": ("Projet d'assainissement liquide de Balbala (UE/AFD, 2019)", "onead_projets"),
    "/projet-assainissement/": ("Projet d'assainissement de la ville de Djibouti (BAD, achevé en 2013)", "onead_projets"),
    "/projet-share-amelioration-de-lacces-a-leau-potable-en-milieu-periurbaine-a-djibouti-et-dans-les-chefs-lieux-de-regions-et-etude-preparatoire-a-une-intervention-en-mil/": ("Projet SHARE : accès à l'eau potable en zone périurbaine et chefs-lieux de régions (UE)", "onead_projets"),
    # avis
    "/appel-doffres/": ("Avis de préqualification PERRAD : travaux d'assainissement des quartiers 5, 6, 7, 7 bis et Cité Stade (2022)", "onead_marches"),
    "/avis-a-manifestation-interet-prospero/": ("Avis à manifestation d'intérêt PROSPERO : recrutement d'un assistant-exploitant", "onead_marches"),
}
PAGES_ECARTEES = {
    "/abonnement/": "version d'avril 2026 de /labonnement/", "/abonnes-pairs-impaires/": "doublon",
    "/emission-de-la-facture-deau/": "flash info de 2014, même contenu que les factures paires et impaires",
    "/factures-de-lemission-10/": "avis daté (factures de mars-avril 2020)", "/faq/": "liste de liens",
    "/contact/": "version d'avril 2026 de /nous-contacter/", "/le-mot-du-directeur-general/": "mot de 2023, remplacé par celui de 2025",
    "/la-direction-exploitation-technique-de-leau/": "repris par la page « À propos » du nouveau site",
    "/la-direction-exploitation-technique-de-lassainissement-liquide/": "idem", "/mission/": "idem",
    "/la-direction-des-etudes-et-projets-a-pour-missions/": "idem", "/mission-co/": "idem",
    "/chiffres-cles-assinissement/": "version antérieure", "/chiffres-cles-eau/180/": "doublon", "/station-depuration-de-douda/179/": "doublon",
    "/projet-perrad-ii/": "version antérieure de la page PERRAD", "/projet-ial/": "version d'avril 2026 de /projet-step-douda/",
    "/projet-fades-phase-iii/": "version antérieure", "/projet-de-rehabilitation-et-dextension-du-systeme-dalimentation-en-eau-potable-de-la-ville-de-djibouti/": "version antérieure (2017)",
    "/projet-de-rehabilitation-et-dextension-du-systeme-dalimentation-en-eau-potable-de-la-ville-de-djibouti-fades-phase-iii/": "version antérieure (2023)",
    "/projet-de-construction-dune-station-depuration-de-la-step-de-balbala-30-000-eh/": "version antérieure",
    "/projet-paeparc-projet-dapprovisionnement-en-eau-potable-et-dassainissement-en-milieu-rural-et-des-centres-secondaires-de-tadjourah-darta-et-dali/": "version antérieure",
    "/ami-pre-qualification-perrad/": "addendum du même avis (date limite reportée au 15 mars 2022)",
    "/40-2/": "organigramme en image", "/organigramme-2/": "organigramme en image", "/tarification-2014-de-lonead/": "grille en image (transcrite depuis l'arrêté)",
    "/appel-a-manifestation-dinteret/": "page vide", "/projets-acheves/": "page vide",
}

# ── PDF : fichier -> (sections, titre, thème, url) ; sections = "tout" ou [(libellé, p_début, p_fin)] ou "ignore:raison"
UP = "https://onead.dj/wp-content/uploads"
DOCS = {
    "branchement-neuf.pdf": ("tout", "ONEAD : documents à fournir pour un branchement neuf d'eau (quartiers résidentiels ou non, décès, vente)", "onead_clientele", f"{UP}/2024/11/branchement-neuf.pdf"),
    "contrat-de-vente.pdf": ("tout", "ONEAD : documents à fournir pour un contrat de vente d'eau (camion-citerne)", "onead_clientele", f"{UP}/2024/11/contrat-de-vente.pdf"),
    "Pieces-a-fournir-par-le-SPCVD11.pdf": ("tout", "ONEAD : documents à fournir pour une convention d'utilisation des sites de dépotage des matières de vidange (camions vidangeurs)", "onead_clientele", f"{UP}/2024/11/Pieces-a-fournir-par-le-SPCVD11.pdf"),
    "RESUME-PROJET-PROSPERO-1.pdf": ("tout", "Projet PROSPERO : résumé (partenariat ONEAD–Veolia/Seureca, plan de transformation, objectifs)", "onead_projets", f"{UP}/2025/05/RESUME-PROJET-PROSPERO-1.pdf"),
    "raw/wb/wp_content_uploads_2022_05_formulaire_espace_client_pdf.pdf": ("tout", "ONEAD : formulaire de création d'accès à l'espace client en ligne (particulier, société ou gros consommateur)", "onead_clientele", "https://www.onead.dj/wp-content/uploads/2022/05/FORMULAIRE-ESPACE-CLIENT.pdf"),
    "Tarification-onead2015.pdf": ("ignore:scan de l'arrêté 2014-738, transcrit et indexé comme texte du Journal officiel", "", "", ""),
    "raw/wb/wp_content_uploads_2024_08_igad_pdf.pdf": ("ignore:lettre de remerciement de la délégation de l'UE (visite de l'usine de dessalement, juillet 2024)", "", "", ""),
}

# ── Journal officiel : id -> thème
#   non retenus : budgets et comptes annuels (une cinquantaine), arrêtés tarifaires abrogés (91-0660, 2007-0649),
#   anciens conseils d'administration (2008, 2013), comité Eau-Hygiène-Assainissement de 1988
JO: dict[int, str] = {
    # ONEAD : création, statuts, organisation, conseil d'administration en fonction
    58871: "onead_entreprise", 59730: "onead_entreprise", 59745: "onead_entreprise", 105194: "onead_entreprise",
    # tarifs en vigueur
    61928: "onead_tarifs",
    # cahier des charges du service, Code de l'eau et textes d'application, Fonds national de l'eau, protection de la nappe
    59878: "onead_reglementation", 60951: "onead_reglementation", 60062: "onead_reglementation", 60063: "onead_reglementation",
    60485: "onead_reglementation", 61975: "onead_reglementation",
    # financements de projets ratifiés par loi
    61780: "onead_projets", 61915: "onead_projets", 62567: "onead_projets", 63360: "onead_projets",
}
TRANSCRIPTIONS = {61928: DATA / "textes" / "jo61928.txt"}   # tableaux illisibles en ligne
NOTE_JO = {   # id -> phrase ajoutée à l'en-tête
    60951: "Le Journal officiel en ligne ne publie que les articles 1 et 2 du Code de l'eau ; ses décrets d'application (rejets, "
           "déclaration et autorisation des prélèvements, périmètres de protection des captages) sont indexés séparément.",
    61928: "Arrêté tarifaire en vigueur de l'ONEAD (dernier publié au Journal officiel au 1er décembre 2026). Tableaux transcrits "
           "d'après le texte publié par l'ONEAD (« Tarification ONEAD 2015 »).",
    59878: "Le Journal officiel publie le cahier des charges de l'ONEAD ; les deux règlements de service annexés (distribution d'eau, "
           "assainissement liquide) n'y figurent pas.",
    105194: "Composition du conseil d'administration de l'ONEAD nommé en août 2024.",
}


def texte_html(raw: bytes) -> tuple[str, list[str]]:
    s = BeautifulSoup(raw, "html.parser")
    titre = s.title.get_text(" ", strip=True) if s.title else ""
    for t in s(["script", "style", "noscript", "nav", "header", "footer", "form", "aside"]):
        t.decompose()
    for t in s.select(".sidebar, #sidebar, .widget, .menu, .navbar, .breadcrumb, .comments-area, #comments, .post-navigation, .nav-links"):
        t.decompose()
    m = s.select_one("article") or s.select_one(".entry-content") or s.select_one("#content") or s.select_one("main") or s.body or s
    for t in m.find_all(["strong", "b", "em", "span", "a", "i", "u", "font", "sup", "sub", "small", "mark"]):
        t.unwrap()
    for t in m.find_all("br"):
        t.replace_with("\n")
    s2 = BeautifulSoup(str(m), "html.parser")
    lignes = [re.sub(r"\s+", " ", l).strip() for l in s2.get_text("\n").split("\n")]
    return titre, [l for l in lignes if l]


def pdf_pages(p: Path) -> list[str]:
    return [pg.get_text() for pg in fitz.open(p)]


def chemin_pdf(f: str) -> Path:
    return DATA / f if f.startswith("raw/") else PDF_DIR / f


def collect():
    DATA.mkdir(exist_ok=True)
    old = json.loads(COLLECT.read_text(encoding="utf-8")) if COLLECT.exists() else {}
    col = {"nouveau": {}, "pages": {}, "docs": {}, "jo": old.get("jo", {}), "date": TODAY}
    # nouveau site (textes visibles relevés le 01/12/2026 dans raw/pages.json)
    vis = json.loads((RAW / "pages.json").read_text(encoding="utf-8"))
    for k, (titre, theme, debut, fin) in NOUVEAU.items():
        t = vis[SITE + k]["texte"]
        i = t.find(debut) if debut else 0
        j = t.find(fin, i) if fin else -1
        t = t[i:j] if j > 0 else t[i:]
        col["nouveau"][k] = {"texte": FUITE.sub("", t)}
        print(f"  {words(t):5} mots  nouveau site {k}")
    # actualités du nouveau site, mises à part
    actus = []
    for u, v in vis.items():
        if "/actualites/" in u:
            actus.append({"url": u, "texte": v["texte"], "releve_le": TODAY,
                          "note": "actualité du nouveau site onead.dj (non indexée ; dates et contenus à vérifier, le site contient des données de démonstration)"})
    ACTUS.write_text("\n".join(json.dumps(a, ensure_ascii=False) for a in actus), encoding="utf-8")
    print(f"  {len(actus)} actualités -> {ACTUS.name}")
    # ancien site
    idx = json.loads((RAW / "wb_index.json").read_text(encoding="utf-8"))
    brutes = {k: texte_html((RAW / "wb" / v["file"]).read_bytes()) for k, v in idx.items() if v["file"].endswith(".html")}
    freq = Counter(l for _, ls in brutes.values() for l in set(ls))
    bruit = {l for l, n in freq.items() if n >= max(4, 0.2 * len(brutes))}
    for k in PAGES:
        titre, ls = brutes[k]
        texte = "\n".join(l for l in ls if l not in bruit and not re.fullmatch(
            r"(SAVOIR PLUS|Lire la suite|ONEAD admin|About Author|-|Category : .*|vue aérienne de .*|Agent électromécanicien|Agent laboratoire|\.)", l))
        texte = re.split(r"\n(?:Share on Google Plus|Copyright ©|Abonnez-vous)", texte)[0]   # pied de page de l'ancien thème
        col["pages"][k] = {"titre": titre, "texte": texte, "capture": idx[k]["ts"][:8], "url": idx[k]["orig"]}
        print(f"  {words(texte):5} mots  {k}")
    # PDF
    for f, (sec, *_r) in DOCS.items():
        if isinstance(sec, str) and sec.startswith("ignore"):
            continue
        col["docs"][f] = {"pages": pdf_pages(chemin_pdf(f))}
        print(f"  {len(col['docs'][f]['pages']):4} p.  {f}")
    # Journal officiel
    for tid in JO:
        if str(tid) in col["jo"]:
            continue
        for a in range(5):
            try:
                col["jo"][str(tid)] = jo_text(tid); break
            except Exception as ex:
                if a == 4:
                    print(f"  ! JO {tid} : {ex}")
                time.sleep(5 * (a + 1))
    print(f"  JO : {sum(1 for t in JO if str(t) in col['jo'])}/{len(JO)} textes")
    COLLECT.write_text(json.dumps(col, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"→ {COLLECT}")


# ══════════════════════════════════════════════════════════════════════════════════════════
# 2. BUILD
# ══════════════════════════════════════════════════════════════════════════════════════════
def chunk(kind, key, i, document, *, theme, title, source, type_, url=None) -> dict:
    p = {"document": document.strip(), "title": title, "source": source, "type": type_, "category": THEMES[theme],
         "original_id": f"onead:{kind}:{key}:{i}", "theme": theme, "url": url, "chunk_index": i}
    return S.normalize_payload(p, date=TODAY)


def recoller(t: str) -> str:
    """Pages HTML : recolle une ligne qui commence par une minuscule ou qui suit une ligne terminée par un mot-outil."""
    out = []
    for l in t.split("\n"):
        if out and (l[:1].islower() or re.search(r"(\b(de|du|des|la|le|les|à|au|aux|et|en|pour|par|sur|un|une|l'|d'|l’|d’)|[,’'])$", out[-1])):
            out[-1] += " " + l
        else:
            out.append(l)
    return "\n".join(out)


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
            if "journalofficiel" in (p.payload.get("url") or "") and not (p.payload.get("theme") or "").startswith("onead_"):
                urls.add(p.payload["url"])
        if off is None:
            break
    cache.write_text(json.dumps(sorted(urls), ensure_ascii=False), encoding="utf-8")
    return urls


def titre_court(titre: str, n: int = 85) -> str:
    return re.sub(r"\s+\S*$", "", titre[:n]) + "…" if len(titre) > n else titre


def build():
    col = json.loads(COLLECT.read_text(encoding="utf-8"))
    out, stats, notes = [], Counter(), []

    # 1. nouveau site
    for k, (titre, theme, _d, _f) in NOUVEAU.items():
        head = f"Office National de l'Eau et de l'Assainissement de Djibouti (ONEAD) — {titre}\nPage du site officiel onead.dj, relevée le {TODAY_FR}."
        parts = decouper(col["nouveau"][k]["texte"])
        for i, part in enumerate(parts):
            out.append(chunk("site", cle(k), i, f"{head}\n\n{part}", theme=theme, type_="page_web", source=SOURCE, url=SITE + k,
                             title=f"ONEAD | {titre}" + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
            stats["page (nouveau site)"] += 1

    # 2. ancien site
    for k, (titre, theme) in PAGES.items():
        p = col["pages"][k]
        if words(p["texte"]) < 25:
            notes.append(f"page trop courte, ignorée : {k}"); continue
        d = p["capture"]
        if theme == "onead_marches":
            origine = f"Avis publié par l'ONEAD sur l'ancien site onead.dj (capture web.archive.org du {fr(d[:4] + '-' + d[4:6] + '-' + d[6:])}) : la procédure est close, l'avis est conservé pour mémoire."
        else:
            origine = (f"Page de l'ancien site officiel onead.dj, dans sa version archivée le {fr(d[:4] + '-' + d[4:6] + '-' + d[6:])} (web.archive.org) ; "
                       f"le site a été remplacé en 2026 et cette page n'y figure plus.")
        parts = decouper(recoller(p["texte"]))
        for i, part in enumerate(parts):
            out.append(chunk("page", cle(k), i, f"ONEAD — {titre}\n{origine}\n\n{part}", theme=theme, type_="page_web", source=SOURCE,
                             url=p["url"], title=f"ONEAD | {titre}" + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
            stats["page (ancien site)"] += 1

    # 3. PDF
    for f, (sec, titre, theme, url) in DOCS.items():
        if isinstance(sec, str) and sec.startswith("ignore"):
            continue
        pages = col["docs"][f]["pages"]
        sections = [("", 1, len(pages))] if sec == "tout" else sec
        nom = Path(f).name
        for lib, a, b in sections:
            t = texte_doc(pages, a, b)
            if words(t) < 20:
                notes.append(f"section vide : {nom} {lib} p.{a}-{b}"); continue
            origine = "Document publié par l'ONEAD sur onead.dj" + (f" — extrait : {lib.lower()} (pages {a} à {b} sur {len(pages)})." if lib else ".")
            parts = decouper(t, cible=380, max_=480)
            for i, part in enumerate(parts):
                out.append(chunk("doc", cle(Path(nom).stem) + (f"-{cle(lib)}" if lib else ""), i, f"{titre}\n{origine}\n\n{part}",
                                 theme=theme, type_="document_pdf", source=SOURCE, url=url,
                                 title=titre_court(titre) + (f" — {lib}" if lib else "") + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
                stats["document"] += 1

    # 4. fiches rédigées
    for fp in sorted((DATA / "fiches").glob("*.md")):
        meta, body = lire_md(fp)
        parts = decouper(body, cible=400, max_=500)
        for i, part in enumerate(parts):
            doc = f"{meta['titre']}\n\n{part}" if i == 0 else f"{meta['titre']} (suite)\n\n{part}"
            out.append(chunk("fiche", fp.stem, i, doc, theme=meta["theme"], type_="fiche_pratique", source=meta.get("source", SOURCE),
                             url=meta.get("url"), title=meta["titre"][:120] + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
            stats["fiche"] += 1

    # 5. Journal officiel (sauf textes déjà indexés par un autre lot)
    en_base = urls_jo_en_base()
    for tid, theme in JO.items():
        t = col["jo"].get(str(tid))
        if not t:
            notes.append(f"JO {tid} absent de la collecte"); continue
        if t["link"] in en_base:
            notes.append(f"JO déjà en base (autre lot) : {t['titre'][:100]}"); continue
        texte = TRANSCRIPTIONS[tid].read_text(encoding="utf-8") if tid in TRANSCRIPTIONS else t["texte"]
        if words(texte) < 30:
            notes.append(f"JO sans texte en ligne : {t['titre'][:100]}"); continue
        head = f"{t['titre'].strip()} (Journal officiel de la République de Djibouti, publié le {fr(t['date'])})"
        if tid in NOTE_JO:
            head += "\n" + NOTE_JO[tid]
        texte = re.sub(r"(?m)^Art\.\s*(\d+\s*(?:er|bis|ter)?)\s*[:.]?\s*[‑\-–]?\s*", r"Article \1 : ", texte)
        texte = re.sub(r"(?m)^(Article\s+\d+\s*(?:er|bis|ter)?)\s*\n\s*[:.]\s*", r"\1 : ", texte)
        texte = re.sub(r"(?m)^(Article\s+(?:\d+|premier)\s*(?:er)?)\s*:?\s*\n", r"\1 : ", texte)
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
                      title=f"{t['titre'].strip()[:110]}{ref}")
            p.update({"loi": t["titre"].strip(), "contexte": ctx, "article_debut": a0, "article_fin": a1})
            out.append(S.normalize_payload(p, date=TODAY))
            stats["jo"] += 1

    ids = Counter(c["original_id"] for c in out)
    dup = [k for k, v in ids.items() if v > 1]
    if dup:
        sys.exit(f"original_id en double : {dup[:5]}")
    CHUNKS.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in out), encoding="utf-8")
    th = Counter(c["theme"] for c in out)
    rep = [f"# Lot ONEAD (eau et assainissement) — {TODAY}", "",
           f"**{len(out)} fiches** : " + ", ".join(f"{k} {v}" for k, v in stats.most_common()), "",
           "| Thème | Fiches |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in th.most_common()]
    rep += ["", "## Points d'attention"] + ([f"- {n}" for n in notes] or ["- aucun"])
    rep += ["", "## Documents non indexés"] + [f"- {k} : {v[0][7:]}" for k, v in DOCS.items() if isinstance(v[0], str) and v[0].startswith("ignore")]
    rep += ["", "## Pages écartées (ancien site)"] + [f"- {k} : {v}" for k, v in PAGES_ECARTEES.items()]
    rep += ["", "## Pages écartées (nouveau site)"] + [f"- {k} : {v}" for k, v in NOUVEAU_ECARTEES.items()]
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
        "lot précédent (thèmes onead_*)": Filter(must=[FieldCondition(key="theme", match=MatchAny(any=list(THEMES)))]),
        "anciennes fiches onead.dj": Filter(must=[FieldCondition(key="source", match=MatchValue(value=SOURCE))]),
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
