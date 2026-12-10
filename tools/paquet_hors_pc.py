# -*- coding: utf-8 -*-
"""Assemble ce qui doit quitter le PC, par ordre d'irremplaçabilité.

Tout le travail de construction de la base vit sur un seul PC : les sauvegardes
Qdrant (`_backups_qdrant/`) sont exclues de git, et les dossiers `data_*/` comme
les PDF sources (`cnss/`, `edd/`, `guichet-unique/`…) ne sont pas suivis non
plus. Perdre ce PC, c'est perdre des fiches rédigées à la main, des
transcriptions de scans et des rapports de lot que rien ne permet de refaire
automatiquement — plus de 2,7 millions de jetons Jina pour les seuls lots de
fin novembre et début décembre 2026.

Tout ne mérite pas le même effort. Trois paliers :

  1  irremplaçable  Le travail humain et les sorties construites : fiches
                    rédigées, transcriptions, rapports de lot, fichiers
                    `.jsonl` et `.json` des `data_*/`, plus la sauvegarde
                    Qdrant la plus récente. Petit, à sortir du PC aujourd'hui.
  2  difficile      Les PDF sources des lots actifs. Téléchargés une fois, mais
                    plusieurs sources ont disparu depuis : edd.dj ne répond
                    plus, les PDF de djiboutinvest.com sont morts.
  3  retelechargeable  Les rendus PNG des scans (regénérables depuis les PDF),
                    le HTML brut, et les PDF de la Banque centrale et des
                    Douanes, mis de côté et toujours en ligne.

    python tools/paquet_hors_pc.py --inventaire        # ne crée rien, mesure
    python tools/paquet_hors_pc.py --palier 1          # écrit l'archive
    python tools/paquet_hors_pc.py --palier 1 --palier 2
    python tools/paquet_hors_pc.py --palier 1 --vers E:/sauvegardes

Les archives vont dans `_hors_pc/` (exclu de git) sauf si `--vers` dit autre
chose. Ce script ne téléverse rien et ne supprime rien : il prépare un fichier,
c'est à vous de le déposer là où il sera à l'abri.
"""

import argparse
import os
import sys
import zipfile
from datetime import date

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)

for flux in (sys.stdout, sys.stderr):
    if hasattr(flux, "reconfigure"):
        flux.reconfigure(encoding="utf-8", errors="replace")

# Dossiers de PDF sources des lots réellement indexés.
SOURCES_LOTS = ["cnss", "edd", "guichet-unique", "onead", "ovd", "Reglementation_metiers"]

# Extensions qui portent le travail humain et les sorties construites.
EXT_PALIER_1 = {".md", ".jsonl", ".json", ".txt", ".py", ".csv"}

# Palier 0 : ce qu'un humain a écrit, transcrit ou décidé, plus les fiches
# construites de chaque lot. Du texte, donc très compressible — c'est le seul
# palier assez petit pour passer par un connecteur ou une pièce jointe.
EXT_PALIER_0 = {".md", ".txt"}
A_LA_RACINE_PALIER_0 = ("ETAT_BASE_CONNAISSANCES.md", "kb_schema.py", "JOURNAL.md")


def _dossiers_data():
    return sorted(d for d in os.listdir(RACINE)
                  if d.startswith("data_") and os.path.isdir(os.path.join(RACINE, d)))


def _derniere_sauvegarde():
    dossier = os.path.join(RACINE, "_backups_qdrant")
    if not os.path.isdir(dossier):
        return None
    candidats = [f for f in os.listdir(dossier) if f.endswith(".jsonl.gz")]
    if not candidats:
        return None
    return os.path.join(dossier, sorted(candidats)[-1])


def _parcourir(dossier, garder=None):
    """Chemins relatifs à la racine, filtrés par extension si `garder` est donné."""
    for racine, _, fichiers in os.walk(dossier):
        if "__pycache__" in racine:
            continue
        for nom in fichiers:
            if nom.endswith(".pyc"):
                continue
            if garder is not None and os.path.splitext(nom)[1].lower() not in garder:
                continue
            absolu = os.path.join(racine, nom)
            yield absolu, os.path.relpath(absolu, RACINE)


def contenu(palier: int):
    """Liste (chemin absolu, nom dans l'archive) pour un palier."""
    elements = []
    if palier == 0:
        for d in _dossiers_data():
            for absolu, relatif in _parcourir(os.path.join(RACINE, d)):
                nom = os.path.basename(absolu)
                extension = os.path.splitext(nom)[1].lower()
                # Les fiches construites du lot, mais pas les copies « avant »
                # d'une correction : elles doublent le poids sans rien ajouter.
                fiches_du_lot = (extension == ".jsonl"
                                 and "_avant" not in nom
                                 and "actualites" not in nom)
                if extension in EXT_PALIER_0 or fiches_du_lot:
                    elements.append((absolu, relatif))
        for nom in A_LA_RACINE_PALIER_0:
            chemin = os.path.join(RACINE, nom)
            if os.path.exists(chemin):
                elements.append((chemin, nom))
        for dossier in ("archives", os.path.join("tests", "rag_eval")):
            chemin = os.path.join(RACINE, dossier)
            if os.path.isdir(chemin):
                elements += list(_parcourir(chemin, {".md", ".json", ".py"}))
    elif palier == 1:
        for d in _dossiers_data():
            elements += list(_parcourir(os.path.join(RACINE, d), EXT_PALIER_1))
        sauvegarde = _derniere_sauvegarde()
        if sauvegarde:
            elements.append((sauvegarde, os.path.relpath(sauvegarde, RACINE)))
        for nom in ("ETAT_BASE_CONNAISSANCES.md", "kb_schema.py", "annuaire_enrichi.json",
                    "annuaire_amiin_v2.csv"):
            chemin = os.path.join(RACINE, nom)
            if os.path.exists(chemin):
                elements.append((chemin, nom))
    elif palier == 2:
        for d in SOURCES_LOTS:
            chemin = os.path.join(RACINE, d)
            if os.path.isdir(chemin):
                elements += list(_parcourir(chemin))
    elif palier == 3:
        for d in _dossiers_data():
            for absolu, relatif in _parcourir(os.path.join(RACINE, d)):
                if os.path.splitext(absolu)[1].lower() not in EXT_PALIER_1:
                    elements.append((absolu, relatif))
        for d in ("pdfs_banque_centrale", "pdfs_douanes"):
            chemin = os.path.join(RACINE, d)
            if os.path.isdir(chemin):
                elements += list(_parcourir(chemin))
    return elements


def inventaire() -> None:
    libelles = {0: "ecrit a la main", 1: "irremplaçable", 2: "difficile à retrouver",
                3: "retéléchargeable"}
    print("%-6s %-24s %8s %10s   %s" % ("palier", "nature", "fichiers", "Mo", "plus gros fichier"))
    for palier in (0, 1, 2, 3):
        elements = contenu(palier)
        total = sum(os.path.getsize(a) for a, _ in elements)
        plus_gros = max(elements, key=lambda e: os.path.getsize(e[0]), default=None)
        detail = ""
        if plus_gros:
            detail = "%s (%.0f Mo)" % (os.path.basename(plus_gros[0]),
                                       os.path.getsize(plus_gros[0]) / 1e6)
        print("%-6d %-24s %8d %10.0f   %s"
              % (palier, libelles[palier], len(elements), total / 1e6, detail))


def ecrire(paliers, destination) -> None:
    os.makedirs(destination, exist_ok=True)
    nom = "amiin_hors_pc_%s_palier%s.zip" % (date.today().isoformat(),
                                             "".join(str(p) for p in sorted(paliers)))
    chemin = os.path.join(destination, nom)
    elements = []
    vus = set()
    for palier in sorted(paliers):
        for absolu, relatif in contenu(palier):
            if relatif not in vus:
                vus.add(relatif)
                elements.append((absolu, relatif))
    print("Archive de %d fichiers (%.0f Mo avant compression)..."
          % (len(elements), sum(os.path.getsize(a) for a, _ in elements) / 1e6))
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for i, (absolu, relatif) in enumerate(elements, 1):
            zf.write(absolu, relatif)
            if i % 250 == 0:
                print("  %d/%d" % (i, len(elements)))
    print("Écrit : %s (%.0f Mo)" % (chemin, os.path.getsize(chemin) / 1e6))
    print()
    print("Il reste à le déposer hors du PC. Tant qu'il n'y est pas, rien n'est sécurisé.")


def main(argv=None) -> int:
    parseur = argparse.ArgumentParser(description="Assemble ce qui doit quitter le PC.")
    parseur.add_argument("--inventaire", action="store_true", help="mesurer sans rien écrire")
    parseur.add_argument("--palier", type=int, action="append", choices=[0, 1, 2, 3], default=None)
    parseur.add_argument("--vers", default=os.path.join(RACINE, "_hors_pc"),
                         help="dossier de sortie (défaut _hors_pc/)")
    args = parseur.parse_args(argv)

    if args.inventaire or not args.palier:
        inventaire()
        if not args.palier:
            print()
            print("Rien n'a été écrit. Ajouter --palier 1 (et 2, 3) pour créer l'archive.")
        return 0

    ecrire(args.palier, args.vers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
