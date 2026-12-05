# -*- coding: utf-8 -*-
"""
scraper_egouv.py — lot « catalogue des démarches egouv.dj » (créé le 02/12/2026).

Le nouveau portail egouv.dj publie un catalogue de 433 démarches (PROC-1 à PROC-4xx), une page par démarche :
ministère, service compétent, description, pièces à fournir, bénéficiaires, frais, base juridique, délai, guichet.
Collecte : data_egouv/raw/services.json (pages téléchargées le 02/12/2026, toutes en statut 200).

Les 94 fiches egouv déjà en base (ancien portail, adresses « sousmenu_selected_article ») sont CONSERVÉES : elles
donnent des explications rédigées et les horaires, que le nouveau catalogue n'a pas ; le nouveau catalogue donne
le guichet, le délai et la référence PROC que l'ancien n'avait pas.

Étapes
  python scraper_egouv.py build
  python scraper_egouv.py ingest [--dry-run]
"""
from __future__ import annotations

import argparse, json, re, sys
from collections import Counter
from pathlib import Path

import lot_commun as L
from scraper_cnss import decouper

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data_egouv"
CHUNKS = DATA / "chunks.jsonl"
REPORT = DATA / "rapport.md"
PREFIX = "egouv"

# ministère -> (thème, catégorie)
MINISTERES = {
    "Ministère du Budget": ("egouv_budget_impots", "economie"),
    "Ministère de l'Agriculture, de l'Eau, de la Pêche et de l'Élevage (MAEPE-RH)": ("egouv_agriculture_eau", "economie"),
    "Ministère de la Santé": ("egouv_sante", "sante"),
    "Ministère de l'Intérieur": ("egouv_etat_civil_identite", "etat_civil"),
    "Ministère de la Ville, de l'Urbanisme et de l'Habitat": ("egouv_urbanisme_habitat", "urbanisme"),
    "Ministère du Commerce et du Tourisme": ("egouv_commerce_tourisme", "economie"),
    "Ministère du Travail chargé de la Formalisation et de la Protection Sociale": ("egouv_travail", "travail"),
    "Ministère de la Communication, chargé des Postes et des Télécommunications": ("egouv_communication", "numerique"),
    "Secrétariat d'État des Sports": ("egouv_sports_jeunesse", "culture"),
    "Secrétariat d'État chargé des Investissements et du Développement du Secteur Privé": ("egouv_investissement", "economie"),
    "Ministère des Affaires Étrangères et de la Coopération Internationale": ("egouv_affaires_etrangeres", "administration"),
    "Ministère de l'Éducation Nationale et de la Formation Professionnelle": ("egouv_education", "education"),
    "Ministère de l'Infrastructure et de l'Équipement": ("egouv_infrastructure", "urbanisme"),
    "Ministère de l'Énergie chargé des Ressources Naturelles": ("egouv_energie", "energie"),
    "Ministère de la Justice et des Affaires Pénitentiaires, chargé des Droits de l'Homme": ("egouv_justice", "juridique"),
    "Ministère Délégué chargé de la Décentralisation": ("egouv_decentralisation", "administration"),
    "Présidence de la République / Action Sociale": ("egouv_social", "protection_sociale"),
    "Ministère de l'Enseignement Supérieur et de la Recherche": ("egouv_education", "education"),
    "Ministère des Affaires Sociales et des Solidarités": ("egouv_social", "protection_sociale"),
    "Ministère de la Défense, chargé des relations avec le Parlement": ("egouv_social", "protection_sociale"),
    "Ministère de la Jeunesse et de la Culture": ("egouv_sports_jeunesse", "culture"),
    "Ministère de la Femme et de la Famille": ("egouv_social", "protection_sociale"),
    "Ministère de l'Économie, des Finances chargé de l'Industrie": ("egouv_investissement", "economie"),
    "Ministère des Affaires Musulmanes et des Biens Wakfs": ("egouv_affaires_musulmanes", "culture"),
    "Ministère de l'Environnement et du Développement Durable": ("egouv_environnement", "reglementation"),
}
# démarches rattachées à une piste précise, quel que soit le ministère
PROC_THEME = {
    **{p: ("egouv_transport", "transport") for p in ("PROC-4", "PROC-16", "PROC-17", "PROC-18", "PROC-19",
                                                       "PROC-207", "PROC-208", "PROC-209", "PROC-210", "PROC-389", "PROC-390")},
    **{p: ("egouv_securite", "securite") for p in ("PROC-30", "PROC-3")},
}
THEMES = sorted({v[0] for v in MINISTERES.values()} | {v[0] for v in PROC_THEME.values()})

RUBRIQUES = {   # intitulé sur la page -> libellé dans la fiche
    "Description & Objet de la démarche": "Objet",
    "Tarifs & Frais Administratifs Officiels": "Tarifs",
    "Conditions d'obtention & Pièces à fournir": "Pièces à fournir et conditions",
    "Bénéficiaires & Conditions d'Éligibilité": "Bénéficiaires",
    "Frais Administratifs Officiels": "Frais",
    "Frais Administratifs": "Frais",
    "Délai de délivrance": "Délai de délivrance",
    "Mode d'obtention": "Mode d'obtention",
    "Guichet": "Guichet",
}
JETER = {"Imprimer la fiche officielle", "Retour au catalogue", "/", "Démarche au Guichet Physique", "🏛️ GUICHET PHYSIQUE",
         "Rendez-vous auprès des guichets de l'institution avec les pièces justificatives exigées.", "Consulter le barème complet",
         "↓", "✓", "Institution compétente :", "📍 Djibouti-Ville, République de Djibouti",
         "Détail exhaustif des tarifs fixé par les textes officiels"}
BRUIT = {"ou destinataires du", "services / Conditions", "d’éligibilité", "Procédure officielle gratuite",
         "Tarif légal fixé par l'État", "Barème officiel en vigueur"}
EMOJI = re.compile(r"^[\W\d_]{0,3}$")   # lignes d'icône seules (🏛️, 📝, …) ou vides


def joindre(lignes: list[str]) -> str:
    """Recolle les retours à la ligne du PDF/HTML ; garde les puces et les lignes qui commencent une phrase."""
    out = []
    for l in lignes:
        if out and not re.match(r"^(\s*[-•▪●]|\d+[.)]\s|[A-ZÉÈ][^ ]* ?:)", l) and not out[-1].endswith((".", ":", ";")):
            out[-1] += " " + l
        else:
            out.append(l)
    return "\n".join(out)


def parser(v: dict) -> dict:
    t = v["texte"]
    if "Démarches associées" in t:
        t = t[:t.index("Démarches associées")]
    lignes = [l.strip() for l in t.split("\n")]
    # en-tête : ministère / PROC / type / titre / service
    i_titre = next(i for i, l in enumerate(lignes) if l.startswith("DÉMARCHE ")) + 1
    while lignes[i_titre] in JETER or EMOJI.match(lignes[i_titre]):
        i_titre += 1
    titre = lignes[i_titre]
    j = i_titre + 1
    while j < len(lignes) and EMOJI.match(lignes[j]):
        j += 1
    service = lignes[j]
    typ = next(l for l in lignes if l.startswith("DÉMARCHE "))
    sections, cur = {}, None
    for l in lignes[j + 1:]:
        if l in JETER or EMOJI.match(l):
            continue
        if l in RUBRIQUES:
            cur = RUBRIQUES[l]; sections.setdefault(cur, []); continue
        if cur:
            sections[cur].append(l)
    base = []
    for k, ls in sections.items():
        garde = []
        for l in ls:
            if l in BRUIT:
                continue
            m = re.match(r"^Base juridique\s*:?\s*(.*)$", l)
            if m:
                if m.group(1) and m.group(1).rstrip(".") not in ("Aucune", "Aucun", "Néant", "N/A"):
                    base.append(m.group(1))
                continue
            garde.append(l)
        sections[k] = garde
    sec = {k: joindre(v_) for k, v_ in sections.items() if v_}
    if "Guichet" in sections and sections["Guichet"]:   # répété en fin de page sous « Institution compétente »
        sec["Guichet"] = sections["Guichet"][0]
    if base:
        sec["Base juridique"] = " ".join(base)
    return {"titre": titre, "service": service, "type": typ, "sections": sec}


def build():
    d = json.loads((DATA / "raw" / "services.json").read_text(encoding="utf-8"))
    out, notes, th = [], [], Counter()
    for v in sorted(d.values(), key=lambda v: int(v["proc"].split("-")[1])):
        p = parser(v)
        if p["titre"] == "Description du service":   # page de services internes à l'administration (G2G)
            notes.append(f"{v['proc']} ({v['ministere']}) : services internes entre administrations, non indexé"); continue
        theme, cat = PROC_THEME.get(v["proc"]) or MINISTERES[v["ministere"]]
        public = "particuliers (démarche citoyenne)" if "G2C" in p["type"] else "entreprises et professionnels (démarche professionnelle)"
        sec = p["sections"]
        corps = [f"Démarche administrative : {p['titre']}",
                 f"Référence {v['proc']} du catalogue officiel des démarches egouv.dj — {v['ministere']}.",
                 f"Service compétent : {p['service']}. Public : {public}."]
        for k in ("Objet", "Pièces à fournir et conditions", "Bénéficiaires", "Tarifs", "Frais", "Base juridique",
                  "Délai de délivrance", "Mode d'obtention", "Guichet"):
            if k in sec:
                corps.append(f"{k} : {sec[k]}")
        if sec.get("Mode d'obtention", "").startswith("Guichet"):
            corps.append(f"Où s'adresser : se présenter au guichet de {sec.get('Guichet', p['service'])} (Djibouti-Ville) avec les pièces justificatives.")
        texte = "\n".join(corps)
        parts = decouper(texte, cible=400, max_=500) if L.words(texte) > 500 else [texte]
        for i, part in enumerate(parts):
            doc = part if i == 0 else f"Démarche administrative : {p['titre']} ({v['proc']}, suite)\n\n{part}"
            out.append(L.fiche(PREFIX, "proc", v["proc"], i, doc, theme=theme, category=cat, type_="page_web", source="egouv.dj",
                               url=v["url"], title=f"{p['titre'][:100]} ({v['proc']})" + (f" ({i + 1}/{len(parts)})" if len(parts) > 1 else "")))
            th[theme] += 1
    L.verifier_ids(out)
    CHUNKS.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in out), encoding="utf-8")
    rep = [f"# Lot egouv.dj (catalogue des démarches) — {L.TODAY}", "", f"**{len(out)} fiches** issues de {len(d)} pages.", "",
           "| Thème | Fiches |", "|---|---:|"] + [f"| {k} | {n} |" for k, n in th.most_common()]
    rep += ["", "## Points d'attention"] + [f"- {n}" for n in notes]
    rep += ["- les 94 fiches de l'ancien portail egouv (sans thème) sont conservées : contenu complémentaire (explications, horaires)."]
    REPORT.write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(rep))


def ingest(dry_run):
    from qdrant_client.models import FieldCondition, Filter, MatchAny
    chunks = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines()]
    L.ingest(chunks, {"lot précédent (thèmes egouv_*)": Filter(must=[FieldCondition(key="theme", match=MatchAny(any=THEMES))])}, dry_run)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etape", choices=["build", "ingest"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    build() if a.etape == "build" else ingest(a.dry_run)
