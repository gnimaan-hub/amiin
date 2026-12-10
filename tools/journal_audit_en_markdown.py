"""Convertit le journal de suivi RAG (doc Claude) en Markdown versionne.

Le journal de l'audit vit dans un doc Claude, « Amiin — journal de suivi RAG » :
https://claude.ai/artifact/MfZiu6ePWU2qro2RgSQ37R

Le doc reste la source : c'est la qu'on l'ecrit, avec ses menus de statut. Mais un
doc hors du depot n'est pas sauvegarde, pas diffable et pas lisible hors ligne.
Ce script en depose une copie fidele dans JOURNAL_AUDIT_RAG.md.

Mode d'emploi, en deux temps, parce qu'un script n'a pas acces au connecteur Docs :

1. Dans Claude Code, lire le doc. Le resultat etant volumineux, il est enregistre
   automatiquement dans un fichier du dossier `tool-results` de la session :

       read( ref = {"object": "node", "id": "156f3e95-edd8"},
             container = {"kind": "project", "id": "a75933cc-e159-487a-83e3-cd4003e1e7c4"} )

2. Passer ce fichier ici :

       python tools/journal_audit_en_markdown.py <fichier> [-s JOURNAL_AUDIT_RAG.md]

L'entree accepte trois formes : le JSON renvoye par l'outil `read` (une ligne,
suivie eventuellement d'autres lignes que l'on ignore), le meme JSON enregistre
tel quel, ou le XML du doc tout seul.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SORTIE_PAR_DEFAUT = RACINE / "JOURNAL_AUDIT_RAG.md"

LIEN_DU_DOC = "https://claude.ai/artifact/MfZiu6ePWU2qro2RgSQ37R"

EN_TETE = (
    "<!-- Copie Markdown du doc Claude « Amiin — journal de suivi RAG ».\n"
    "     Source : " + LIEN_DU_DOC + "\n"
    "     NE PAS editer ici : editer le doc, puis regenerer cette copie avec\n"
    "     tools/journal_audit_en_markdown.py (mode d'emploi en tete du script). -->\n"
)

# Quand le connecteur Docs est indisponible, la copie du depot est le seul endroit
# ou l'on peut ecrire : elle prend alors de l'avance sur le doc et porte ce marqueur.
# Regenerer sans le voir effacerait ces ajouts en silence, donc on refuse.
MARQUEUR_DESYNC = "COPIE EN AVANCE SUR LE DOC"

# Les caracteres que Markdown interpreterait dans du texte courant.
_A_ECHAPPER = re.compile(r"([\\`*_\[\]])")


def xml_du_fichier(chemin: Path) -> str:
    """Extrait le XML du doc, quelle que soit la forme du fichier d'entree."""
    brut = chemin.read_text(encoding="utf-8", errors="replace").lstrip()
    if brut.startswith("<doc"):
        return brut
    # Le resultat de `read` est du JSON sur la premiere ligne, parfois suivi
    # d'autres lignes (avertissements du harnais) qui casseraient json.load.
    premiere = brut.splitlines()[0]
    for candidat in (brut, premiere):
        try:
            charge = json.loads(candidat)
        except json.JSONDecodeError:
            continue
        xml = charge.get("data", {}).get("xml")
        if xml:
            return xml
        raise SystemExit(f"{chemin} : JSON lu, mais pas de data.xml dedans.")
    raise SystemExit(f"{chemin} : ni XML du doc, ni JSON de l'outil read.")


def _echapper(texte: str) -> str:
    return _A_ECHAPPER.sub(r"\\\1", texte)


def _en_ligne(element: ET.Element, echapper: bool = True) -> str:
    """Rend le contenu d'un element en Markdown d'une seule ligne."""
    morceaux: list[str] = []

    def ajouter(brut: str | None, echappe: bool = True) -> None:
        if brut:
            morceaux.append(_echapper(brut) if (echapper and echappe) else brut)

    ajouter(element.text)
    for enfant in element:
        nom = enfant.tag
        if nom == "text":
            morceaux.append(_en_ligne(enfant, echapper))
        elif nom == "bold":
            morceaux.append("**" + _en_ligne(enfant, echapper) + "**")
        elif nom == "italic":
            morceaux.append("*" + _en_ligne(enfant, echapper) + "*")
        elif nom == "code":
            # Dans un bloc de code, rien n'est a echapper.
            morceaux.append("`" + _en_ligne(enfant, echapper=False) + "`")
        elif nom == "link":
            cible = enfant.get("href", "")
            morceaux.append(f"[{_en_ligne(enfant, echapper)}]({cible})")
        elif nom == "date":
            ajouter(enfant.get("value"))
        elif nom == "mention":
            ajouter("@" + (enfant.get("name") or "?"))
        elif nom == "dropdown":
            # Le libelle choisi est le texte de l'element ; c'est lui qui porte
            # le statut d'une action (A faire, En cours, Fait, Abandonne).
            ajouter((enfant.text or "").strip() or enfant.get("index", ""))
        else:
            morceaux.append(_en_ligne(enfant, echapper))
        ajouter(enfant.tail)

    return "".join(morceaux)


def _texte_de_cellule(cellule: ET.Element) -> str:
    """Une cellule peut contenir plusieurs paragraphes ; un tableau Markdown non."""
    lignes = [_en_ligne(p).strip() for p in cellule.findall("paragraph")]
    if not lignes:
        lignes = [_en_ligne(cellule).strip()]
    return " ".join(l for l in lignes if l).replace("|", "\\|")


def _tableau(table: ET.Element) -> list[str]:
    lignes = table.findall("row")
    if not lignes:
        return []

    rendu: list[list[str]] = []
    alignements: list[str] = []
    for index, ligne in enumerate(lignes):
        cellules = ligne.findall("cell")
        rendu.append([_texte_de_cellule(c) for c in cellules])
        if index == 0:
            for cellule in cellules:
                cote = cellule.get("align")
                alignements.append(
                    "--:" if cote == "right"
                    else ":-:" if cote == "center"
                    else "---"
                )

    largeur = max(len(l) for l in rendu)
    alignements += ["---"] * (largeur - len(alignements))

    sortie = []
    for index, cellules in enumerate(rendu):
        cellules = cellules + [""] * (largeur - len(cellules))
        sortie.append("| " + " | ".join(cellules) + " |")
        if index == 0:
            sortie.append("| " + " | ".join(alignements[:largeur]) + " |")
    return sortie


def _liste(liste: ET.Element, profondeur: int = 0) -> list[str]:
    numerotee = liste.get("kind") == "ordered"
    sortie: list[str] = []
    for rang, item in enumerate(liste.findall("listItem"), start=1):
        puce = f"{rang}." if numerotee else "-"
        retrait = "  " * profondeur
        paragraphes = item.findall("paragraph")
        premier = _en_ligne(paragraphes[0]).strip() if paragraphes else _en_ligne(item).strip()
        sortie.append(f"{retrait}{puce} {premier}")
        for suivant in paragraphes[1:]:
            sortie.append(f"{retrait}  {_en_ligne(suivant).strip()}")
        for sous_liste in item.findall("list"):
            sortie.extend(_liste(sous_liste, profondeur + 1))
    return sortie


def en_markdown(xml: str) -> str:
    racine = ET.fromstring(xml)
    blocs: list[str] = []

    for element in racine:
        if element.tag == "paragraph":
            texte = _en_ligne(element).strip()
            niveau = element.get("heading")
            if niveau:
                blocs.append("#" * int(niveau) + " " + texte)
            elif texte:
                blocs.append(texte)
        elif element.tag == "table":
            lignes = _tableau(element)
            if lignes:
                blocs.append("\n".join(lignes))
        elif element.tag == "list":
            lignes = _liste(element)
            if lignes:
                blocs.append("\n".join(lignes))
        else:
            texte = _en_ligne(element).strip()
            if texte:
                blocs.append(texte)

    return EN_TETE + "\n" + "\n\n".join(blocs) + "\n"


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(
        description="Convertit le doc du journal de suivi RAG en Markdown.",
    )
    analyseur.add_argument(
        "entree",
        type=Path,
        help="Fichier produit par l'outil read du connecteur Docs, ou XML du doc.",
    )
    analyseur.add_argument(
        "-s", "--sortie",
        type=Path,
        default=SORTIE_PAR_DEFAUT,
        help=f"Fichier Markdown a ecrire (par defaut {SORTIE_PAR_DEFAUT.name}).",
    )
    analyseur.add_argument(
        "--afficher",
        action="store_true",
        help="Ecrire sur la sortie standard au lieu du fichier.",
    )
    analyseur.add_argument(
        "--forcer",
        action="store_true",
        help="Ecraser une copie marquee en avance sur le doc (perte des ajouts).",
    )
    args = analyseur.parse_args(argv)

    if not args.entree.exists():
        raise SystemExit(f"{args.entree} : fichier introuvable.")

    markdown = en_markdown(xml_du_fichier(args.entree))

    if args.afficher:
        sys.stdout.write(markdown)
        return 0

    ancien = args.sortie.read_text(encoding="utf-8") if args.sortie.exists() else ""

    if MARQUEUR_DESYNC in ancien and not args.forcer:
        raise SystemExit(
            f"{args.sortie} porte « {MARQUEUR_DESYNC} » : elle contient des mises a\n"
            "jour ecrites directement, que le doc n'a pas encore. Les regenerer les\n"
            "effacerait. Reporter ces passages dans le doc, retirer le marqueur, puis\n"
            "relancer ; ou --forcer pour ecraser en connaissance de cause."
        )
    args.sortie.write_text(markdown, encoding="utf-8", newline="\n")
    etat = "inchange" if ancien == markdown else "mis a jour"
    print(f"{args.sortie} : {etat} ({len(markdown.encode('utf-8')):,} octets)".replace(",", " "))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
