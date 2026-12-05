# -*- coding: utf-8 -*-
"""
generer_demarches_app.py — catalogue de la page « Démarches » de l'app (créé le 05/12/2026).

Fusionne deux sources, sans en perdre aucune :
  1. les 46 fiches rédigées de l'ANCIEN portail egouv (explications, horaires des guichets) —
     conservées telles quelles, elles sont déjà dans assets/data/demarches_catalog.json ;
  2. les 432 fiches du NOUVEAU catalogue officiel (PROC-1 à PROC-433), collectées le 02/12/2026
     dans data_egouv/raw/services.json. Elles apportent la référence PROC, le guichet, le délai,
     les frais et la base juridique, que l'ancien portail n'avait pas.

Rien n'est inventé : chaque champ de la fiche sort d'une rubrique de la page officielle. Les
« étapes » sont dérivées des rubriques de la page (pièces, mode d'obtention, frais, délai) et de
rien d'autre — le portail ne publie pas de déroulé.

Les deux sources décrivent parfois la même démarche. On ne déduplique pas automatiquement : les
fiches de l'ancien portail sont plus explicatives, celles du nouveau plus précises sur le guichet.
Les doublons évidents (même titre normalisé) sont signalés dans le rapport pour arbitrage humain.

    amiin_env/Scripts/python.exe tools/generer_demarches_app.py [--dry-run]

Sortie : amiin_app_flutter/assets/data/demarches_catalog.json (le même fichier est lu par le
serveur, voir _DEMARCHES_CATALOG_PATH dans amiin_api.py — penser à relancer Render).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from scraper_egouv import (BRUIT, EMOJI, JETER, MINISTERES, PROC_THEME,  # noqa: E402
                           RUBRIQUES, parser)

ROOT = Path(__file__).resolve().parent.parent
SERVICES = ROOT / "data_egouv" / "raw" / "services.json"
CATALOG = ROOT / "amiin_app_flutter" / "assets" / "data" / "demarches_catalog.json"
REPORT = ROOT / "data_egouv" / "rapport_catalogue_app.md"

# Les identifiants de l'ancien portail vont de 86 à 180 : ceux du nouveau catalogue partent de
# 100 000 pour qu'aucune collision ne soit possible, et que l'origine d'une fiche se lise dans son
# identifiant (`egouv_100045` = PROC-45).
ID_BASE = 100_000

# Thème du lot egouv (scraper_egouv.MINISTERES) -> catégorie de la page Démarches.
# Les libellés sont EXACTEMENT ceux attendus par _mapCategoryFromLabel (demarches_service.dart)
# et par _CATALOG_CATEGORY_ORDER (amiin_api.py).
THEME_CATEGORIE = {
    "egouv_etat_civil_identite":  "Identité - Famille",
    "egouv_decentralisation":     "Identité - Famille",
    "egouv_sante":                "Santé et Social",
    "egouv_social":               "Santé et Social",
    "egouv_education":            "Éducation",
    "egouv_urbanisme_habitat":    "Habitat - Logement",
    "egouv_infrastructure":       "Habitat - Logement",
    "egouv_transport":            "Transport",
    "egouv_justice":              "Justice",
    "egouv_budget_impots":        "Économie et Finance",
    "egouv_commerce_tourisme":    "Économie et Finance",
    "egouv_investissement":       "Économie et Finance",
    "egouv_travail":              "Travail & Emploi",
    "egouv_affaires_etrangeres":  "Étrangers",
    "egouv_sports_jeunesse":      "Sport & Jeunesse",
    "egouv_affaires_musulmanes":  "Loisirs et Cultures",
    "egouv_agriculture_eau":      "Agriculture & Environnement",
    "egouv_environnement":        "Agriculture & Environnement",
    "egouv_energie":              "Énergie - Eau",
    "egouv_communication":        "Numérique & Communication",
    "egouv_securite":             "Sécurité",
}

# Le ministère ne suffit pas toujours : l'eau potable et l'électricité relèvent du MAEPE-RH et du
# ministère de l'Énergie, mais l'utilisateur les cherche dans « Énergie - Eau ». De même, un visa
# ou un titre de séjour se cherche dans « Étrangers », quel que soit le ministère émetteur.
TITRE_CATEGORIE = [
    (r"\beau potable\b|\bonead\b|\bassainissement\b|\bbranchement d'eau\b", "Énergie - Eau"),
    (r"\bélectricit|\bedd\b|\bcompteur\b", "Énergie - Eau"),
    (r"\bvisa\b|titre de séjour|carte de séjour|\bréfugié|\bapatride\b|naturalisation",
     "Étrangers"),
    (r"permis de conduire|carte gris|immatriculation d'un véhicule|visite technique",
     "Transport"),
    (r"casier judiciaire|certificat de nationalité", "Justice"),
]

# Les frais annoncés « gratuit » ne doivent pas se lire comme un montant manquant.
GRATUIT = re.compile(r"\bgratuit|\bsans frais\b|\bnéant\b|\baucun frais\b", re.I)
# « Aucune pièce spécifique » : le portail le dit explicitement, ce n'est pas une condition.
AUCUNE_PIECE = re.compile(r"aucune?\s+pi[eè]ce", re.I)
VIDE = {"", "-", "—", "n/a", "na", "néant", "aucune", "aucun", "non spécifié", "non spécifié."}

# Le HTML du portail laisse parfois une apostrophe ou un guillemet devant le tiret
# (« '- Carte d'identité ») : sans cette tolérance, la première pièce de la liste est perdue.
PUCE = re.compile(r"^\s*['\"’‘«]?\s*[-•▪●*]\s+")
OUVERTURE_CONDITION = re.compile(
    r"^(si\b|pour\b|lorsqu|en cas\b|dans le cas\b|au cas\b|le demandeur\b|la demande\b"
    r"|l[’']usager\b|il faut\b|être\b|avoir\b|toute personne\b|tout\b|avant\b|après\b"
    r"|seuls?\b|cette\b|ce\b|les conditions\b|nb\b|remarque\b|attention\b)")
OBLIGATION = re.compile(r"\b(doit|doivent|devra|devront|est obligatoire|sont obligatoires"
                        r"|faut|prévu par|conformément)\b")


def _texte(s: str | None) -> str:
    """Normalise un champ : espaces recollés, valeurs creuses ramenées à une chaîne vide."""
    if not s:
        return ""
    t = " ".join(s.split()).strip()
    return "" if t.lower().rstrip(".") in VIDE else t


def rubriques_lignes(v: dict) -> dict[str, list[str]]:
    """Rubriques de la page, LIGNE PAR LIGNE.

    `scraper_egouv.parser` recolle les lignes (`joindre`) pour produire un texte indexable ;
    ce faisant il soude un intitulé de cas à la pièce qui le suit (« Pour une personne de
    nationalité Djiboutienne - Carte d'identité »). La fiche de l'app a besoin de la liste
    telle quelle, avec ses cas particuliers : on reprend donc le découpage en rubriques sans
    l'étape de recollage, en réutilisant les constantes du scraper.
    """
    t = v["texte"]
    if "Démarches associées" in t:
        t = t[:t.index("Démarches associées")]
    lignes = [l.strip() for l in t.split("\n")]
    i = next(i for i, l in enumerate(lignes) if l.startswith("DÉMARCHE "))
    sections: dict[str, list[str]] = {}
    courante = None
    for l in lignes[i + 1:]:
        if l in JETER or l in BRUIT or EMOJI.match(l):
            continue
        if l in RUBRIQUES:
            courante = RUBRIQUES[l]
            sections.setdefault(courante, [])
            continue
        if courante and not re.match(r"^Base juridique\s*:?", l):
            sections[courante].append(l)
    return sections


def _est_condition(ligne: str) -> bool:
    """Une ligne de la rubrique « Pièces » est-elle une condition plutôt qu'une pièce ?

    Le portail mélange les deux dans une seule rubrique, et ne met pas toujours de puces
    (« Fiche de sortie de l'hôpital » et « Si l'un des parents est décédé, présenter l'acte
    de décès » se suivent sans marqueur). Une pièce est un groupe nominal court ; une
    condition est une phrase, reconnaissable à son ouverture conditionnelle, à un verbe
    d'obligation, ou à sa longueur.
    """
    bas = ligne.lower()
    if OUVERTURE_CONDITION.match(bas) or OBLIGATION.search(bas):
        return True
    # Deux phrases ou plus, ou une ligne longue : c'est une explication, pas un intitulé.
    return len(ligne) > 120 or len(re.findall(r"[.!?]\s+\S", ligne)) >= 1


def _pieces(lignes: list[str]) -> tuple[list[dict | str], str]:
    """Sépare la rubrique « Pièces à fournir » en (pièces, conditions).

    Une ligne à puce est toujours une pièce. Dans une rubrique À PUCES, une ligne sans puce
    est un intitulé de cas (« Pour une personne de nationalité étrangère ») et devient le
    `cas` des pièces qui suivent — l'app les regroupe sous cet intitulé. Dans une rubrique
    SANS puces, chaque ligne est classée pièce ou condition par `_est_condition`.
    """
    a_puces = any(PUCE.match(l) for l in lignes)
    groupes: list[tuple[str, list[str]]] = []
    conditions: list[str] = []
    cas = ""

    def ajouter(piece: str) -> None:
        if not groupes or groupes[-1][0] != cas:
            groupes.append((cas, []))
        groupes[-1][1].append(piece)

    for ligne in lignes:
        ligne = ligne.strip()
        if not ligne:
            continue
        if PUCE.match(ligne):
            piece = _texte(PUCE.sub("", ligne))
            if piece:
                ajouter(piece)
        elif a_puces:
            # Dans une rubrique à puces, une ligne nue introduit presque toujours un cas
            # (« Pour une personne de nationalité étrangère »). Seule une vraie phrase
            # d'obligation ou une ligne longue est reclassée en condition.
            if OBLIGATION.search(ligne.lower()) or len(ligne) > 120:
                conditions.append(_texte(ligne))
            else:
                cas = _texte(ligne)
        else:
            texte = _texte(ligne)
            if not texte or AUCUNE_PIECE.search(texte):
                continue
            if _est_condition(texte):
                conditions.append(texte)
            else:
                ajouter(texte)

    pieces: list[dict | str] = []
    for intitule, docs in groupes:
        # Un intitulé de cas unique n'apporte rien : la pièce reste une chaîne simple.
        if intitule and len(groupes) > 1:
            pieces.append({"cas": intitule, "documents": docs})
        else:
            pieces.extend(docs)
    return pieces, _texte(" ".join(conditions))


def _noms_pieces(pieces: list[dict | str]) -> list[str]:
    """Aplatit les pièces (avec ou sans cas) en une liste de libellés."""
    out: list[str] = []
    for p in pieces:
        if isinstance(p, dict):
            out.extend(p["documents"])
        else:
            out.append(p)
    return out


def _frais(sec: dict) -> str:
    """Frais officiels, débarrassés de l'en-tête décoratif du portail.

    Les pages préfixent le montant par « Barème officiel » ou « Tarif officiel » ; gardé tel
    quel, l'app afficherait « Barème officiel 1 Timbre de 1000 FDJ » comme coût.
    """
    brut = _texte(sec.get("Frais")) or _texte(sec.get("Tarifs"))
    nettoye = re.sub(r"^(bar[eè]me|tarifs?)\s+officiels?\s*:?\s*", "", brut, flags=re.I)
    # « Barème officiel » seul est une information : on ne le vide pas pour rien.
    return nettoye or brut


def _categorie(proc: str, ministere: str, titre: str) -> str:
    bas = titre.lower()
    for motif, cat in TITRE_CATEGORIE:
        if re.search(motif, bas):
            return cat
    theme = (PROC_THEME.get(proc) or MINISTERES[ministere])[0]
    return THEME_CATEGORIE[theme]


def _etapes(sec: dict, pieces: list[str], service: str, cout: str, delai: str) -> list[dict]:
    """Déroulé reconstitué À PARTIR DES SEULES RUBRIQUES de la page officielle.

    Le portail ne publie pas d'étapes : on n'en invente donc aucune, on ne fait que remettre
    dans l'ordre ce que la fiche dit déjà (réunir les pièces, se présenter, payer, retirer).
    Les étapes sans source sur la page sont omises.
    """
    guichet = _texte(sec.get("Guichet")) or service
    mode = _texte(sec.get("Mode d'obtention"))
    base = _texte(sec.get("Base juridique"))

    etapes: list[dict] = []
    if pieces:
        etapes.append({
            "titre": "Réunir les pièces à fournir",
            "description": "Rassembler les {} pièce{} demandée{} : {}.".format(
                len(pieces), "s" if len(pieces) > 1 else "",
                "s" if len(pieces) > 1 else "",
                " ; ".join(x.rstrip(" .") for x in pieces)),
            "conseil": "La liste complète est cochable dans l'onglet « Pièces » de cette fiche.",
        })

    en_ligne = "ligne" in mode.lower() or "télé" in mode.lower()
    if en_ligne:
        etapes.append({
            "titre": "Déposer la demande en ligne",
            "description": f"Mode d'obtention indiqué par le portail : {mode}.",
            "lieu": guichet,
        })
    else:
        etapes.append({
            "titre": "Se présenter au guichet",
            "description": f"Se rendre à {guichet} avec les pièces justificatives."
                           + (f" Mode d'obtention : {mode}." if mode else ""),
            "lieu": guichet,
            "conseil": base or None,
        })

    if cout and not GRATUIT.search(cout):
        etapes.append({
            "titre": "Régler les frais",
            "description": f"Frais officiels : {cout}.",
            "lieu": guichet,
        })

    etapes.append({
        "titre": "Retirer le document",
        "description": "Récupérer le document auprès du service compétent."
                       + (f" Délai de délivrance annoncé : {delai}." if delai else ""),
        "lieu": guichet,
    })
    return [{k: v for k, v in e.items() if v} for e in etapes]


def _cle(titre: str) -> str:
    """Clé de rapprochement entre les deux portails : titre sans accents ni mots vides."""
    t = unicodedata.normalize("NFKD", titre.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"\b(demande|d'une?|d'un|de|du|des|la|le|les|l|pour|en|a|au|aux)\b", " ", t)
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", t).split())


def fiche_proc(v: dict) -> dict | None:
    p = parser(v)
    if p["titre"] == "Description du service":  # page de services internes (G2G), sans intérêt citoyen
        return None
    sec = p["sections"]
    numero = int(v["proc"].split("-")[1])
    pieces, conditions = _pieces(rubriques_lignes(v).get("Pièces à fournir et conditions", []))
    cout = _frais(sec)
    delai = _texte(sec.get("Délai de délivrance"))
    base = _texte(sec.get("Base juridique"))
    objet = _texte(sec.get("Objet"))
    public = ("particuliers" if "G2C" in p["type"]
              else "entreprises et professionnels")

    return {
        "id": ID_BASE + numero,
        "proc": v["proc"],
        "url": v["url"],
        "title": p["titre"],
        "category": _categorie(v["proc"], v["ministere"], p["titre"]),
        "type": "démarche",
        "description": objet or f"Démarche officielle « {p['titre']} » ouverte aux {public}.",
        "beneficiaires": _texte(sec.get("Bénéficiaires")),
        # La base juridique rejoint les conditions : c'est ce qui rend la démarche opposable,
        # et le modèle Demarche de l'app n'a pas de champ dédié.
        "conditions": " ".join(x for x in (conditions, base and f"Base juridique : {base}") if x),
        "pieces_justificatives": pieces,
        "etapes": _etapes(sec, _noms_pieces(pieces), p["service"], cout, delai),
        "delai": delai,
        "cout": cout,
        "organisme": {
            "nom": _texte(sec.get("Guichet")) or _texte(p["service"]),
            "adresse": "Djibouti-ville",
            "contact": "",
            "horaires": "",
        },
        "resultat": "",
        "source": f"Catalogue officiel egouv.dj — {v['proc']}, {v['ministere']}",
    }


def main(dry_run: bool) -> None:
    anciennes = json.loads(CATALOG.read_text(encoding="utf-8"))
    anciennes = [d for d in anciennes if d["id"] < ID_BASE]  # relance idempotente
    services = json.loads(SERVICES.read_text(encoding="utf-8"))

    nouvelles, ignorees = [], []
    for v in sorted(services.values(), key=lambda v: int(v["proc"].split("-")[1])):
        fiche = fiche_proc(v)
        if fiche is None:
            ignorees.append(f"{v['proc']} ({v['ministere']}) : page de services entre "
                            f"administrations, sans démarche citoyenne")
            continue
        nouvelles.append(fiche)

    cles_anciennes = {_cle(d["title"]): d["id"] for d in anciennes}
    doublons = [(d["proc"], d["title"], cles_anciennes[_cle(d["title"])])
                for d in nouvelles if _cle(d["title"]) in cles_anciennes]

    total = anciennes + nouvelles
    assert len({d["id"] for d in total}) == len(total), "identifiant en double"

    cats = Counter(d["category"] for d in total)
    sans_pieces = sum(1 for d in nouvelles if not d["pieces_justificatives"])
    sans_delai = sum(1 for d in nouvelles if not d["delai"])
    sans_cout = sum(1 for d in nouvelles if not d["cout"])

    rapport = [
        f"# Catalogue de la page Démarches — {len(total)} fiches", "",
        f"- {len(anciennes)} fiches rédigées (ancien portail egouv, conservées)",
        f"- {len(nouvelles)} fiches du catalogue officiel PROC (collecte du 02/12/2026)",
        f"- {len(ignorees)} pages écartées (services entre administrations)", "",
        "| Catégorie | Fiches |", "|---|---:|",
        *[f"| {c} | {n} |" for c, n in cats.most_common()],
        "", "## Complétude des fiches PROC",
        f"- sans pièces listées : {sans_pieces} / {len(nouvelles)}",
        f"- sans délai annoncé : {sans_delai} / {len(nouvelles)}",
        f"- sans frais annoncés : {sans_cout} / {len(nouvelles)}",
        "", "## Doublons probables entre les deux portails",
        "Les deux fiches sont conservées : l'ancienne explique et donne les horaires, la "
        "nouvelle donne le guichet, le délai et la référence PROC. À arbitrer à la main.",
        "",
    ]
    rapport += ([f"- {proc} « {titre} » ≈ egouv_{ancien}" for proc, titre, ancien in doublons]
                or ["- aucun"])
    rapport += ["", "## Pages écartées", *[f"- {n}" for n in ignorees]]
    texte = "\n".join(rapport)

    if dry_run:
        print(texte)
        print("\n[--dry-run] rien n'a été écrit.")
        return

    CATALOG.write_text(json.dumps(total, ensure_ascii=False, indent=1), encoding="utf-8")
    REPORT.write_text(texte, encoding="utf-8")
    print(texte)
    print(f"\nÉcrit : {CATALOG} ({CATALOG.stat().st_size // 1024} Kio)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    main(ap.parse_args().dry_run)
