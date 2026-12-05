# -*- coding: utf-8 -*-
"""
scraper_cnss.py — Sécurité sociale de Djibouti (CNSS) → base de connaissances Amiin.

Remplace l'ancien scraper du 29/08 (copie : data_cnss/scraper_cnss_ancien.py) et les
242 fiches cnss.dj d'avril 2026.

Étapes :
  python scraper_cnss.py collect          # site cnss.dj (API WordPress), documents, Journal officiel, Al-Shifa
  python scraper_cnss.py build            # → data_cnss/chunks.jsonl + rapport.md
  python scraper_cnss.py compare          # ancienne base (data_cnss/ancien_qdrant.json) vs nouvelle → comparaison.md
  python scraper_cnss.py ingest --dry-run # ce qui serait supprimé / ajouté
  python scraper_cnss.py ingest           # sauvegarde Qdrant, remplace l'ancien lot, indexe

Contenu :
  - pages institutionnelles de cnss.dj (les articles d'actualité vont dans data_cnss/actualites.jsonl,
    réservés à la future base « actualités » ; une chronologie de leurs titres est indexée)
  - formulaires et documents PDF / Word / Excel du site (dossier ./cnss)
  - scans transcrits à la main : data_cnss/transcriptions/*.md
  - fiches de synthèse rédigées et sourcées : data_cnss/fiches/*.md
  - textes du Journal officiel (CNSS, retraites, prestations familiales, AMU, recouvrement,
    protection sociale non contributive)
  - hôpital Al-Shifa (financé par la CNSS, inauguré le 28/10/2025) : site hopital-alshifa.dj

Les fiches portent theme ∈ THEMES : un nouvel `ingest` remplace le lot entier.
Python : amiin_env, PYTHONPATH=D:/pip/packages (truststore).
"""
from __future__ import annotations

import argparse, json, re, sys, time, unicodedata, uuid
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests

import kb_schema as S
from scraper_gouvernement import (H, fr, get, group_articles, html_to_text, jo_text, page_text,
                                  split_articles, words)

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data_cnss"
PDF_DIR = ROOT / "cnss"
SCANS = DATA / "scans"
COLLECT = DATA / "collect.json"
CHUNKS = DATA / "chunks.jsonl"
ACTUS = DATA / "actualites.jsonl"
REPORT = DATA / "rapport.md"
COMPARE = DATA / "comparaison.md"
ANCIEN = DATA / "ancien_qdrant.json"
TODAY = S.today()
TODAY_FR = fr(TODAY)
SITE = "https://cnss.dj"
API = SITE + "/wp-json/wp/v2"

THEMES = {   # theme -> category (kb_schema)
    "cnss_institution": "protection_sociale",
    "cnss_affiliation": "protection_sociale",
    "cnss_cotisations": "protection_sociale",
    "cnss_prestations_familiales": "protection_sociale",
    "cnss_retraite": "protection_sociale",
    "cnss_accident_travail": "travail",
    "cnss_assurance_maladie": "sante",
    "cnss_centres_de_soins": "sante",
    "cnss_formulaires": "protection_sociale",
    "protection_sociale_non_contributive": "protection_sociale",
}

# ── Pages du site (slug -> thème). Les pages absentes sont écartées (voir PAGES_ECARTEES).
PAGES = {
    "": "cnss_institution", "historique-de-la-cnss": "cnss_institution", "financement-de-la-cnss": "cnss_institution",
    "mot-de-la-directrice-generale": "cnss_institution", "projet-esante": "cnss_institution",
    "annuaire-de-la-cnss": "cnss_institution", "espaces": "cnss_institution", "textes-legislatifs": "cnss_institution",
    "affiliation-employeur": "cnss_affiliation", "immatriculation-salarie": "cnss_affiliation",
    "immatriculation-ayant-droit": "cnss_affiliation", "demande-de-carte-de-securite-sociale-biometrique": "cnss_affiliation",
    "espace-employeur": "cnss_cotisations", "declaration-et-versement-des-cotisations": "cnss_cotisations",
    "penalites-sanctions-et-poursuites": "cnss_cotisations",
    "prestations-familiales": "cnss_prestations_familiales", "allocations-de-mariage": "cnss_prestations_familiales",
    "allocation-de-maternite": "cnss_prestations_familiales",
    "pensions-de-retraite-normale": "cnss_retraite", "pensions-de-retraite-anticipee": "cnss_retraite",
    "pensions-de-retraite-proportionnelle": "cnss_retraite", "pensions-de-retraite-reversion": "cnss_retraite",
    "accident-de-travail": "cnss_accident_travail", "vision-zero-accident-de-travail": "cnss_accident_travail",
    "assurance-maladie-universelle": "cnss_assurance_maladie", "assurance-maladie-obligatoire": "cnss_assurance_maladie",
    "amu-special-etudiant": "cnss_assurance_maladie", "faq-amu-etudiant": "cnss_assurance_maladie",
    "programme-dassistance-sociale-de-sante": "cnss_assurance_maladie", "adhesion-amu-famille": "cnss_assurance_maladie",
    "premier-emploi-adhesion-amu": "cnss_assurance_maladie", "deja-affilie-a-la-cnss-adhesion-amu": "cnss_assurance_maladie",
    "centre-de-soins-1": "cnss_centres_de_soins", "centre-de-soins-2": "cnss_centres_de_soins",
    "pole-de-soins-specialises": "cnss_centres_de_soins", "hopital-regional-darta": "cnss_centres_de_soins",
    "dji-pharma": "cnss_centres_de_soins",
    "formulaires": "cnss_formulaires",
}
PAGES_ECARTEES = {
    "actualites": "liste d'actualités", "brochures": "liste de liens (brochures traitées comme documents)",
    "chartes": "liste de liens (charte traitée comme document)", "telechargement": "liste de liens",
    "galerie-dimages": "galerie photo", "photos-divers": "galerie photo", "postersaffiches": "galerie photo",
    "contact-3": "page protégée par mot de passe", "myafia": "politique de confidentialité de l'application MyAfia (anglais)", "privacy-policy": "politique de confidentialité de l'application MyAfia",
    "prevention-covid-19": "consignes Covid-19 de 2020 (23 mots)",
}

# Avertissements ajoutés en tête des pages dont le contenu a changé depuis leur publication
NOTES_PAGES = {
    "cnss_retraite": ("Mise à jour : depuis 2025, les pensions de retraite gérées par la CNSS sont payées chaque mois, "
                      "à terme échu, à partir du 5 du mois suivant (loi n° 163/AN/25/9ème L pour le régime général, "
                      "loi n° 164/AN/24/9ème L pour l'ancienne Caisse nationale de retraites). Le paiement trimestriel "
                      "mentionné sur certaines pages est abandonné."),
    "espace-employeur": ("Mise à jour : le décret n° 2020-208/PR/MTRA du 11 août 2020 aligne le régime zone franche sur le "
                         "régime général (21,7 % au total). Les taux « zone franche » plus bas cités ailleurs sont antérieurs."),
}

# ── Documents du site (nom de fichier -> description). kind : formulaire | document | jo (texte repris du JO) | ignore | scan
DOCS = {
    "Declaration_sur_l_honneur_de_non_immatriculation.pdf": ("formulaire", "Déclaration sur l'honneur de non-immatriculation à la CNSS", "cnss_affiliation"),
    "attestation-employeur.pdf": ("formulaire", "Attestation employeur", "cnss_affiliation"),
    "attestation_employeur.pdf": ("ignore", "doublon de attestation-employeur.pdf", None),
    "attestation_Travailleur_Independant.pdf": ("formulaire", "Attestation de travailleur indépendant", "cnss_affiliation"),
    "certificat_emploi.pdf": ("formulaire", "Certificat d'emploi (employeur / salarié)", "cnss_affiliation"),
    "demande_immatriculation.pdf": ("formulaire", "Demande d'immatriculation d'un salarié", "cnss_affiliation"),
    "demande_d_immatrulation_d_un_employeur_professionnel.pdf": ("formulaire", "Demande d'immatriculation d'un employeur professionnel", "cnss_affiliation"),
    "demande_immatrulation_d_un_Travailleur_independant.pdf": ("formulaire", "Demande d'affiliation d'un travailleur indépendant", "cnss_affiliation"),
    "bordereau_dockers.pdf": ("formulaire", "Relevé nominatif des dockers (bordereau de déclaration)", "cnss_cotisations"),
    "demande-_de_creation_de_compte_cotisant.pdf": ("formulaire", "Demande de création de compte cotisant (télé-service employeur)", "cnss_cotisations"),
    "formulaire_engagement_cotisant.pdf": ("formulaire", "Formulaire d'engagement cotisant (télé-service employeur)", "cnss_cotisations"),
    "demande_pension_retraite.pdf": ("formulaire", "Formulaire de demande de pension de retraite", "cnss_retraite"),
    "demande_pension_reversion.pdf": ("formulaire", "Formulaire de demande de pension de réversion", "cnss_retraite"),
    "demande_prestation_familiale.pdf": ("formulaire", "Formulaire de demande de prestations familiales", "cnss_prestations_familiales"),
    "Demande_prestation_familiale.pdf": ("formulaire", "Formulaire de demande de prestations familiales (version 2022)", "cnss_prestations_familiales"),
    "formulaire_AMU_adhesion.pdf": ("formulaire", "Formulaire d'adhésion à l'Assurance maladie universelle (AMU)", "cnss_assurance_maladie"),
    "formulaire_AMU_personnes_charge.pdf": ("formulaire", "AMU : formulaire des personnes à charge", "cnss_assurance_maladie"),
    "formulaire_de_demande_dindemnisation.pdf": ("ignore", "dispositif Covid-19 d'activité partielle (dépôt avant le 15 mai 2020), obsolète", None),
    "declaration_accident_maladie.pdf": ("formulaire", "Déclaration d'accident du travail ou de maladie professionnelle", "cnss_accident_travail"),
    "MODALITES_DE_DEPOT_DES_PIECES_A_FOURNIR_DES_CONGES_DE_MATERNIT1.pdf": ("document", "Congé de maternité : modalités de dépôt et pièces à fournir", "cnss_prestations_familiales"),
    "Charte-Securite-sociale-2.pdf": ("document", "Charte de la sécurité sociale (CNSS)", "cnss_institution"),
    "Charte-Securite-sociale-1.pdf": ("ignore", "autre version de la charte (doublon)", None),
    "Charte-Securite-sociale.pdf": ("ignore", "autre version de la charte (doublon)", None),
    "clauses_generales_utilisation_portail.pdf": ("document", "Clauses générales d'utilisation du portail en ligne de la CNSS", "cnss_cotisations"),
    "texte-du-borderau-verso.pdf": ("document", "Bordereau de cotisations : notice (verso) — éléments de salaire soumis à cotisation", "cnss_cotisations"),
    "bordereau-cnss-recto-1.xlsx": ("document", "Bordereau de déclaration des salaires et cotisations (recto, modèle Excel)", "cnss_cotisations"),
    "Modle_de-rference_de_calcul-_de_la_CNSS.docx": ("ignore", "modèle de calcul du chômage partiel Covid-19 (mai 2020), obsolète", None),
    "Tableau_modalite_de_calcul_pour_les_nouvelles_dispositions_textuelles_zone_franche.pdf": ("document", "Tableau de calcul des cotisations du régime zone franche (ancien taux de 16,2 %)", "cnss_cotisations"),
    "ARR_N_2015_605_PR_MTRA.pdf": ("scan", "scan bruité, transcrit (transcriptions/arrete_2015_605_plafond.md)", None),
    "Liste-complete-2025_merged-2.pdf": ("document", "Dji-Pharma : catalogue des produits pharmaceutiques 2026", "cnss_centres_de_soins"),
    "MyAfia-Plateforme-web-et-mobile-2023-Version-commerciale.pdf": ("document", "MyAfia : plateforme médicale web et mobile de la CNSS", "cnss_centres_de_soins"),
    "Journee-mondiale-de-la-sante-et-securite-au-travail.-1-1.pdf": ("document", "Journée mondiale de la santé et de la sécurité au travail", "cnss_accident_travail"),
    "Loi_n24AN147eme_L_Portant_creation_de_lamu.pdf": ("jo", "texte repris du Journal officiel (loi 24/AN/14)", None),
    "LOI_N_109_AN_2015_7_EME_LOI.pdf": ("jo", "texte repris du Journal officiel", None),
    "LOI_108_AN_15_7_EME_LOI_ET_LOI_N_109.pdf": ("jo", "texte repris du Journal officiel", None),
    "LOI_N_111_AN_2015_7EME_L.pdf": ("jo", "texte repris du Journal officiel", None),
    "Decret_N_2019-236PRMTRA.pdf": ("jo", "texte repris du Journal officiel", None),
    "Decret-_N_2019-237PRMTRA.pdf": ("jo", "texte repris du Journal officiel", None),
    "CODE_TRAVAIL.pdf": ("ignore", "Code du travail déjà en base (80 fiches)", None),
    "guide-prevention-milieu-prof1.pdf": ("ignore", "guide Covid-19 de 2020, obsolète", None),
    "taux_applicables.pdf": ("scan", "transcrit à la main (transcriptions/taux_applicables.md)", None),
    "brochure-n°1-conge-maternite-.pdf": ("differe", "PDF de 127 Mo, téléchargement trop lent le 30/11 : à reprendre (contenu couvert par la page « Allocation de maternité »)", None),
    "brochure-n°2-.pdf": ("differe", "PDF de 23 Mo, téléchargement trop lent le 30/11 : à reprendre", None),
    "depliant_AMU.pdf": ("scan", "transcrit à la main", None),
    "My-Afia.pdf": ("scan", "transcrit à la main (transcriptions/myafia.md)", None),
    "brochure-n1-conge-maternite.pdf": ("ignore", "téléchargement tronqué du 29/08, remplacé par brochure-n°1-conge-maternite-.pdf", None),
    "brochure-n2.pdf": ("ignore", "téléchargement tronqué du 29/08, remplacé par brochure-n°2-.pdf", None),
}

# ── Journal officiel : id -> (thème, note)
JO = {
    59860: ("cnss_institution", "Loi fondatrice de la CNSS (fusion de l'OPS et de la Caisse nationale de retraites). Modifiée par la loi n° 199/AN/13 (travailleurs indépendants) et la loi n° 050/AN/19 (abrogation de l'article 11)."),
    62962: ("cnss_institution", None),
    62367: ("cnss_institution", "Organisation interne de la CNSS."),
    63698: ("cnss_institution", "L'OPS (Organisme de protection sociale) est devenu la CNSS en 2008 (loi n° 212/AN/07)."),
    63624: ("cnss_institution", "L'OPS est devenu la CNSS en 2008."),
    59682: ("cnss_institution", None),
    61573: ("cnss_institution", None),
    61623: ("cnss_affiliation", None),
    62283: ("cnss_affiliation", None),
    62122: ("cnss_cotisations", None),
    63197: ("cnss_cotisations", "Ce décret fixe les taux de cotisation en vigueur depuis le 11 août 2020 : le régime zone franche est aligné sur le régime général (21,7 %)."),
    64270: ("cnss_prestations_familiales", "Texte de base du régime des prestations familiales (1989) ; les montants ont pu être revalorisés depuis."),
    59680: ("cnss_retraite", "Régime général de retraite des salariés. L'OPS est l'actuelle CNSS. Modifiée notamment par les lois n° 58/AN/09, 121/AN/11 (article 72), 198/AN/13 (article 72 bis), 168/AN/17 (abrogation de l'article 102) et 163/AN/25 (article 81 : paiement mensuel des pensions)."),
    59678: ("cnss_retraite", "Modifiée par les lois n° 59/AN/09, 122/AN/10 et 38/AN/19."),
    64768: ("cnss_retraite", "Régime de retraite des fonctionnaires (Caisse nationale de retraites, aujourd'hui gérée par la CNSS). Modifiée notamment par les lois n° 122/AN/10, 200/AN/13, 38/AN/19 et 164/AN/24 (article 76 : paiement mensuel)."),
    64092: ("cnss_retraite", "Caisse nationale de retraites, aujourd'hui intégrée à la CNSS."),
    60625: ("cnss_retraite", None), 60626: ("cnss_retraite", None), 61040: ("cnss_retraite", None),
    61231: ("cnss_retraite", None), 61232: ("cnss_retraite", None), 61622: ("cnss_retraite", None),
    61624: ("cnss_retraite", None), 62106: ("cnss_retraite", None), 62110: ("cnss_retraite", None),
    62459: ("cnss_retraite", None), 62957: ("cnss_retraite", None),
    204616: ("cnss_retraite", "En vigueur depuis 2025 : pensions du régime général payées chaque mois."),
    204598: ("cnss_retraite", "En vigueur depuis 2025 : pensions des fonctionnaires (ex-CNR) payées chaque mois."),
    61789: ("cnss_assurance_maladie", "Modifiée par la loi n° 109/AN/15/7ème L."),
    62111: ("cnss_assurance_maladie", None),
    61843: ("cnss_assurance_maladie", "Modifié par le décret n° 2019-236/PR/MTRA."),
    61860: ("cnss_assurance_maladie", "Modifié par le décret n° 2019-237/PR/MTRA."),
    63000: ("cnss_assurance_maladie", None), 63001: ("cnss_assurance_maladie", None),
    210074: ("cnss_assurance_maladie", "Depuis janvier 2026, la CNSS gère aussi la couverture médicale des militaires (ex-Caisse militaire de prévoyance médicale)."),
    62078: ("protection_sociale_non_contributive", "Modifié par le décret n° 2017-096/PR/SEAS."),
    62470: ("protection_sociale_non_contributive", None),
    62542: ("protection_sociale_non_contributive", "Modifié par le décret n° 2020-137/PR/MASS."),
    63176: ("protection_sociale_non_contributive", None),
    62960: ("protection_sociale_non_contributive", None),
    211481: ("protection_sociale_non_contributive", None),
}

# Actualités dont le contenu reste utile (procédures, conventions, adresses, couverture) : indexées avec leur date.
# Les autres restent dans data_cnss/actualites.jsonl pour la future base « actualités ».
ACTUS_DURABLES = {
    "2016/10/13/structures-de-soins": "cnss_centres_de_soins",
    "2016/10/13/djibpharma": "cnss_centres_de_soins",
    "2016/12/04/contact-djibpharma": "cnss_centres_de_soins",
    "2016/10/13/le-service-immatriculation-de-la-cnss-demenage": "cnss_affiliation",
    "2016/10/14/l-assurance-maladie-dediee-aux-etudiants-est-prolongee": "cnss_assurance_maladie",
    "2016/11/07/personnes-aux-besoins-speciaux": "cnss_assurance_maladie",
    "2017/04/18/les-assures-de-la-cnss-sont-desormais-pris-en-charge-a-l-hopital-militaire-de-djibouti": "cnss_centres_de_soins",
    "2017/09/04/une-antenne-medicale-au-campus-universitaire-de-balbala": "cnss_centres_de_soins",
    "2017/10/04/des-services-sociaux-a-domicile-pour-les-retraites-alites": "cnss_retraite",
    "2017/11/29/controles-prestation-familiales": "cnss_prestations_familiales",
    "2018/03/14/contole-physique-des-retraites-percevant-la-pension-par-virement-bancaire": "cnss_retraite",
    "2018/06/04/les-proprietaires-de-taxis-et-les-bouchers-integrent-l-assurance": "cnss_assurance_maladie",
    "2018/07/18/les-services-sociaux-et-medicaux-a-domicile-pour-les-retraites-alites-gagnent-du-terrain": "cnss_retraite",
    "2018/10/28/appel-a-conventionnement-de-prestataires-de-soins": "cnss_centres_de_soins",
    "2018/12/23/le-gouvernement-propose-des-allegements-sur-les-conditions-d-acquisition-de-la-pension-des-retraites-aux-ayants-droit": "cnss_retraite",
    "2019/01/08/operation-de-bancarisation-des-retraites": "cnss_retraite",
    "2019/08/28/a-l-attention-des-affilies-de-la-caisse-nationale-de-securite-sociale": "cnss_prestations_familiales",
    "2020/09/13/a-l-attention-des-retraite-e-s-resident-e-s-a-l-etranger-2": "cnss_retraite",
    "2021/01/17/cnss-delocalisation-de-nos-services-destines-aux-entreprises": "cnss_cotisations",
    "2023/07/29/decouvrez-le-nouveau-carnet-de-sante-mere-enfant-de-la-cnss": "cnss_centres_de_soins",
    "2023/07/29/la-medecine-du-travail-a-gabode-4-dans-nos-noveaux-locaux": "cnss_centres_de_soins",
    "2023/07/29/vamed-et-la-cnss-sassocient-pour-un-partenariat-strategique": "cnss_centres_de_soins",
}

EXTERNES = {   # pages hors cnss.dj indexées (site officiel de l'hôpital Al-Shifa)
    "https://hopital-alshifa.dj/": "cnss_centres_de_soins",
    "https://hopital-alshifa.dj/patients/": "cnss_centres_de_soins",
    "https://hopital-alshifa.dj/contact/": "cnss_centres_de_soins",
}
PRESSE = [   # sources des fiches rédigées (non indexées telles quelles)
    "https://www.lanation.dj/inauguration-de-lhopital-al-shifa-un-tournant-decisif-pour-le-systeme-de-sante-djiboutien/",
    "https://www.lanation.dj/hopital-al-shifa-une-nouvelle-reference-medicale-ouvre-ses-portes-et-redessine-lavenir-de-la-sante/",
    "https://www.lanation.dj/nouvel-hopital-de-la-cnss-un-condense-technologique-au-service-de-la-population/",
    "https://www.lanation.dj/cnss-le-ministre-du-travail-reaffirme-le-role-strategique-de-la-protection-sociale-dans-la-cohesion-nationale/",
    "https://adi.dj/article/13603",
]


# ══════════════════════════════════════════════════════════════════════════════════════════
# COLLECT
# ══════════════════════════════════════════════════════════════════════════════════════════
def get_sur(url, essais=6, **kw):
    """get() avec davantage de tentatives (réseau instable) ; lève une erreur au lieu de renvoyer None."""
    for a in range(essais):
        r = get(url, **kw)
        if r is not None and r.status_code == 200:
            return r
        time.sleep(5 * (a + 1))
    raise RuntimeError(f"échec réseau persistant : {url}")


def wp_all(ep: str, fields: str) -> list:
    out, p = [], 1
    while True:
        r = get_sur(f"{API}/{ep}", params={"per_page": 100, "page": p, "_fields": fields})
        out += r.json()
        if p >= int(r.headers.get("x-wp-totalpages", 1)):
            break
        p += 1
    return out


def fichier_local(url: str) -> Path:
    return PDF_DIR / re.sub(r'[<>:"/\\|?*]', "_", unquote(Path(urlparse(url).path).name))


def telecharger(url: str, p: Path, essais: int = 30) -> bool:
    """Téléchargement reprenable (en-tête Range) : les gros PDF du site coupent souvent en cours de route."""
    part = p.with_name(p.name + ".part")
    for a in range(essais):
        deja = part.stat().st_size if part.exists() else 0
        try:
            r = requests.get(url, headers={**H, "Range": f"bytes={deja}-"} if deja else H, stream=True, timeout=120)
            if r.status_code == 416:   # déjà complet
                break
            if r.status_code not in (200, 206):
                time.sleep(5); continue
            mode = "ab" if r.status_code == 206 else "wb"
            total = int(r.headers.get("content-range", "/0").split("/")[-1] or 0) or int(r.headers.get("content-length", 0))
            with open(part, mode) as f:
                for bloc in r.iter_content(1 << 20):
                    f.write(bloc)
            if r.status_code == 200 or part.stat().st_size >= total:
                break
        except requests.RequestException:
            time.sleep(min(30, 3 * (a + 1)))
    else:
        return False
    part.replace(p)
    return p.suffix.lower() != ".pdf" or pdf_ok(p)


def pdf_ok(p: Path) -> bool:
    try:
        import fitz
        with fitz.open(p) as d:
            return d.page_count > 0
    except Exception:
        return False


def extraire(p: Path) -> str:
    ext = p.suffix.lower()
    if ext == ".pdf":
        import pdfplumber
        with pdfplumber.open(p) as d:
            return "\n".join((pg.extract_text() or "") for pg in d.pages)
    if ext == ".docx":
        import docx
        d = docx.Document(p)
        lignes = [x.text for x in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                lignes.append(" | ".join(dict.fromkeys(c.text.strip() for c in row.cells)))
        return "\n".join(lignes)
    if ext == ".xlsx":
        import openpyxl
        wb = openpyxl.load_workbook(p, data_only=True)
        lignes = []
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                cells = [str(c).strip() for c in row if c not in (None, "")]
                if cells:
                    lignes.append(" | ".join(cells))
        return "\n".join(lignes)
    return ""


def collect():
    DATA.mkdir(exist_ok=True); SCANS.mkdir(exist_ok=True); PDF_DIR.mkdir(exist_ok=True)
    col = {"date": TODAY}
    print("[1] API WordPress cnss.dj")
    cache = DATA / "raw" / "wp_api.json"   # copie de l'API ; supprimer le fichier pour forcer un nouvel appel
    if cache.exists():
        print(f"    copie locale de l'API ({fr(time.strftime('%Y-%m-%d', time.localtime(cache.stat().st_mtime)))})")
        wp = json.loads(cache.read_text(encoding="utf-8"))
    else:
        wp = {"pages": wp_all("pages", "id,link,title,content,modified"),
              "posts": wp_all("posts", "id,link,title,content,date,modified,categories"),
              "media": wp_all("media", "id,source_url,mime_type,title,date")}
        cache.parent.mkdir(exist_ok=True)
        cache.write_text(json.dumps(wp, ensure_ascii=False), encoding="utf-8")
    for p in wp["pages"] + wp["posts"]:
        p["slug"] = p["link"].rstrip("/").split("/")[-1] if p["link"].rstrip("/") != SITE else ""
    col["pages"], col["posts"] = wp["pages"], wp["posts"]
    col["media"] = [m for m in wp["media"] if not m["mime_type"].startswith("image")]
    print(f"    {len(col['pages'])} pages, {len(col['posts'])} articles, {len(col['media'])} documents")

    print("[2] Documents")
    urls = {fichier_local(m["source_url"]).name: m["source_url"] for m in col["media"]}
    col["docs"] = {}
    for nom in sorted(set(urls) | {p.name for p in PDF_DIR.iterdir() if p.suffix != ".part"}):
        p = PDF_DIR / nom
        url = urls.get(nom)
        if url and DOCS.get(nom, ("",))[0] != "differe" and (not p.exists() or (p.suffix.lower() == ".pdf" and not pdf_ok(p))):
            if telecharger(url, p):
                print(f"    téléchargé : {nom} ({p.stat().st_size // 1024} Ko)")
            else:
                print(f"    ! échec du téléchargement : {nom}")
        if not p.exists():
            continue
        try:
            texte = extraire(p)
        except Exception as e:
            texte = ""; print(f"    ! {nom} : {e}")
        col["docs"][nom] = {"url": url, "texte": texte}
        if DOCS.get(nom, ("",))[0] == "scan" and p.suffix.lower() == ".pdf" and pdf_ok(p):
            import fitz
            with fitz.open(p) as d:
                for i, pg in enumerate(d):
                    pg.get_pixmap(dpi=110).save(SCANS / f"{p.stem}_{i + 1}.png")
    inconnus = sorted(set(col["docs"]) - set(DOCS))
    if inconnus:
        print("    ! documents sans description dans DOCS :", inconnus)

    print("[3] Journal officiel")
    cache = DATA / "raw" / "jo_textes.json"
    col["jo"] = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    col["jo"] = {k: v for k, v in col["jo"].items() if int(k) in JO}
    for tid in JO:
        if str(tid) in col["jo"]:
            continue
        for a in range(6):
            try:
                col["jo"][str(tid)] = jo_text(tid); break
            except Exception:
                if a == 5:
                    raise
                time.sleep(5 * (a + 1))
    cache.write_text(json.dumps(col["jo"], ensure_ascii=False), encoding="utf-8")
    print(f"    {len(col['jo'])} textes")

    print("[4] Pages externes et presse")
    col["externes"], col["presse"] = {}, {}
    for u in EXTERNES:
        r = get(u)
        if r is not None and r.status_code == 200:
            t, x = page_text(r.text); col["externes"][u] = {"titre": t, "texte": x}
        else:
            print(f"    ! {u} : {r.status_code if r is not None else 'injoignable'}")
    for u in PRESSE:
        r = get(u)
        if r is not None and r.status_code == 200:
            t, x = page_text(r.text); col["presse"][u] = {"titre": t, "texte": x}
    COLLECT.write_text(json.dumps(col, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"OK → {COLLECT}")


# ══════════════════════════════════════════════════════════════════════════════════════════
# BUILD
# ══════════════════════════════════════════════════════════════════════════════════════════
def chunk(kind, key, i, document, *, theme, title, source, type_, url=None, extra=None) -> dict:
    p = {"document": document.strip(), "title": title, "source": source, "type": type_,
         "category": THEMES[theme], "original_id": f"cnss:{kind}:{key}:{i}", "theme": theme, "url": url,
         "chunk_index": i}
    if extra:
        p.update(extra)
    return S.normalize_payload(p, date=TODAY)


def decouper(texte: str, cible=330, max_=430) -> list[str]:
    """Découpe en morceaux de ~cible mots, aux sauts de ligne."""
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
    # fusionne un dernier morceau trop court avec le précédent
    if len(parts) > 1 and words(parts[-1]) < 60:
        dernier = parts.pop()
        parts[-1] += "\n" + dernier
    return [p for p in parts if words(p) >= 8]


def nettoyer_formulaire(t: str) -> str:
    t = re.sub(r"[.…_]{3,}", " … ", t)
    t = re.sub(r"(\|\s*_{0,2}\s*){3,}", " … ", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    return "\n".join(l.strip() for l in t.split("\n") if l.strip(" …|"))


def lire_md(p: Path) -> tuple[dict, str]:
    """Fichier .md avec en-tête « cle: valeur » jusqu'à la première ligne vide."""
    head, _, body = p.read_text(encoding="utf-8").partition("\n\n")
    meta = dict(l.split(":", 1) for l in head.splitlines() if ":" in l)
    return {k.strip(): v.strip() for k, v in meta.items()}, body.strip()


def build():
    col = json.loads(COLLECT.read_text(encoding="utf-8"))
    out, notes, stats = [], [], Counter()

    # 1. Pages du site
    for p in col["pages"]:
        slug = p["slug"] if p["link"].rstrip("/") != SITE else ""
        if slug not in PAGES:
            if slug not in PAGES_ECARTEES and words(html_to_text(p["content"]["rendered"])) > 0:
                notes.append(f"page non classée, écartée : {p['link']}")
            continue
        theme = PAGES[slug]
        titre = html_to_text(p["title"]["rendered"]) or "Accueil"
        texte = html_to_text(p["content"]["rendered"])
        if words(texte) < 20:
            notes.append(f"page vide : {p['link']}"); continue
        note = NOTES_PAGES.get(slug) or NOTES_PAGES.get(theme)
        head = (f"CNSS de Djibouti (Caisse nationale de sécurité sociale) — {titre}\n"
                f"Page du site officiel cnss.dj (dernière mise à jour de la page : {fr(p['modified'][:10])}, consultée le {TODAY_FR}).")
        if note:
            head += f"\n{note}"
        parts = decouper(texte)
        for i, part in enumerate(parts):
            out.append(chunk("page", slug or "accueil", i, f"{head}\n\n{part}", theme=theme, type_="page_web",
                             title=f"CNSS | {titre}" + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else ""),
                             source="cnss.dj", url=p["link"]))
            stats["page"] += 1

    # 2. Actualités → archive locale + chronologie indexée
    actus = []
    for p in sorted(col["posts"], key=lambda x: x["date"]):
        actus.append({"date": p["date"][:10], "titre": html_to_text(p["title"]["rendered"]), "url": p["link"],
                      "texte": html_to_text(p["content"]["rendered"])})
    ACTUS.write_text("\n".join(json.dumps(a, ensure_ascii=False) for a in actus), encoding="utf-8")
    for a in actus:
        cle = next((k for k in ACTUS_DURABLES if k in a["url"]), None)
        if not cle:
            continue
        texte = re.sub(r"\[/?pb_[^\]]*\]", " ", a["texte"])   # résidus de shortcodes de l'ancien thème
        head = (f"CNSS de Djibouti — {a['titre']}\nActualité publiée sur cnss.dj le {fr(a['date'])}. "
                f"Information datée : la situation a pu évoluer depuis.")
        slug = cle.split("/")[-1][:60]
        for i, part in enumerate(decouper(texte)):
            out.append(chunk("actu", slug, i, f"{head}\n\n{part}", theme=ACTUS_DURABLES[cle], type_="page_web",
                             title=f"CNSS | {a['titre'][:90]} ({fr(a['date'])})", source="cnss.dj", url=a["url"]))
            stats["actualite_utile"] += 1
    exclu = re.compile(r"recrutement|appel d.offres|^avis$|voeux|vœux|aid el|sponsorise", re.I)
    par_annee = defaultdict(list)
    for a in actus:
        if not exclu.search(a["titre"]):
            par_annee[a["date"][:4]].append(f"- {fr(a['date'])} : {a['titre']}")
    lignes = [f"{an}\n" + "\n".join(v) for an, v in sorted(par_annee.items())]
    head = ("CNSS de Djibouti — repères chronologiques tirés des actualités publiées sur cnss.dj (2016-2023). "
            "Ces informations sont datées : elles décrivent la situation à la date indiquée.")
    for i, part in enumerate(decouper("\n".join(lignes), cible=380)):
        out.append(chunk("chronologie", "actus", i, f"{head}\n\n{part}", theme="cnss_institution", type_="fiche_pratique",
                         title=f"CNSS | Chronologie des actualités ({i + 1})", source="cnss.dj",
                         url=SITE + "/actualites/"))
        stats["chronologie"] += 1

    # 3. Documents du site
    vus = {}
    for nom, d in sorted(col["docs"].items()):
        kind, titre, theme = DOCS.get(nom, ("ignore", "non décrit", None))
        if kind in ("ignore", "jo", "scan", "differe"):
            continue
        texte = d["texte"]
        if words(texte) < 30:
            notes.append(f"document sans texte exploitable : {nom}"); continue
        cle = re.sub(r"\W+", "", texte.lower())[:400]
        if cle in vus:
            notes.append(f"document identique à {vus[cle]} : {nom}"); continue
        vus[cle] = nom
        url = d["url"] or None
        if kind == "formulaire":
            corps = nettoyer_formulaire(texte)
            doc = (f"Formulaire CNSS : {titre}\n"
                   f"Formulaire officiel de la Caisse nationale de sécurité sociale de Djibouti"
                   + (f", téléchargeable sur {url}" if url else "") + ". Il se remplit puis se dépose à la CNSS "
                   f"(siège : boulevard de la République, Djibouti).\nContenu du formulaire :\n{corps}")
            parts = decouper(doc, cible=380)
            for i, part in enumerate(parts):
                out.append(chunk("formulaire", Path(nom).stem, i, part if i == 0 else f"Formulaire CNSS : {titre} (suite)\n{part}",
                                 theme="cnss_formulaires", type_="document_pdf", title=f"Formulaire CNSS | {titre}",
                                 source="cnss.dj", url=url, extra=None))
                stats["formulaire"] += 1
        else:
            head = f"CNSS de Djibouti — {titre}\nDocument publié sur cnss.dj" + (f" ({url})" if url else "") + "."
            if "zone_franche" in nom:
                head += (" Attention : ce tableau applique l'ancien taux zone franche de 16,2 % ; depuis le décret "
                         "n° 2020-208/PR/MTRA du 11 août 2020, le régime zone franche cotise comme le régime général (21,7 %).")
            parts = decouper(texte)
            for i, part in enumerate(parts):
                out.append(chunk("document", Path(nom).stem, i, f"{head}\n\n{part}", theme=theme, type_="document_pdf",
                                 title=f"CNSS | {titre}" + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else ""),
                                 source="cnss.dj", url=url))
                stats["document"] += 1

    # 4. Transcriptions de scans et fiches rédigées
    for dossier, type_, kind in ((DATA / "transcriptions", "document_pdf", "transcription"),
                                 (DATA / "fiches", "fiche_pratique", "fiche")):
        for f in sorted(dossier.glob("*.md")):
            meta, body = lire_md(f)
            parts = decouper(body, cible=380, max_=480)
            for i, part in enumerate(parts):
                doc = part if i == 0 else f"{meta['titre']} (suite)\n\n{part}"
                out.append(chunk(kind, f.stem, i, doc, theme=meta["theme"], type_=type_,
                                 title=meta["titre"] + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else ""),
                                 source=meta.get("source", "cnss.dj"), url=meta.get("url")))
                stats[kind] += 1

    # 5. Journal officiel
    for tid, (theme, note) in JO.items():
        t = col["jo"][str(tid)]
        head = f"{t['titre']} (Journal officiel de la République de Djibouti, publié le {fr(t['date'])})"
        if note:
            head += f"\n{note}"
        texte_jo = re.sub(r"(?m)^Art\.\s*(\d+\s*(?:er|bis|ter)?)\s*[:.]?\s*[‑\-–]?\s*", r"Article \1 : ", t["texte"])
        arts = split_articles(texte_jo, garder_hors=True)
        if not arts:
            groupes = [[("", "", p)] for p in decouper(t["texte"])]
            notes.append(f"JO {tid} : pas d'article détecté, découpage par paragraphes")
        else:
            groupes = group_articles(arts)
        for gi, g in enumerate(groupes):
            ctx, a0, a1 = g[0][0], g[0][1], g[-1][1]
            body = "\n".join(a[2] for a in g)
            doc = f"{head}\n{('[' + ctx + ']') if ctx else ''}\n\n{body}"
            ref = (f" | Art. {a0}" + (f" à {a1}" if a1 != a0 else "")) if a0 else ""
            out.append(chunk(f"jo{tid}", "texte", gi, doc, theme=theme, type_="loi_article",
                             title=f"{t['titre'][:110]}{ref}", source="journalofficiel.dj", url=t["link"],
                             extra={"loi": t["titre"], "contexte": ctx, "article_debut": a0, "article_fin": a1}))
            stats["jo"] += 1

    # 6. Pages externes (hôpital Al-Shifa)
    for u, theme in EXTERNES.items():
        e = col["externes"].get(u)
        if not e or words(e["texte"]) < 30:
            notes.append(f"page externe vide ou absente : {u}"); continue
        head = (f"Hôpital Al-Shifa (Djibouti, route de Venise) — {e['titre']}\nPage du site officiel hopital-alshifa.dj, "
                f"consultée le {TODAY_FR}. Hôpital financé par la CNSS, inauguré le 28 octobre 2025.")
        for i, part in enumerate(decouper(e["texte"])):
            out.append(chunk("externe", urlparse(u).path.strip("/") or "accueil", i, f"{head}\n\n{part}", theme=theme,
                             type_="page_web", title=f"Hôpital Al-Shifa | {e['titre'][:80]}", source="hopital-alshifa.dj", url=u))
            stats["externe"] += 1

    ids = Counter(c["original_id"] for c in out)
    dup = [k for k, v in ids.items() if v > 1]
    if dup:
        sys.exit(f"original_id en double : {dup[:5]}")
    CHUNKS.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in out), encoding="utf-8")

    th = Counter(c["theme"] for c in out)
    rep = [f"# Lot CNSS — {TODAY}", "",
           f"**{len(out)} fiches** : " + ", ".join(f"{k} {v}" for k, v in stats.most_common()), "",
           "| Thème | Fiches |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in th.most_common()]
    rep += ["", f"Actualités archivées (non indexées) : {len(actus)} → `{ACTUS.name}`", "", "## Points d'attention"]
    rep += [f"- {n}" for n in notes] or ["- aucun"]
    rep += ["", "## Documents écartés"] + [f"- {k} : {v[1]}" for k, v in DOCS.items() if v[0] in ("ignore", "jo", "scan", "differe")]
    rep += ["", "## Pages écartées"] + [f"- {k} : {v}" for k, v in PAGES_ECARTEES.items()]
    REPORT.write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(rep[:3 + len(th) + 3]))
    for n in notes:
        print("  !", n)


# ══════════════════════════════════════════════════════════════════════════════════════════
# COMPARE : ancienne base (242 fiches cnss.dj) vs nouveau lot
# ══════════════════════════════════════════════════════════════════════════════════════════
def _norm(s: str) -> list[str]:
    s = unicodedata.normalize("NFKD", s.replace("’", "'")).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", s)


def _shingles(tokens, n=4):
    return {" ".join(tokens[i:i + n]) for i in range(max(1, len(tokens) - n + 1))}


def compare():
    ancien = json.loads(ANCIEN.read_text(encoding="utf-8"))
    new = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines()]
    actus = [json.loads(l) for l in ACTUS.read_text(encoding="utf-8").splitlines()]
    kb = set().union(*(_shingles(_norm(c["document"])) for c in new))
    ar = set().union(*(_shingles(_norm(a["titre"] + " " + a["texte"])) for a in actus))

    def couverture(texte, ref):
        phrases = [p for p in re.split(r"(?<=[.!?;:])\s+|\n", texte) if len(_norm(p)) >= 6]
        tot = cov = 0; manquantes = []
        for p in phrases:
            sh = _shingles(_norm(p)); n = len(_norm(p)); tot += n
            r = len(sh & ref) / len(sh)
            if r >= 0.6:
                cov += n
            else:
                manquantes.append(p.strip())
        return (cov / tot if tot else 1.0), manquantes

    par_url = defaultdict(list)
    for c in ancien:
        par_url[c.get("url") or c.get("title")].append(c)
    lignes, detail, bilan = [], [], Counter()
    for url, cs in sorted(par_url.items()):
        texte = "\n".join(c["document"] for c in cs)
        ckb, manq = couverture(texte, kb)
        car, _ = couverture(texte, ar)
        if ckb >= 0.85:
            statut = "repris"
        elif car >= 0.85:
            statut = "actualité archivée"
        elif ckb + car >= 0.5:
            statut = "partiel"
        else:
            statut = "À EXAMINER"
        bilan[statut] += len(cs)
        lignes.append(f"| {statut} | {len(cs)} | {ckb:.0%} | {car:.0%} | {url} |")
        if statut in ("partiel", "À EXAMINER"):
            m2 = [p for p in manq if not (len(_shingles(_norm(p)) & ar) / len(_shingles(_norm(p))) >= 0.6)]
            if m2:
                detail.append(f"\n### {url}\n" + "\n".join(f"- {p[:300]}" for p in m2[:25]))
    rep = [f"# Comparaison ancienne base CNSS (242 fiches) / nouveau lot — {TODAY}", "",
           "Couverture = part des phrases de l'ancienne fiche retrouvées (≥ 60 % des 4-grammes) dans le nouveau lot "
           "indexé (« base ») ou dans l'archive locale des actualités (« archive »).", "",
           "**Bilan (fiches anciennes)** : " + ", ".join(f"{k} {v}" for k, v in bilan.most_common()), "",
           "| Statut | Fiches | Base | Archive | URL |", "|---|---:|---:|---:|---|"] + lignes
    rep += ["", "## Phrases absentes de la base et de l'archive (pages partielles ou à examiner)"] + detail
    COMPARE.write_text("\n".join(rep), encoding="utf-8")
    print("Bilan :", dict(bilan)); print(f"→ {COMPARE}")


# ══════════════════════════════════════════════════════════════════════════════════════════
# INGEST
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
        "lot précédent (thèmes CNSS)": Filter(must=[FieldCondition(key="theme", match=MatchAny(any=list(THEMES)))]),
        "anciennes fiches cnss.dj (avril)": Filter(must=[FieldCondition(key="source", match=MatchValue(value="cnss.dj"))]),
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
        for a in range(4):
            r = requests.post("https://api.jina.ai/v1/embeddings", headers={"Authorization": f"Bearer {os.environ['JINA_API_KEY']}"},
                              json={"model": "jina-embeddings-v3", "input": [b["document"] for b in batch],
                                    "task": "retrieval.passage"}, timeout=90)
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
        print(f"  {min(i + 32, len(chunks))}/{len(chunks)}")
    print(f"TERMINÉ | base : {before} → {c.get_collection(COL).points_count} points | {tokens} tokens Jina")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etape", choices=["collect", "build", "compare", "ingest"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"collect": collect, "build": build, "compare": compare}.get(a.etape, lambda: ingest(a.dry_run))()
