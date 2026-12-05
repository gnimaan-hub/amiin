# -*- coding: utf-8 -*-
"""
scraper_edd.py — lot « Électricité de Djibouti (EDD) » de la base Amiin (réécrit le 01/12/2026 ;
ancien script archivé dans data_edd/scraper_edd_ancien.py).

Sources
  - site edd.dj : il coupe la connexion TLS dès qu'une page complète est demandée (01/12/2026) ;
    les pages sont reprises de leur dernière capture sur web.archive.org (data_edd/raw/wb/) ;
  - PDF publiés par EDD (./edd/, téléchargés le 17/09/2026, + data_edd/raw/extra/) : documents clients
    et communiqués en entier ; pour les gros rapports de projets (études d'impact, plans de réinstallation…),
    seuls le résumé exécutif en français et le mécanisme de gestion des plaintes sont indexés ;
  - Journal officiel (journalofficiel.dj) : tarifs, conditions d'abonnement, statuts d'EDD, lois du secteur ;
  - fiches pratiques rédigées (data_edd/fiches/*.md).

Étapes
  python scraper_edd.py collect          # pages archivées + PDF + JO -> data_edd/collect.json
  python scraper_edd.py build            # -> data_edd/chunks.jsonl + rapport.md
  python scraper_edd.py ingest [--dry-run]
"""
from __future__ import annotations

import argparse, json, re, sys, time
from collections import Counter
from pathlib import Path
from urllib.parse import quote

import fitz
from bs4 import BeautifulSoup

import kb_schema as S
from scraper_gouvernement import fr, group_articles, jo_text, split_articles, words
from scraper_cnss import decouper, lire_md

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent
PDF_DIR = ROOT / "edd"
DATA = ROOT / "data_edd"
RAW = DATA / "raw"
COLLECT = DATA / "collect.json"
CHUNKS = DATA / "chunks.jsonl"
REPORT = DATA / "rapport.md"
TODAY = S.today()
TODAY_FR = fr(TODAY)
EDD = "https://www.edd.dj"
SOURCE = "edd.dj"

THEMES = {   # theme -> category (kb_schema)
    "edd_clientele": "energie",        # branchement, abonnement, compteur, facture, paiement, dépannage, contacts
    "edd_tarifs": "energie",           # grille tarifaire et arrêtés tarifaires
    "edd_entreprise": "energie",       # présentation d'EDD, statuts, chiffres
    "edd_projets": "energie",          # projets (interconnexion, Nagad, géothermie, solaire, PED…)
    "edd_reglementation": "energie",   # lois et décrets du secteur de l'électricité
    "edd_marches": "energie",          # avis d'appels d'offres et de recrutement publiés par EDD
}

# ── pages archivées (clé = chemin sur edd.dj) ─────────────────────────────────────────────────────────
PAGES = {
    "/": ("Accueil : services en ligne, dépannage 24h/24", "edd_clientele"),
    "/edd.html": ("Présentation d'EDD, chiffres clés et projets", "edd_entreprise"),
    "/contact.html": ("Contacts : direction générale, agences des régions, dépannage", "edd_clientele"),
    "/e-banking.html": ("E-Banking : payer sa facture par sa banque", "edd_clientele"),
    "/particulier/residentiel/": ("Particuliers : je déménage, je construis", "edd_clientele"),
    "/particulier/residentiel/branchement-neuf.html": ("Particuliers : branchement neuf", "edd_clientele"),
    "/particulier/residentiel/abonnement_contrat.html": ("Particuliers : souscrire un abonnement (j'emménage)", "edd_clientele"),
    "/particulier/residentiel/resiliation_contrat.html": ("Particuliers : résilier son contrat (je déménage)", "edd_clientele"),
    "/particulier/residentiel/comprendre_ma_facture.html": ("Comment lire ma facture d'électricité", "edd_clientele"),
    "/particulier/compteur/": ("Mon compteur d'électricité", "edd_clientele"),
    "/particulier/compteur/installer-deplacer-compteur.html": ("Installer ou déplacer son compteur", "edd_clientele"),
    "/particulier/compteur/modifier-puissance-electrique.html": ("Modifier la puissance de son compteur", "edd_clientele"),
    "/particulier/compteur/compteur-cx1000-6s.html": ("Le compteur communicant", "edd_clientele"),
    "/particulier/factures-et-documents/": ("Factures et documents en ligne (espace client)", "edd_clientele"),
    "/professionnel/industriel/": ("Professionnels et entreprises : démarches", "edd_clientele"),
    "/professionnel/industriel/abonnement_contrat.html": ("Professionnels : souscrire ou rouvrir un abonnement", "edd_clientele"),
    "/professionnel/industriel/caisse-entreprises.html": ("Guichet et caisse « Entreprises »", "edd_clientele"),
}
PAGES_ECARTEES = {
    "/index.html": "doublon de l'accueil",
    "/engagement.html": "ancienne page d'accueil (2019), contenu repris par les communiqués",
    "/appels-doffres.html": "« aucun appel d'offres pour le moment » (capture 2024)",
    "/medias.html": "lien vers la chaîne YouTube",
    "/e-services/": "formulaire en ligne (service.edd.dj)",
    "/clientele/clientele.html": "gabarit vide (2016)", "/presentation/presentation.html": "gabarit vide (2016)",
    "/projets/projets.html": "gabarit vide (2016)",
    "/professionnel/industriel/branchement-neuf.html": "identique à la page particuliers",
    "/professionnel/industriel/resiliation_contrat.html": "identique à la page particuliers",
    "/professionnel/compteur/": "identique à la page particuliers",
    "/professionnel/compteur/compteur-cx1000-6s.html": "identique à la page particuliers",
    "/professionnel/compteur/installer-deplacer-compteur.html": "identique à la page particuliers",
    "/professionnel/compteur/modifier-puissance-electrique.html": "identique à la page particuliers",
    "/professionnel/factures-et-documents/": "identique à la page particuliers",
}

# ── PDF : fichier -> (sections, titre, thème, dossier public) ; sections = "tout" ou [(libellé, p_début, p_fin)]
UP, IL2, PDF, AO = "assets/upload-docs", "assets/interconnexionLigne2", "assets/pdf", "appels-doffres"
DOCS = {
    # documents clients et communiqués
    "asc.pdf": ("tout", "EDD : paiement différé de l'avance sur consommation (ASC) pour les investisseurs industriels (communiqué du 25/05/2017)", "edd_clientele", UP),
    "assurance.pdf": ("tout", "EDD : tension du courant distribué et indemnisation des appareils endommagés par une surtension (communiqué du 25/05/2017)", "edd_clientele", UP),
    "compteenligne.pdf": ("tout", "EDD : le compte client en ligne, suivre sa consommation et réduire sa facture (communiqué du 05/11/2017)", "edd_clientele", UP),
    "raw/extra/fraude.pdf": ("tout", "EDD : lutte contre la fraude à l'électricité, sanctions du Code pénal (communiqué du 17/08/2017)", "edd_clientele", UP),
    "contratMG.pdf": ("tout", "EDD et ENGIE : protocole d'accord pour une centrale solaire de 30 MW au Grand Bara (communiqué)", "edd_projets", UP),
    "contratgeothermique.pdf": ("tout", "EDD : contrat de forage géothermique avec Iceland Drilling Company au lac Assal (communiqué du 21/05/2017)", "edd_projets", UP),
    "projet_eolien.pdf": ("tout", "EDD : protocole d'entente avec Africa Finance Corporation pour un parc éolien de 60 MW au Goubet (communiqué du 28/11/2017)", "edd_projets", UP),
    "comprendre_ma_facture.pdf": ("ignore:même texte que la page « Comprendre ma facture »", "", "", UP),
    "tarifs.pdf": ("ignore:grille en tableau, transcrite dans la fiche tarifs_electricite_2020", "", "", UP),
    # projets : extraits des rapports
    "MAJ_EIES_Ligne_interconnexion_VF_20230803.pdf": ([("Résumé exécutif", 13, 35), ("Mécanisme de gestion des plaintes", 327, 330)],
        "Seconde ligne d'interconnexion Éthiopie–Djibouti (Galafi–Nagad, 230 kV) : étude d'impact environnemental et social mise à jour (août 2023)", "edd_projets", IL2),
    "2_EIES succincte poste de Nagad.pdf": ([("Résumé non technique", 6, 9)],
        "Poste électrique de Nagad et ses extensions : étude d'impact environnemental et social succincte", "edd_projets", IL2),
    "3_Plan_de_Gestion_de_la_Biodiversite_Ligne_interconnexion_VF_20230803.pdf": ([("Résumé exécutif", 12, 28)],
        "Seconde ligne d'interconnexion Éthiopie–Djibouti : plan de gestion de la biodiversité (août 2023)", "edd_projets", IL2),
    "4_Cadre de Reinstallation_CPR.pdf": ([("Résumé exécutif", 11, 20), ("Mécanisme de gestion des plaintes", 80, 83)],
        "Seconde ligne d'interconnexion Éthiopie–Djibouti : cadre de politique de réinstallation (indemnisation des personnes affectées)", "edd_projets", IL2),
    "5_PMPP_Jan 2022.pdf": ([("Introduction et objectifs", 4, 8)],
        "Seconde ligne d'interconnexion Éthiopie–Djibouti : plan de mobilisation des parties prenantes (janvier 2022)", "edd_projets", IL2),
    "6_PA-VBG.pdf": ([("Introduction", 6, 8), ("Mécanisme de gestion des plaintes", 62, 67)],
        "Seconde ligne d'interconnexion Éthiopie–Djibouti : plan d'action contre les violences basées sur le genre et l'exploitation sexuelle", "edd_projets", IL2),
    "7_LMP_Procedure_gestion_main_d oeuvre.pdf": ([("Besoins en main-d'œuvre", 5, 7), ("Mécanisme de gestion des plaintes des travailleurs", 33, 34),
                                                   ("Conditions de travail selon le Code du travail", 35, 37)],
        "Seconde ligne d'interconnexion Éthiopie–Djibouti : procédures de gestion de la main-d'œuvre", "edd_projets", IL2),
    "8_Rapport  evaluation de la gestion des ressources en eau.pdf": ([("Résumé exécutif", 4, 5)],
        "Seconde ligne d'interconnexion Éthiopie–Djibouti : évaluation de la gestion des ressources en eau", "edd_projets", IL2),
    "EIES poste de Nagad version finale.pdf": ([("Résumé exécutif", 11, 28)],
        "Poste de Nagad et lignes/câbles haute tension : étude d'impact environnemental et social (version finale, mars 2026)", "edd_projets", IL2),
    "EIES_du_projet_de_realisation_de_trois_cables_electrique.pdf": ([("Résumé exécutif", 10, 30)],
        "Trois câbles électriques souterrains haute tension : étude d'impact environnemental et social", "edd_projets", None),
    "P3P_poste_de_Nagad_et_Lignes_cables HT_ version finale.pdf": ([("Résumé exécutif", 9, 15), ("Mécanisme de gestion des plaintes", 63, 67)],
        "Poste de Nagad et lignes/câbles haute tension : plan de participation des parties prenantes (mai 2026)", "edd_projets", None),
    "RAP-P173763-V3.5-VersionFrancaise-14-06-2026.pdf": ([("Résumé exécutif", 11, 13), ("Mécanisme de gestion des plaintes", 82, 85)],
        "Ligne 230 kV Galafi–Nagad : plan d'action de réinstallation (PAR, juin 2026)", "edd_projets", None),
    "PGES -AF _ version finale.pdf": ("tout", "Plan de gestion environnementale et sociale du financement additionnel (projet de développement du réseau national et de la production)", "edd_projets", None),
    "DocumentEIESduPEDPhase2.pdf": ([("Résumé exécutif", 5, 8), ("Mécanisme de gestion des plaintes", 61, 63)],
        "Projet d'électrification durable (PED), phase 2 dans les régions : étude d'impact environnemental et social", "edd_projets", PDF),
    "DJ Geothermal ESIAF.pdf": ([("Résumé analytique", 10, 33)],
        "Projet d'évaluation des ressources géothermiques (lac Assal, Fialé) : étude-cadre d'impact environnemental et social", "edd_projets", PDF),
    "Contact-Projet.pdf": ("tout", "Projet d'électrification durable (PED) : contact de l'unité de gestion du projet", "edd_projets", PDF),
    "Annexes DJI ESIA 120620[1].pdf": ("ignore:annexes techniques de l'étude géothermique de 2012", "", "", PDF),
    "Appendix C_Record of Consultation Meetings.pdf": ("ignore:comptes rendus de réunions de 2012, en anglais", "", "", PDF),
    "Final Djibouti Geothermal Exploration ESMP anglais.pdf": ("ignore:version anglaise ; l'étude géothermique est indexée en français", "", "", PDF),
    # avis publiés par EDD
    "Tender_Notice_EDDDNGPGD_C1_V1b.pdf": ("tout", "Avis d'appel d'offres EDD/DNGPGD/C1/2025 : projet de développement du réseau national et de la production, composante 1", "edd_marches", AO),
    "Procurement notice- Component 2 final_Vf.pdf": ("tout", "Avis d'appel d'offres EDD/DNGPGD/C2/2026 : projet de développement du réseau national et de la production, composante 2 (postes)", "edd_marches", None),
    "Additif 1 revise Composante 1.pdf": ("tout", "Additif n° 1 à l'appel d'offres de la composante 1 (projet de développement du réseau national et de la production)", "edd_marches", None),
    "Avis d'appel d'offres construction de la ligne rev 01 12 2024_1.pdf": ("tout", "Avis d'appel d'offres : construction de la ligne 230 kV Galafi–Nagad (décembre 2024)", "edd_marches", IL2),
    "Avis d'appel d'offres construction du poste de Nagad.pdf": ("tout", "Avis d'appel d'offres : construction du poste de Nagad (seconde ligne d'interconnexion)", "edd_marches", None),
    "AVIS GENERAL DE PASSATIONS 19 02 2018_revue.pdf": ("tout", "Avis général de passation des marchés du projet d'électrification durable (19/02/2018)", "edd_marches", PDF),
    "AVIS _A_MANIFESTATION_D.pdf": ("tout", "Avis à manifestation d'intérêt : consultant local pour le manuel d'exécution (projet EDD)", "edd_marches", PDF),
    "Avis_de_Manifestation_d'Interet_Comptabe_et_Financier_06_06_2014.pdf": ("tout", "Avis à manifestation d'intérêt : comptable et financier du projet d'exploration géothermique (06/06/2014)", "edd_marches", PDF),
    "GPN_Geothermal_Power_Generation_Project_WB _7_.pdf": ("tout", "Avis général de passation des marchés : projet de production d'électricité géothermique (Banque mondiale)", "edd_marches", PDF),
    "Invitation_for_Prequalification_V1_27_04_2014-1 _1_.pdf": ("tout", "Avis de préqualification : projet de production d'électricité géothermique (27/04/2014)", "edd_marches", PDF),
    "poste de secretaire.pdf": ("tout", "Avis de recrutement EDD : secrétaire administrative bilingue français–anglais (projet)", "edd_marches", PDF),
    "poste de specialite.pdf": ("tout", "Avis de recrutement EDD : spécialiste en passation des marchés (projet)", "edd_marches", PDF),
}

# ── Journal officiel : id -> thème ───────────────────────────────────────────────────────────────────
JO = {
    # tarifs (chaîne en vigueur) et conditions de fourniture
    62244: "edd_tarifs", 62304: "edd_tarifs", 63024: "edd_tarifs", 63156: "edd_tarifs",
    # (112805 / 112806, conditions générales d'abonnement de 1975 : annexe absente du JO en ligne, non retenus)
    # EDD : statuts, cahier des charges, capital
    59310: "edd_entreprise", 81370: "edd_entreprise", 81734: "edd_entreprise", 80573: "edd_entreprise", 63964: "edd_entreprise",
    81561: "edd_entreprise", 81956: "edd_entreprise", 61842: "edd_entreprise",
    # lois et décrets du secteur
    62041: "edd_reglementation", 62882: "edd_reglementation", 62884: "edd_reglementation", 62042: "edd_reglementation",
    211326: "edd_reglementation", 61433: "edd_reglementation", 61753: "edd_reglementation", 61784: "edd_reglementation",
    63473: "edd_reglementation", 61797: "edd_reglementation", 60660: "edd_reglementation", 63086: "edd_reglementation",
    63500: "edd_reglementation", 61534: "edd_reglementation", 61737: "edd_reglementation", 63585: "edd_reglementation",
    209417: "edd_reglementation",
    # projets
    105277: "edd_projets", 204631: "edd_projets", 209442: "edd_projets", 104447: "edd_projets", 63145: "edd_projets",
    63146: "edd_projets", 63023: "edd_projets", 63396: "edd_projets", 62566: "edd_projets", 62562: "edd_projets",
}

BRUIT_PAGE = re.compile(r"^(Professionnel|Particulier|Découvrez( EDD)?|Mon espace client|Mon contrat|Aller sur|×|Identifiant|Mot de passe|"
                        r"Tapez votre mot de passe|LIRE LA FICHE\.*|Lire la fiche\.*|Modal header|One fine body…|Close|Save changes|Quitter|\||Voir la procédure|"
                        r"Faire la demande|Fiches pratiques|ENVOYER|Demander|une question|Télécharger gratuitement|Disponible sur (Android|App Store)|/|\d{1,2}|"
                        r"Électricité de Djibouti - Accueil|Mon compteur d'électricité|Consulter vos factures et vos documents en ligne|.{0,2})$", re.I)
COPYRIGHT = re.compile(r"(©\s*)?(Copyright\s+)?(SBS\.\s*)?2006\.\s*Tous droits réservés\..*?POURSUIVIS EN JUSTICE\.", re.S)


def texte_page(raw: bytes) -> tuple[str, str]:
    s = BeautifulSoup(raw, "html.parser")
    titre = s.title.get_text(" ", strip=True) if s.title else ""
    for t in s(["script", "style", "noscript", "nav", "header", "footer", "form"]):
        t.decompose()
    lignes = [re.sub(r"\s+", " ", l).strip() for l in s.get_text("\n").split("\n")]
    return titre, "\n".join(l for l in lignes if l and not BRUIT_PAGE.match(l))


def recoller(t: str) -> str:
    """Pages HTML : recolle une ligne qui commence par une minuscule, ou qui suit une ligne terminée par un mot-outil ou « EDD »."""
    out = []
    for l in t.split("\n"):
        if out and (l[:1].islower() or re.search(r"(\b(de|du|des|la|le|les|à|au|aux|et|en|pour|par|sur|un|une|l'|d'|l’|d’|EDD)|[,’'])$", out[-1])):
            out[-1] += " " + l
        else:
            out.append(l)
    return "\n".join(out)


def pdf_pages(p: Path) -> list[str]:
    return [pg.get_text() for pg in fitz.open(p)]


def collect():
    DATA.mkdir(exist_ok=True)
    old = json.loads(COLLECT.read_text(encoding="utf-8")) if COLLECT.exists() else {}
    col = {"pages": {}, "docs": {}, "jo": old.get("jo", {}), "date": TODAY}
    idx = json.loads((RAW / "wb_index.json").read_text(encoding="utf-8"))
    for k in PAGES:
        v = idx[k]
        titre, texte = texte_page((RAW / "wb" / v["file"]).read_bytes())
        col["pages"][k] = {"titre": titre, "texte": texte, "capture": v["ts"][:8], "url": v["orig"]}
        print(f"  {words(texte):5} mots  {k}")
    for f, (sec, *_rest) in DOCS.items():
        if isinstance(sec, str) and sec.startswith("ignore"):
            continue
        p = DATA / f if f.startswith("raw/") else PDF_DIR / f
        col["docs"][f] = {"pages": pdf_pages(p)}
        print(f"  {len(col['docs'][f]['pages']):4} p.  {f}")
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
         "original_id": f"edd:{kind}:{key}:{i}", "theme": theme, "url": url, "chunk_index": i}
    return S.normalize_payload(p, date=TODAY)


def cle(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60] or "accueil"


def reflow(t: str) -> str:
    """Recolle les lignes coupées des PDF : une ligne est jointe à la précédente si celle-ci ne termine pas une phrase
    et si elle ne commence pas une puce ou un intitulé numéroté."""
    out = []
    for l in t.split("\n"):
        l = l.strip()
        if not l:
            continue
        puce = re.match(r"^([-•▪➢✓\uf0b7\uf0a7\uf0d8]|\d+(\.\d+)*[.)]?\s|[a-z]\)\s|[ivx]+[.)]\s)", l)
        if out and not puce and not re.search(r"[.:;!?»]$", out[-1]) and len(out[-1]) > 25:
            out[-1] += " " + l
        else:
            out.append(l)
    t = "\n".join(out)
    return re.sub(r"(\w)- ([a-zà-ÿ])", r"\1\2", t)   # césures de fin de ligne : « com- munautés »


def texte_doc(pages: list[str], a: int, b: int) -> str:
    """Pages a..b (1-indexées), sans les en-têtes / pieds de page répétés du document."""
    freq = Counter(l.strip() for pg in pages for l in set(pg.split("\n")) if l.strip())
    seuil = max(3, 0.3 * len(pages))
    rep = {l for l, n in freq.items() if n >= seuil}
    garde = []
    for pg in pages[a - 1:b]:
        for l in pg.split("\n"):
            s = l.strip()
            if s in rep or re.fullmatch(r"(page\s*)?\d{1,3}|-\s*\d+\s*-|Official Use", s, re.I):
                continue
            garde.append(s)
    t = COPYRIGHT.sub("", "\n".join(garde))
    return reflow(t)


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
            if "journalofficiel" in (p.payload.get("url") or "") and not (p.payload.get("theme") or "").startswith("edd_"):
                urls.add(p.payload["url"])
        if off is None:
            break
    cache.write_text(json.dumps(sorted(urls), ensure_ascii=False), encoding="utf-8")
    return urls


def build():
    col = json.loads(COLLECT.read_text(encoding="utf-8"))
    out, stats, notes = [], Counter(), []

    # 1. pages archivées
    for k, (titre, theme) in PAGES.items():
        p = col["pages"][k]
        if words(p["texte"]) < 25:
            notes.append(f"page trop courte, ignorée : {k}"); continue
        head = (f"Électricité de Djibouti (EDD) — {titre}\nPage du site officiel edd.dj dans sa version archivée le {fr(p['capture'][:4] + '-' + p['capture'][4:6] + '-' + p['capture'][6:])} "
                f"(web.archive.org) ; le site ne répondait pas le {TODAY_FR}.")
        parts = decouper(recoller(p["texte"]))
        for i, part in enumerate(parts):
            out.append(chunk("page", cle(k), i, f"{head}\n\n{part}", theme=theme, type_="page_web", source=SOURCE, url=EDD + k,
                             title=f"EDD | {titre}" + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
            stats["page"] += 1

    # 2. PDF
    for f, (sec, titre, theme, dossier) in DOCS.items():
        if isinstance(sec, str) and sec.startswith("ignore"):
            continue
        pages = col["docs"][f]["pages"]
        sections = [("", 1, len(pages))] if sec == "tout" else sec
        nom = Path(f).name
        url = f"{EDD}/{dossier}/{quote(nom)}" if dossier else f"{EDD}/edd.html#projet"
        if not dossier:
            notes.append(f"adresse exacte du PDF inconnue, lien vers la page des projets : {nom}")
        for lib, a, b in sections:
            t = texte_doc(pages, a, b)
            if words(t) < 20:
                notes.append(f"section vide : {nom} {lib} p.{a}-{b}"); continue
            if theme == "edd_marches":
                origine = "Avis publié par Électricité de Djibouti sur edd.dj : vérifier la date limite, la procédure est probablement close."
            elif lib:
                origine = f"Document publié par Électricité de Djibouti sur edd.dj — extrait : {lib.lower()} (pages {a} à {b} sur {len(pages)})."
            else:
                origine = "Document publié par Électricité de Djibouti sur edd.dj."
            parts = decouper(t, cible=380, max_=480)
            for i, part in enumerate(parts):
                out.append(chunk("doc", cle(Path(nom).stem) + (f"-{cle(lib)}" if lib else ""), i, f"{titre}\n{origine}\n\n{part}",
                                 theme=theme, type_="document_pdf", source=SOURCE, url=url,
                                 title=(re.sub(r"\s+\S*$", "", titre[:85]) + ("…" if len(titre) > 85 else "") + (f" — {lib}" if lib else "")) + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
                stats["document"] += 1

    # 3. fiches rédigées
    for fp in sorted((DATA / "fiches").glob("*.md")):
        meta, body = lire_md(fp)
        parts = decouper(body, cible=400, max_=500)
        for i, part in enumerate(parts):
            doc = f"{meta['titre']}\n\n{part}" if i == 0 else f"{meta['titre']} (suite)\n\n{part}"
            out.append(chunk("fiche", fp.stem, i, doc, theme=meta["theme"], type_="fiche_pratique", source=meta.get("source", SOURCE),
                             url=meta.get("url"), title=meta["titre"][:120] + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
            stats["fiche"] += 1

    # 4. Journal officiel (sauf textes déjà indexés par un autre lot)
    en_base = urls_jo_en_base()
    for tid, theme in JO.items():
        t = col["jo"].get(str(tid))
        if not t:
            notes.append(f"JO {tid} absent de la collecte"); continue
        if t["link"] in en_base:
            notes.append(f"JO déjà en base (autre lot) : {t['titre'][:100]}"); continue
        if words(t["texte"]) < 30:
            notes.append(f"JO sans texte en ligne : {t['titre'][:100]}"); continue
        head = f"{t['titre'].strip()} (Journal officiel de la République de Djibouti, publié le {fr(t['date'])})"
        texte = re.sub(r"(?m)^Art\.\s*(\d+\s*(?:er|bis|ter)?)\s*[:.]?\s*[‑\-–]?\s*", r"Article \1 : ", t["texte"])
        texte = re.sub(r"(?m)^(Article\s+\d+\s*(?:er|bis|ter)?)\s*\n\s*[:.]\s*", r"\1 : ", texte)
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
    rep = [f"# Lot Électricité de Djibouti (EDD) — {TODAY}", "",
           f"**{len(out)} fiches** : " + ", ".join(f"{k} {v}" for k, v in stats.most_common()), "",
           "| Thème | Fiches |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in th.most_common()]
    rep += ["", "## Points d'attention"] + ([f"- {n}" for n in notes] or ["- aucun"])
    rep += ["", "## Documents non indexés"] + [f"- {k} : {v[0][7:]}" for k, v in DOCS.items() if isinstance(v[0], str) and v[0].startswith("ignore")]
    rep += ["- developpeurs.pdf (archive 2019) : liste nominative de candidats avec téléphones et numéros d'identité, supprimée sans indexation"]
    rep += ["", "## Pages écartées"] + [f"- {k} : {v}" for k, v in PAGES_ECARTEES.items()]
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
        "lot précédent (thèmes edd_*)": Filter(must=[FieldCondition(key="theme", match=MatchAny(any=list(THEMES)))]),
        "anciennes fiches edd.dj": Filter(must=[FieldCondition(key="source", match=MatchValue(value=SOURCE))]),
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
