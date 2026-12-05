# -*- coding: utf-8 -*-
"""
scraper_guichet_unique.py — Créer et faire vivre une entreprise à Djibouti → base de connaissances Amiin.

Remplace l'ancien scraper du 29/08 (copie : data_guichet/scraper_guichet_unique_ancien.py, 48 fiches perdues le 25/11).

Sources :
  - Guichet unique de l'ANPI (guichet-unique-djib.com) : pages WordPress utiles, pages statiques /proced/ et /docs/
    (procédures personne physique / morale / succursale, raccordements, séjour, impôts, terrain), guides Word 2026,
    modèles de statuts, formulaires uniques, notes de service ; PDF scannés lus par OCR Windows (data_guichet/scans)
  - Journal officiel : ANPI, formalités de création (décret 2018-146), Startup Act (loi 179/AN/25), Code des
    investissements (loi 58/AN/94), ODPIC et propriété industrielle, crédit-bail, réformes « Doing Business » 2017-2020…
  - ODPIC (odpic.dj) : registre du commerce et des sociétés, marques, brevets, dessins et modèles, tarifs
  - FDED (fded.dj) : financement des PME
  - fiches de synthèse rédigées et sourcées : data_guichet/fiches/*.md

Étapes :
  python scraper_guichet_unique.py collect
  python scraper_guichet_unique.py build
  python scraper_guichet_unique.py ingest --dry-run
  python scraper_guichet_unique.py ingest
Les fiches portent theme ∈ THEMES : un nouvel `ingest` remplace le lot entier.
Python : amiin_env, PYTHONPATH=D:/pip/packages (truststore, fitz).
"""
from __future__ import annotations

import argparse, json, re, sys, time, uuid
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

import requests

import kb_schema as S
from scraper_gouvernement import fr, group_articles, jo_text, page_text, split_articles, words

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent
DOCS_DIR = ROOT / "guichet-unique"
DATA = ROOT / "data_guichet"
SCANS = DATA / "scans"
COLLECT = DATA / "collect.json"
CHUNKS = DATA / "chunks.jsonl"
REPORT = DATA / "rapport.md"
TODAY = S.today()
TODAY_FR = fr(TODAY)
GU = "https://guichet-unique-djib.com"
UP = GU + "/wp-content/uploads/"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}

THEMES = {   # theme -> category (kb_schema)
    "gu_guichet_unique": "economie",        # ANPI / Guichet unique : missions, contacts, climat des affaires, notes
    "gu_creation_entreprise": "economie",   # procédures, pièces, tarifs, délais, statuts types, formulaires
    "gu_etrangers": "administration",       # autorisation de travail, titre de séjour
    "gu_fiscalite": "economie",             # patente, impôts, conciliation fiscale
    "gu_raccordements": "energie",          # électricité, eau, téléphone / internet
    "gu_foncier_construction": "urbanisme", # terrain, permis de construire, transfert de propriété
    "gu_investissement": "economie",        # Code des investissements, zones franches, Startup Act
    "gu_odpic": "economie",                 # registre du commerce, marques, brevets
    "gu_financement": "economie",           # FDED, garantie, crédit-bail, centrale des risques
    "gu_droit_affaires": "economie",        # réformes du droit commercial, régulation, marchés publics
}

PAGES_GU = {   # url -> theme
    GU + "/": "gu_guichet_unique",
    GU + "/services/": "gu_guichet_unique",
    GU + "/procedures/": "gu_creation_entreprise",
    GU + "/service-plans/": "gu_investissement",
    GU + "/reforme/": "gu_investissement",
    GU + "/climats-des-affaires/": "gu_guichet_unique",
    GU + "/gestion-dentreprise/": "gu_guichet_unique",
    GU + "/contact/": "gu_guichet_unique",
    GU + "/docs/personne-morale.html": "gu_creation_entreprise",
    GU + "/docs/personne-physique.html": "gu_creation_entreprise",
    GU + "/docs/succursale.html": "gu_creation_entreprise",
    GU + "/proced/impot-taxe.html": "gu_fiscalite",
    GU + "/proced/raccordement.html": "gu_raccordements",
    GU + "/proced/sejour.html": "gu_etrangers",
    GU + "/proced/terrain.html": "gu_foncier_construction",
}
PAGES_ECARTEES = {
    "/help/, /news/, /case-studies/, /test/, articles 2024": "contenu de démonstration du thème WordPress (anglais)",
    "/obtention-de-terrain/, /elaboration-de-plan-daffaire/": "pages vides (contenu dans /proced/terrain.html et /gestion-dentreprise/)",
    "/telechargements/": "liste de liens : les documents eux-mêmes sont indexés",
}

# Documents : fichier -> (mode, titre, theme). mode : texte | ocr | jo:<id> (texte officiel du JO) | ignore:<raison>
DOCS = {
    "2026-01-creation-d-entreprise_PP.docx": ("texte", "Guichet unique | Créer une entreprise individuelle (personne physique) : pièces, documents délivrés, délais, tarifs", "gu_creation_entreprise"),
    "2026-01-creation-d-entreprise_PM.docx": ("texte", "Guichet unique | Créer une société (personne morale) : pièces, documents délivrés, délais, tarifs", "gu_creation_entreprise"),
    "2026-01-creation-d-entreprise_succursale.docx": ("texte", "Guichet unique | Créer une succursale d'une société étrangère : pièces, délais, tarifs", "gu_creation_entreprise"),
    "2026-01-Demander-une-autorisation-de-travail-et-un-titre-de-sejour-3.docx": ("texte", "Guichet unique | Autorisation de travail, titre de séjour, boîte postale pour les étrangers", "gu_etrangers"),
    "2026-01-Statut_SARL.docx": ("texte", "Modèle de statuts de SARL (Guichet unique de Djibouti)", "gu_creation_entreprise"),
    "Statut_SASU.docx": ("texte", "Modèle de statuts de SASU (Guichet unique de Djibouti)", "gu_creation_entreprise"),
    "statut_SAS.doc": ("texte", "Modèle de statuts de SAS (Guichet unique de Djibouti)", "gu_creation_entreprise"),
    "Statut_EURL.doc": ("texte", "Modèle de statuts d'EURL / SARL unipersonnelle (Guichet unique de Djibouti)", "gu_creation_entreprise"),
    "2026-01-Les-entreprises-succes-stories-revus.docx": ("ignore:texte promotionnel (avis sur des hôtels et commerces), sans information pratique", "", ""),
    "Formulaire-unique-personne-physique-24.pdf": ("texte", "Formulaire unique de création d'entreprise — personne physique (Guichet unique, 2024)", "gu_creation_entreprise"),
    "formulaire-unique-personne-morale2024.pdf": ("texte", "Formulaire unique de création d'entreprise — personne morale (Guichet unique, 2024)", "gu_creation_entreprise"),
    "formulaire-unique-pour-ETRANGER.pdf": ("texte", "Formulaire unique titre de séjour — promoteur étranger (Guichet unique)", "gu_etrangers"),
    "formulaire-unique-pour-TRAVAILLEUR.pdf": ("texte", "Formulaire unique autorisation de travail — travailleur étranger (Guichet unique)", "gu_etrangers"),
    "formulaire-unique-DATUH.pdf": ("texte", "Formulaire unique de demande de permis de construire (DATUH, Guichet unique)", "gu_foncier_construction"),
    "formulaire_unique_de-_domaines.pdf": ("texte", "Formulaire unique Domaines et conservation foncière (Guichet unique)", "gu_foncier_construction"),
    "Formulaire-Djibouti-Telecom-Internet.pdf": ("texte", "Formulaire de demande de ligne téléphonique / internet Djibouti Télécom (Guichet unique)", "gu_raccordements"),
    "FORMULAIRES-EDD.pdf": ("ocr", "Formulaire unique de raccordement / abonnement EDD, ONEAD, Djibouti Télécom (Guichet unique)", "gu_raccordements"),
    "TARIFS-NOVEMBRE-2019-EDD.pdf": ("texte", "Tarifs de l'électricité EDD (novembre 2019)", "gu_raccordements"),
    "Arrete-portant-fixation-des-tarifs.pdf": ("texte", "Arrêté portant fixation des tarifs (transactions foncières / domaines)", "gu_foncier_construction"),
    "Bareme-des-droits-applicables-pour-transaction-fonciere.pdf": ("texte", "Barème des droits applicables aux transactions foncières", "gu_foncier_construction"),
    "Note-de-service-Domaine.pdf": ("texte", "Note de service de la Direction des Domaines (Guichet unique)", "gu_foncier_construction"),
    "Note-de-service-de-CNSS.pdf": ("texte", "Note de service de la CNSS au Guichet unique (immatriculation des entreprises)", "gu_creation_entreprise"),
    "Arrete_2015-228.pdf": ("texte", "Arrêté n° 2015-228 relatif au permis de construire", "gu_foncier_construction"),
    "Djibouti-Loi-1983-53-architectes.pdf": ("texte", "Loi n° 53/AN/83 réglementant la profession d'architecte", "gu_foncier_construction"),
    "Djibouti-LF-2017.pdf": ("texte", "Loi de finances 2017 (extraits fiscaux publiés par le Guichet unique)", "gu_fiscalite"),
    "Code-des-investissements.pdf": ("texte", "Code des investissements de Djibouti", "gu_investissement"),
    "Arrete-n2016-199-EDD.pdf": ("jo:62244", "Arrêté n° 2016-199/PR/MERN portant modification des tarifs de vente d'énergie électrique et des redevances accessoires (EDD)", "gu_raccordements"),
    "Arrete-n2016-455-EDD.pdf": ("jo:62304", "Arrêté n° 2016-455/PR/MERN modifiant l'arrêté 2016-199 sur les tarifs de l'électricité (EDD)", "gu_raccordements"),
    "Note-EDD-n165-2018.pdf": ("ocr", "Note de direction EDD n° 165/2018 (raccordement des entreprises)", "gu_raccordements"),
    "CIRCULAR-DPZFA.pdf": ("ocr", "Circulaire DPFZA du 26/08/2018 : tarif du bon de livraison (delivery order) des agences maritimes", "gu_investissement"),
    "FINAL-NOTICE-DPFZA.pdf": ("ocr", "Avis DPFZA du 9/04/2020 : paiement en ligne pour la communauté portuaire", "gu_investissement"),
    "Instruction-01-2018.pdf": ("ocr", "Instruction n° 2018-01 de la Banque centrale de Djibouti sur la centrale des risques", "gu_financement"),
    "instruction-02-2018.pdf": ("ocr", "Instruction n° 2018-02 de la Banque centrale de Djibouti : registre des sûretés mobilières", "gu_financement"),
    "Loi-N005-Modifiant-le-Code-GВnВral-des-Impots.pdf": ("ocr", "Loi n° 005/AN/18/8ème L modifiant le Code général des impôts", "gu_fiscalite"),
    "Note-de-Service-04ANPI.jpg": ("ocr", "Note de service ANPI n° 004-2020 : identifiant commun des entreprises (ICE) et création en ligne", "gu_guichet_unique"),
    "Note-de-Service-05ANPI.jpg": ("ocr", "Note de service ANPI n° 005-2020 : paiement au front desk du Guichet unique", "gu_guichet_unique"),
    # formulaires de l'ODPIC (registre du commerce, propriété industrielle) — dossier guichet-unique/odpic
    "odpic/FICHE-DE-DEMANDE-de-document.pdf": ("texte", "ODPIC | Fiche de demande de document (extrait, attestation, duplicata)", "gu_odpic"),
    "odpic/Formulaire-de-radiation.pdf": ("texte", "ODPIC | Formulaire de radiation du registre du commerce (fermeture d'entreprise)", "gu_odpic"),
    "odpic/Formulaire-modification-RC-Personne-physique.pdf": ("texte", "ODPIC | Formulaire de modification du registre du commerce — personne physique", "gu_odpic"),
    "odpic/Formulaire-modification-RC-PersonneMorale-2.pdf": ("texte", "ODPIC | Formulaire de modification du registre du commerce — personne morale", "gu_odpic"),
    "odpic/Formulaire-de-Nom-Commercial.docx": ("texte", "ODPIC | Formulaire de nom commercial", "gu_odpic"),
    "odpic/Formulaire-pour-Enseigne.pdf": ("texte", "ODPIC | Formulaire pour enseigne", "gu_odpic"),
    "odpic/Formulaire-depot.pdf": ("texte", "ODPIC | Formulaire de dépôt de marque", "gu_odpic"),
    "odpic/Formulaire-retrait.pdf": ("texte", "ODPIC | Formulaire de retrait (marque)", "gu_odpic"),
    "odpic/Formulaire-modification.pdf": ("texte", "ODPIC | Formulaire de modification (marque)", "gu_odpic"),
    "odpic/Formulaire-rectification.pdf": ("texte", "ODPIC | Formulaire de rectification (marque)", "gu_odpic"),
    "odpic/Formulaire-renouvellement.pdf": ("texte", "ODPIC | Formulaire de renouvellement de marque", "gu_odpic"),
    "odpic/Formulaire-acte-affectant.pdf": ("texte", "ODPIC | Formulaire d'inscription d'un acte affectant la propriété d'un titre (cession, licence, nantissement)", "gu_odpic"),
    "odpic/Formulaire-de-depot-de-brevet.pdf": ("texte", "ODPIC | Formulaire de dépôt de brevet d'invention", "gu_odpic"),
    "odpic/DM1.pdf": ("texte", "ODPIC | Formulaire de dépôt de dessins ou modèles industriels (DM1)", "gu_odpic"),
    # textes repris du Journal officiel (texte officiel plus fiable que l'OCR)
    "DВcret-N146-2018-RВglementation-des-formalitВs-de-crВation-dentreprises.pdf": ("jo:62725", "", ""),
    "DВcret-N2018-145-Commission-Nationale-de-Conciliation-Fiscale-.pdf": ("jo:62727", "", ""),
    "Décret-N°2018-122-portant-modification-de-l’article-2-du-Décret-N°2017-142PRMHUE-.pdf": ("jo:62719", "", ""),
    "Decret-n2017-141.pdf": ("jo:62495", "", ""),
    "Decret-n2017-142.pdf": ("jo:62496", "", ""),
    "Decret-n2016-095.pdf": ("jo:62254", "", ""),
    "Decret-N°2020-76-PRE.pdf": ("jo:63133", "", ""),
    "LOI-N-183.pdf": ("jo:62504", "", ""),
    "LOI-N-190.pdf": ("jo:62507", "", ""),
    "Loi-N48-Credit-Bail.pdf": ("jo:62925", "", ""),
    "Loi-N001-Modification-Code-de-Commerce.pdf": ("jo:62721", "", ""),
    "Loi-N002-Modifiant-loi-n179-redevance-ODPIC.pdf": ("jo:62722", "", ""),
    "Loi-N006-Modifiant-loi-n177-propriВtВ-fonciКre.pdf": ("jo:62724", "", ""),
    "Loi-N46-Code-de-Procedure-Civile.pdf": ("jo:62923", "", ""),
    "Loi-n°-74AN208-ieme-L-du-13-02-2020.pdf": ("jo:63110", "", ""),
    "Loi-n°086.pdf": ("jo:63132", "", ""),
    "Loi-sur-la-legislation-en-matiere-commerciale.pdf": ("jo:62926", "", ""),
}

JO = {   # id -> theme
    60362: "gu_guichet_unique", 61663: "gu_guichet_unique", 63052: "gu_guichet_unique",           # ANPI, GUCE
    62725: "gu_creation_entreprise", 209517: "gu_investissement", 63065: "gu_financement",       # formalités, Startup Act, CLE
    60006: "gu_investissement", 58951: "gu_investissement", 59553: "gu_investissement",
    60566: "gu_odpic", 60594: "gu_odpic", 60685: "gu_odpic", 61211: "gu_odpic", 61415: "gu_odpic", 62502: "gu_odpic", 62722: "gu_odpic",
    62504: "gu_financement", 62925: "gu_financement", 62254: "gu_financement", 60428: "gu_financement",
    62727: "gu_fiscalite", 62507: "gu_fiscalite",
    62724: "gu_foncier_construction", 62495: "gu_foncier_construction", 62496: "gu_foncier_construction", 62719: "gu_foncier_construction",
    62721: "gu_droit_affaires", 63132: "gu_droit_affaires", 62926: "gu_droit_affaires", 62923: "gu_droit_affaires",
    63110: "gu_droit_affaires", 63133: "gu_droit_affaires", 63196: "gu_etrangers", 62041: "gu_raccordements",
}

ODPIC = {   # pages utiles de odpic.dj
    "https://odpic.dj/": "gu_odpic",
    "https://odpic.dj/creation-dentreprise/": "gu_creation_entreprise",
    "https://odpic.dj/presentation-du-registre-de-commerce-et-des-societes-rcs/": "gu_odpic",
    "https://odpic.dj/personne-physique/": "gu_odpic",
    "https://odpic.dj/personne-morale-2/": "gu_odpic",
    "https://odpic.dj/actes-administratifs/": "gu_odpic",
    "https://odpic.dj/tableau-recapitulatif-de-la-tarification-de-lodpic-pour-les-differents-actes-administratifs/": "gu_odpic",
    "https://odpic.dj/enregistrer/": "gu_odpic",
    "https://odpic.dj/marque/": "gu_odpic",
    "https://odpic.dj/marque-sinformer/": "gu_odpic",
    "https://odpic.dj/brevet-sinformer/": "gu_odpic",
    "https://odpic.dj/dessins-sinformer/": "gu_odpic",
    "https://odpic.dj/proteger-votre-invention/": "gu_odpic",
    "https://odpic.dj/la-licence-dexploitation-du-brevet-dinvention/": "gu_odpic",
    "https://odpic.dj/comprendre-le-traite-de-cooperation-en-matiere-de-brevets/": "gu_odpic",
    "https://odpic.dj/cati/": "gu_odpic",
    "https://odpic.dj/catiobjectifs/": "gu_odpic",
    "https://odpic.dj/services-offerts-par-le-rn-cati/": "gu_odpic",
    "https://odpic.dj/textes-juridiques/": "gu_odpic",
    "https://odpic.dj/formulaires/": "gu_odpic",
    "https://odpic.dj/formulaires-2/": "gu_odpic",
}
FDED = {
    "https://fded.dj/": "gu_financement",
    "https://fded.dj/faq/": "gu_financement",
    "https://fded.dj/about/": "gu_financement",
    "https://fded.dj/history/": "gu_financement",
    "https://fded.dj/a-propos-de-nous/": "gu_financement",
    "https://fded.dj/histoire/": "gu_financement",
    "https://fded.dj/projets/": "gu_financement",
    "https://fded.dj/deposer-un-dossier/": "gu_financement",
    "https://fded.dj/mon-dossier/": "gu_financement",
    "https://fded.dj/contact/": "gu_financement",
    "https://fded.dj/contact-3/": "gu_financement",
    "https://fded.dj/services-page/": "gu_financement",
}

# lignes de modèle de thème (anglais) à retirer
EN = set("the and your our with you we for to of is are a an in on by that this from data business website more get".split())
BRUIT = re.compile(r"^(Consistent Typography|Customized Training Programs|Landing Hub Pro|Business Consultation|Corporate Financial Advisory|SCHEDULE APPOINTMENT|BUSINESS CONSULTATION|Startups\.|Digital Platforms\.|Technology|Statistiques|Analyse économique|Lire Plus|Creer Maintenant|Créer Maintenant|Twitter|Facebook|Linkedin|Youtube|Call anytime|Skip (links|to)|This website uses cookies|Accept|Loading\.*|×|Get in touch|Explore( Hub)?|Explorer|Obtenir le document|Consulter|Voir (liste|les procédures|Procédures)|Appell?ez nous|←|↑|Retour|.{0,3})$", re.I)


def anglais(l: str) -> bool:
    t = re.findall(r"[a-zA-Z']+", l.lower())
    return len(t) >= 3 and sum(1 for w in t if w in EN) / len(t) >= 0.2 and not re.search(r"[éèàçùêâô]", l)


def nettoyer(txt: str) -> str:
    out, prev = [], None
    for l in txt.split("\n"):
        l = re.sub(r"\s+", " ", l).strip(" ·•")
        if not l or BRUIT.match(l) or anglais(l) or l == prev:
            continue
        out.append(l); prev = l
    return "\n".join(out)


def get_sur(url, essais=5, **kw):
    for a in range(essais):
        try:
            r = requests.get(url, headers=H, timeout=kw.pop("timeout", 60), **kw)
            if r.status_code < 500:
                return r
        except requests.RequestException:
            pass
        time.sleep(4 * (a + 1))
    raise RuntimeError(f"échec réseau : {url}")


def extraire(p: Path) -> str:
    ext = p.suffix.lower()
    if ext == ".pdf":
        import fitz
        with fitz.open(p) as d:
            return "\n".join(pg.get_text() for pg in d)
    if ext == ".docx":
        import docx
        d = docx.Document(p)
        lignes = [x.text for x in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                lignes.append(" | ".join(dict.fromkeys(c.text.strip() for c in row.cells)))
        return "\n".join(lignes)
    if ext == ".doc":   # Word 97 : texte stocké en cp1252 dans le flux WordDocument
        b = p.read_bytes().decode("cp1252", errors="ignore")
        runs = re.findall(r"[A-Za-zÀ-þ0-9 ,.;:'’()«»%°\-/\r\n\t…]{30,}", b)
        return "\n".join(r.replace("\r", "\n") for r in runs)
    return ""


def texte_ocr(fichier: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(fichier).stem)[:60]
    if fichier.endswith(".jpg"):
        f = SCANS / (fichier + ".txt")
        return f.read_text(encoding="utf-8-sig") if f.exists() else ""
    d = SCANS / stem
    return "\n".join(f.read_text(encoding="utf-8-sig") for f in sorted(d.glob("p*.png.txt"))) if d.exists() else ""


# ══════════════════════════════════════════════════════════════════════════════════════════
# 1. COLLECT
# ══════════════════════════════════════════════════════════════════════════════════════════
def collect():
    DATA.mkdir(exist_ok=True)
    old = json.loads(COLLECT.read_text(encoding="utf-8")) if COLLECT.exists() else {}
    col = {"pages": {}, "docs": {}, "jo": old.get("jo", {}), "date": TODAY}
    for u, theme in {**PAGES_GU, **ODPIC, **FDED}.items():
        try:
            r = get_sur(u)
        except RuntimeError as e:
            print("  !", e); continue
        if r.status_code != 200:
            print(f"  ! {r.status_code} {u}"); continue
        titre, texte = page_text(r.content.decode("utf-8", errors="replace"))
        col["pages"][u] = {"titre": titre, "texte": nettoyer(texte), "theme": theme}
        print(f"  {words(col['pages'][u]['texte']):5} mots  {u}")
    for f, (mode, titre, theme) in DOCS.items():
        p = DOCS_DIR / f
        if mode.startswith(("ignore", "jo:")):
            continue
        if not p.exists():
            print(f"  ! document absent : {f}"); continue
        t = texte_ocr(f) if mode == "ocr" else extraire(p)
        col["docs"][f] = {"texte": t, "mode": mode}
        print(f"  {words(t):5} mots  {f}")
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
from scraper_cnss import decouper, lire_md, nettoyer_formulaire   # noqa: E402

LIBELLE_SITE = {"guichet-unique-djib.com": "Guichet unique de l'ANPI (Djibouti)", "odpic.dj": "ODPIC — Office djiboutien de la propriété industrielle et commerciale",
                "fded.dj": "FDED — Fonds de développement économique de Djibouti"}


def chunk(kind, key, i, document, *, theme, title, source, type_, url=None) -> dict:
    p = {"document": document.strip(), "title": title, "source": source, "type": type_, "category": THEMES[theme],
         "original_id": f"gu:{kind}:{key}:{i}", "theme": theme, "url": url, "chunk_index": i}
    return S.normalize_payload(p, date=TODAY)


def urls_documents() -> dict:
    """nom de fichier local -> URL publique du document."""
    m = {}
    raw = DATA / "raw" / "wp_api.json"
    if raw.exists():
        for x in json.loads(raw.read_text(encoding="utf-8"))["media"]:
            u = x["source_url"]; f = unquote(u.rsplit("/", 1)[1])
            m[f] = u
            m[u.split("/uploads/")[1].replace("/", "-")] = u
    for f in ("Arrete-n2016-455-EDD.pdf", "Arrete_2015-228.pdf", "Decret-n2017-141.pdf", "Decret-n2017-142.pdf", "Djibouti-LF-2017.pdf",
              "LOI-N-183.pdf", "LOI-N-190.pdf", "Note-de-service-de-CNSS.pdf", "Note-de-service-Domaine.pdf", "Note-EDD-n165-2018.pdf",
              "Instruction-01-2018.pdf", "instruction-02-2018.pdf", "Loi-N005-Modifiant-le-Code-GВnВral-des-Impots.pdf"):
        m[f] = UP + "2018/04/" + f
    m["Arrete-n2016-199-EDD.pdf"] = UP + "2018/04/ArrВtВ-n2016-199-EDD.pdf"
    m["Decret-n2016-095.pdf"] = UP + "2018/04/DВcret-n2016-095.pdf"
    for f in ("Note-de-Service-04ANPI.jpg", "Note-de-Service-05ANPI.jpg"):
        m[f] = UP + "2024/08/" + f
    for f in DOCS:
        if f.startswith("odpic/"):
            n = f.split("/", 1)[1]
            m[f] = "https://odpic.dj/wp-content/uploads/" + ("2025/09/" if n in ("Formulaire-de-Nom-Commercial.docx", "Formulaire-pour-Enseigne.pdf") else "2024/02/") + n
    return m


def urls_jo_en_base() -> set:
    cache = DATA / "raw" / "base_jo_urls.json"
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
            if "journalofficiel" in (p.payload.get("url") or "") and not (p.payload.get("theme") or "").startswith("gu_"):
                urls.add(p.payload["url"])
        if off is None:
            break
    cache.write_text(json.dumps(sorted(urls), ensure_ascii=False), encoding="utf-8")
    return urls


def nettoyer_ocr(t: str) -> str:
    lignes = []
    for l in t.replace("﻿", "").split("\n"):
        l = re.sub(r"\b(VU|Vu|vu)(\s+(VU|Vu|vu)\b)+", "VU", l).strip()
        if len(re.findall(r"[A-Za-zÀ-ÿ]", l)) < 3:
            continue
        lignes.append(l)
    return "\n".join(lignes)


def recoller_lignes(t: str) -> str:
    """Recolle les fragments de phrase des pages construites par blocs (Elementor) : ligne qui commence par une
    minuscule, ou ligne précédente terminée par un mot-outil."""
    out = []
    for l in t.split(chr(10)):
        if out and not l.startswith(("-", "•", "·")) and (l[:1].islower() or re.search(r"(\b(de|du|des|la|le|les|à|au|aux|et|en|pour|par|sur|un|une|d'|l'|d’|l’)|[,’'])$", out[-1], re.I)):
            out[-1] += " " + l
        else:
            out.append(l)
    return chr(10).join(out)


def build():
    col = json.loads(COLLECT.read_text(encoding="utf-8"))
    out, stats, notes = [], Counter(), []
    durl = urls_documents()

    # 1. pages web (lignes répétées sur la plupart des pages d'un même site = menus, en-têtes)
    par_site = {}
    for u, p in col["pages"].items():
        par_site.setdefault(u.split("/")[2], []).append(p)
    boiler = {}
    for site, ps in par_site.items():
        freq = Counter(l for p in ps for l in set(p["texte"].split("\n")))
        boiler[site] = {l for l, n in freq.items() if len(ps) >= 4 and n >= max(3, 0.5 * len(ps))}
    for u, p in col["pages"].items():
        site = u.split("/")[2]
        texte = recoller_lignes("\n".join(l for l in p["texte"].split("\n") if l not in boiler[site]))
        if words(texte) < 25:
            notes.append(f"page trop courte, ignorée : {u}"); continue
        titre = re.sub(r"\s*[–|-]\s*(ODPIC|Guichet Unique).*$", "", p["titre"] or "").strip() or u
        if titre in ("Get in touch", "Procédure & Informations", "Procedure"):
            titre = {"/docs/personne-morale.html": "Créer une société (personne morale)", "/docs/personne-physique.html": "Créer une entreprise individuelle (personne physique)",
                     "/docs/succursale.html": "Créer une succursale"}.get(u[len(GU):], "Guichet unique — " + (u[len(GU):].strip("/") or "accueil"))
        head = f"{LIBELLE_SITE[site]} — {titre}\nPage du site officiel {site}, consultée le {TODAY_FR}."
        parts = decouper(texte)
        for i, part in enumerate(parts):
            out.append(chunk("page", re.sub(r"[^a-z0-9]+", "-", u.split("//")[1].lower()).strip("-")[:70], i, f"{head}\n\n{part}",
                             theme=p["theme"], type_="page_web", source=site, url=u,
                             title=f"{LIBELLE_SITE[site].split(' — ')[0]} | {titre[:90]}" + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
            stats["page"] += 1

    # 2. documents (guides, statuts, formulaires, notes ; OCR pour les scans)
    for f, (mode, titre, theme) in DOCS.items():
        if mode.startswith(("ignore", "jo:")):
            continue
        d = col["docs"].get(f)
        if not d or words(d["texte"]) < 20:
            notes.append(f"document vide : {f}"); continue
        t = d["texte"]
        if mode == "ocr":
            t = nettoyer_ocr(t)
            origine = "Document scanné publié par le Guichet unique, texte lu par reconnaissance optique (OCR) : chiffres et noms à vérifier sur l'original."
        else:
            origine = "Document publié par " + ("l'ODPIC (odpic.dj)." if f.startswith("odpic/") else "le Guichet unique de l'ANPI (guichet-unique-djib.com).")
        if re.search(r"formulaire|fiche-de-demande|DM1", f, re.I):
            t = nettoyer_formulaire(t)
        t = "\n".join(l.strip() for l in t.split("\n") if l.strip())
        url = durl.get(f) or durl.get(Path(f).name)
        if not url:
            notes.append(f"URL inconnue pour {f}")
        parts = decouper(t, cible=380, max_=480)
        for i, part in enumerate(parts):
            out.append(chunk("doc", re.sub(r"[^a-z0-9]+", "-", Path(f).stem.lower())[:60], i, f"{titre}\n{origine}\n\n{part}",
                             theme=theme, type_="document_pdf", source="odpic.dj" if f.startswith("odpic/") else "guichet-unique-djib.com", url=url,
                             title=titre[:120] + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
            stats["ocr" if mode == "ocr" else "document"] += 1

    # 3. fiches de synthèse rédigées
    for fp in sorted((DATA / "fiches").glob("*.md")):
        meta, body = lire_md(fp)
        parts = decouper(body, cible=400, max_=500)
        for i, part in enumerate(parts):
            doc = part if i == 0 else f"{meta['titre']} (suite)\n\n{part}"
            if i == 0:
                doc = f"{meta['titre']}\n\n{part}"
            out.append(chunk("fiche", fp.stem, i, doc, theme=meta["theme"], type_="fiche_pratique", source=meta.get("source", "guichet-unique-djib.com"),
                             url=meta.get("url"), title=meta["titre"][:120] + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
            stats["fiche"] += 1

    # 4. Journal officiel (sauf textes déjà indexés par un autre lot)
    en_base = urls_jo_en_base()
    for tid, theme in JO.items():
        t = col["jo"].get(str(tid))
        if not t:
            notes.append(f"JO {tid} absent de la collecte"); continue
        if t["link"] in en_base:
            notes.append(f"JO déjà en base (autre lot) : {t['titre'][:90]}"); continue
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
    rep = [f"# Lot Guichet unique / création d'entreprise — {TODAY}", "",
           f"**{len(out)} fiches** : " + ", ".join(f"{k} {v}" for k, v in stats.most_common()), "",
           "| Thème | Fiches |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in th.most_common()]
    rep += ["", "## Points d'attention"] + ([f"- {n}" for n in notes] or ["- aucun"])
    rep += ["", "## Documents non indexés tels quels"] + [f"- {k} : {v[0]}" for k, v in DOCS.items() if v[0].startswith(("ignore", "jo:"))]
    rep += ["", "## Pages écartées"] + [f"- {k} : {v}" for k, v in PAGES_ECARTEES.items()]
    REPORT.write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(rep[:6 + len(th)]))
    for n in notes:
        print("  !", n)


# ══════════════════════════════════════════════════════════════════════════════════════════
# 3. INGEST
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
        "lot précédent (thèmes gu_*)": Filter(must=[FieldCondition(key="theme", match=MatchAny(any=list(THEMES)))]),
        "anciennes fiches guichet-unique-djib.com": Filter(must=[FieldCondition(key="source", match=MatchValue(value="guichet-unique-djib.com"))]),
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
