# -*- coding: utf-8 -*-
"""Repère les textes de la base qu'un autre texte abroge ou modifie.

Pourquoi
--------
La base contient des textes périmés sous leur propre numéro, sans rien qui le
signale. Mesuré le 09/12/2026 : à la question « Quel est le prix du kWh
d'électricité à Djibouti ? », la quatrième fiche envoyée à Claude est l'arrêté
n° 83-0208 de 1983, pourtant abrogé par l'arrêté n° 2000-0002. Trois fiches du
tarif en vigueur depuis 2020 l'accompagnent, mais rien ne dit à Claude que la
quatrième est morte. C'est le prix de l'électricité, la question la plus posée.

Abrogation et modification ne se valent pas
-------------------------------------------
Un texte **abrogé** n'a plus aucune valeur : le citer est une faute.
Un texte **modifié** reste en vigueur pour tout ce que la modification n'a pas
touché : l'écarter serait une faute inverse, souvent plus grave. Cet outil
distingue donc les deux, et ne propose jamais d'écarter quoi que ce soit : il
pose un constat dans le payload, et c'est `build_context` qui en informe
Claude. Décider à la place du modèle qu'un texte ne mérite pas d'être lu, sur
la foi d'une expression régulière, serait un pouvoir mal placé.

Ce qu'il écrit
--------------
Sur les fiches du texte périmé, et sur elles seules :

    statut_juridique : "abroge" | "modifie"
    perime_par       : "2000-0002" (le numéro du texte qui l'abroge ou le modifie)

Par défaut l'outil ne touche à rien : il montre ce qu'il ferait. Il faut
`--ecrire` pour qu'il écrive, et il passe alors par `kb_schema.normalize_payload`
comme tout écrivain de la base.

D'où viennent les relations
---------------------------
De la base, et de la moisson du fonds du Journal officiel si elle est sur le
disque (`data_jo/textes.jsonl`, voir `tools/moissonner_journal_officiel.py`).
Sans elle, un texte abrogé par un texte non indexé reste invisible : la base
ne connaît qu'une fraction du fonds. La moisson élargit les **sources** du
constat ; elle n'élargit pas ce qui est écrit, puisque seules les fiches
présentes en base peuvent être marquées.

    python tools/detecter_textes_perimes.py              # constat seul
    python tools/detecter_textes_perimes.py --json x.json # constat dans un fichier
    python tools/detecter_textes_perimes.py --sans-journal # base seule, comme avant
    python tools/detecter_textes_perimes.py --ecrire      # applique
"""
import argparse
import collections
import io
import json
import os
import re
import sys

from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import embeddings as _E  # noqa: E402
COLLECTION = _E.collection_active()   # Voyage 4 depuis le 10/12/2026

# Moisson du fonds du Journal officiel, si elle est là. Croisée avec la base,
# elle fait voir les abrogations dont le texte abrogeant n'est pas indexé.
_MOISSON_PAR_DEFAUT = os.path.abspath(os.path.join(
    os.path.dirname(__file__), "..", "data_jo", "textes.jsonl"))

for flux in (sys.stdout, sys.stderr):
    if hasattr(flux, "reconfigure"):
        flux.reconfigure(encoding="utf-8", errors="replace")


# ── Reconnaissance des numéros de textes ─────────────────────────────────────

# Numéro PROPRE du texte : le premier « Arrêté / Décret / Loi n° X » du titre.
# Ancré au début, sinon on attrape le numéro du texte cité, pas celui du texte
# lu — c'est l'erreur qui gonflait d'un facteur six le premier comptage.
_NUMERO_PROPRE = re.compile(
    r"^\s*(?:arr[eê]t[eé]|d[eé]cret|loi)\s*(?:organique\s*)?"
    r"n?[°o]?\s*([0-9]{2,4}\s*[-/]\s*[0-9]{1,4})", re.I)

_NUM = r"([0-9]{2,4}\s*[-/]\s*[0-9]{1,4})"
_TEXTE = r"(?:l['e]\s*|le\s+|la\s+)?(?:arr[eê]t[eé]|d[eé]cret|loi)\s*n?[°o]?\s*"

# L'ordre compte : l'abrogation est plus forte que la modification, et une
# formule comme « abrogeant et remplaçant » ne doit pas être lue comme une
# simple modification.
_RELATIONS = (
    ("abroge", re.compile(r"abroge\w*\s+(?:et\s+rempla\w+\s+)?" + _TEXTE + _NUM, re.I)),
    ("modifie", re.compile(r"(?:modifiant|compl[eé]tant)(?:\s+et\s+\w+)?\s+"
                           + _TEXTE + _NUM, re.I)),
)

# Combien de caractères de corps on lit : les formules d'abrogation vivent dans
# le titre ou le tout début du texte, et lire 9 051 documents entiers coûterait
# cher pour rien.
_TETE_DOCUMENT = 900


def _net(numero: str) -> str:
    return re.sub(r"\s+", "", numero or "")


def annee(numero: str):
    """Année portée par un numéro de texte, ou None.

    « 2008-0064 » → 2008, « 83-0208 » → 1983, « 80-090 » → 1980. Les numéros
    djiboutiens à deux chiffres sont postérieurs à l'indépendance de 1977,
    donc 50 et plus se lit dans les années 1900.
    """
    tete = re.split(r"[-/]", _net(numero))[0]
    if not tete.isdigit():
        return None
    valeur = int(tete)
    if len(tete) == 4:
        return valeur
    if len(tete) <= 2:
        return 1900 + valeur if valeur >= 50 else 2000 + valeur
    return None


def numero_propre(titre: str):
    trouve = _NUMERO_PROPRE.match(titre or "")
    return _net(trouve.group(1)) if trouve else None


# Référence telle que le Journal officiel la publie : « 2006-0013/PRE », parfois
# « 2014-132/PR/MERN ». Le numéro est ce qui précède le premier slash. Ce champ
# est renseigné sur 299 titres sur 300 dans la moisson, ce qui en fait une
# source bien plus sûre que l'expression régulière sur le titre.
def numero_de_reference(reference: str):
    if not reference:
        return None
    tete = re.split(r"[/]", str(reference).strip())[0]
    tete = _net(tete)
    return tete if re.fullmatch(r"[0-9]{2,4}[-][0-9]{1,4}", tete) else None


def relations_citees(titre: str, document: str, propre):
    """Numéros que ce texte-ci déclare abroger ou modifier, avec la relation.

    Un texte qui se cite lui-même (« Arrêté 2000-0002 … modifiant l'arrêté
    2000-0002 ») est ignoré : ce serait un faux signalement.
    """
    trouvees = {}
    for champ in (titre or "", (document or "")[:_TETE_DOCUMENT]):
        for relation, motif in _RELATIONS:
            for brut in motif.findall(champ):
                cible = _net(brut)
                if cible and cible != propre and cible not in trouvees:
                    trouvees[cible] = relation
    return trouvees


# ── Lecture de la base ───────────────────────────────────────────────────────

def _cle(nom: str):
    valeur = os.environ.get(nom)
    if valeur:
        return valeur
    chemin = os.path.join(os.path.dirname(__file__), "..", ".env")
    if not os.path.exists(chemin):
        return None
    for ligne in io.open(chemin, encoding="utf-8", errors="replace"):
        ligne = ligne.strip()
        if ligne.startswith(nom + "="):
            return ligne.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def parcourir(client):
    """Toutes les fiches, avec le strict nécessaire."""
    suivant = None
    while True:
        points, suivant = client.scroll(
            COLLECTION, limit=1000, offset=suivant,
            with_payload=["title", "document", "type", "source",
                          "statut_juridique", "perime_par"],
            with_vectors=False)
        for point in points:
            yield point
        if suivant is None:
            return


def analyser(client):
    """Retourne (fiches, signalements, total).

    `fiches` : numéro propre -> liste de points.
    `signalements` : numéro cible -> {relation -> compteur des textes qui le disent}.
    """
    fiches = collections.defaultdict(list)
    signalements = collections.defaultdict(lambda: collections.Counter())
    # Qui signale quoi, pour pouvoir nommer le texte remplaçant.
    signale_par = collections.defaultdict(set)
    total = 0

    for point in parcourir(client):
        total += 1
        titre = point.payload.get("title") or ""
        propre = numero_propre(titre)
        if propre:
            fiches[propre].append(point)
        for cible, relation in relations_citees(
                titre, point.payload.get("document"), propre).items():
            signalements[cible][relation] += 1
            if propre:
                signale_par[cible].add(propre)

    return fiches, signalements, signale_par, total


def ajouter_journal(signalements, signale_par, chemin):
    """Ajoute les relations lues dans la moisson du Journal officiel.

    Pourquoi passer par là
    ----------------------
    La base ne connaît qu'une fraction du fonds. Un texte y dort abrogé parce
    que le texte qui l'abroge, lui, n'a jamais été indexé : la relation est
    alors invisible depuis la base seule. La moisson du fonds entier
    (`tools/moissonner_journal_officiel.py`) rend ces relations visibles.

    Elle ne change rien à ce qui sera marqué : seules les fiches présentes en
    base sous leur propre numéro peuvent l'être, et les deux garde-fous de
    `constat` s'appliquent sans changement. La moisson élargit les sources du
    constat, pas son périmètre d'écriture.

    Renvoie (textes_lus, relations_ajoutees).
    """
    lus = ajoutees = 0
    with io.open(chemin, encoding="utf-8", errors="replace") as flux:
        for ligne in flux:
            ligne = ligne.strip()
            if not ligne:
                continue
            try:
                texte = json.loads(ligne)
            except ValueError:
                continue
            lus += 1
            titre = texte.get("titre") or ""
            propre = numero_de_reference(texte.get("reference")) or numero_propre(titre)
            for cible, relation in relations_citees(
                    titre, texte.get("texte"), propre).items():
                signalements[cible][relation] += 1
                if propre:
                    signale_par[cible].add(propre)
                ajoutees += 1
    return lus, ajoutees


# ── Abrogation tacite des textes qui fixent une valeur ──────────────────────
#
# Le défaut que cette partie corrige
# ----------------------------------
# Tout ce qui précède ne voit que l'abrogation ÉCRITE. Or le cas dangereux est
# celui où rien n'est écrit. Mesuré le 09/12/2026 sur le fonds du Journal
# officiel : trois arrêtés « portant modification des Tarifs de vente d'énergie
# électrique » (2001-0474, 2005-0486, 2007-0629) se succèdent sans qu'aucun
# n'abroge le précédent. Sur 513 textes qui fixent une valeur, 30 objets sont
# tarifés par plusieurs textes d'années différentes, 27 sans le moindre lien
# d'abrogation. Donner le tarif de 2001 comme actuel est une faute, et aucune
# expression régulière cherchant « abrogeant » ne l'évite.
#
# Pourquoi la règle est étroite, et doit le rester
# -----------------------------------------------
# « À objet identique, le texte le plus récent fait foi » est vrai d'un tarif,
# qui se remplace, et faux d'un texte normatif ordinaire, qui s'accumule : deux
# décrets peuvent créer deux organes sans que le second efface le premier.
# Généraliser écarterait des textes en vigueur, ce qui est pire que le silence
# qu'on corrige. La règle ne s'applique donc qu'aux textes dont le titre annonce
# qu'ils FIXENT une valeur, et elle ne dit jamais « abrogé » : le statut écrit
# est `remplace_tacitement`, qui n'affirme que le constat.

_FIXE_UNE_VALEUR = re.compile(
    r"\b(?:fixant|fixation|portant\s+(?:modification\s+des\s+)?"
    r"(?:tarif|taux|prix|montant|bar[eè]me|redevance|tarification))", re.I)

_VALEUR = re.compile(
    r"\b(?:tarif|taux|prix|montant|bar[eè]me|redevance|tarification|"
    r"cotisation|salaire|indemnit[eé])\w*", re.I)

# Mots qui ne disent rien de l'objet : les retirer évite de croire que deux
# arrêtés parlent de la même chose parce qu'ils sont tous deux des arrêtés.
_MOTS_CREUX = frozenset("""
arrete arretes decret decrets decision decisions loi lois portant fixant fixation
modification modifiant abrogeant completant remplacant republique djibouti
""".split())

# Combien de mots d'objet il faut partager pour parler de la même chose. Trois
# est déjà peu : « tarifs vente energie electrique » en donne quatre.
_MOTS_OBJET_MINIMUM = 3


def _sans_accents(texte: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", texte)
                   if unicodedata.category(c) != "Mn")


def signature_objet(titre: str):
    """Ce sur quoi porte le texte, réduit à ses mots porteurs, ou None.

    On coupe ce qui suit « modifiant / abrogeant … » : cette partie cite un
    AUTRE texte et n'est pas l'objet de celui-ci.
    """
    bas = _sans_accents((titre or "").lower())
    if not (_FIXE_UNE_VALEUR.search(bas) and _VALEUR.search(bas)):
        return None
    corps = re.split(r"\b(?:modifiant|abrogeant|completant|remplacant)\b", bas)
    # Si la coupe ne laisse rien, c'est que l'objet est dans la suite.
    objet = corps[0] if len(re.findall(r"[a-z]{4,}", corps[0])) >= 4 else bas
    mots = {m for m in re.findall(r"[a-z]{4,}", objet) if m not in _MOTS_CREUX}
    return " ".join(sorted(mots)) if len(mots) >= _MOTS_OBJET_MINIMUM else None


def _mots_objet(titre: str) -> set:
    """Mots porteurs d'un titre, sans l'objet des textes qu'il cite.

    Même précaution que dans `signature_objet` : si retirer la clause « …
    abrogeant X … » ne laisse plus rien, c'est que l'objet du texte est
    justement après elle. L'arrêté 2000-0002 est de ceux-là — « Abrogeant
    l'arrêté 83-0208 et portant modification des tarifs de Vente d'Énergie
    Électrique » — et l'oublier ici le faisait écarter à tort.
    """
    bas = _sans_accents((titre or "").lower())
    tete = re.split(r"\b(?:modifiant|abrogeant|completant|remplacant)\b", bas)[0]
    objet = tete if len(re.findall(r"[a-z]{4,}", tete)) >= 4 else bas
    return {m for m in re.findall(r"[a-z]{4,}", objet) if m not in _MOTS_CREUX}


def _meme_objet(points, signature: str) -> bool:
    """La fiche en base parle-t-elle bien de l'objet moissonné ?

    Le titre en base est suffixé par l'article (« … | Art. 1 à 3 »), et le
    titre moissonné ne l'est pas : on compare donc des ensembles de mots, pas
    des chaînes. Il suffit qu'une fiche du texte partage assez de mots d'objet.
    """
    attendus = set(signature.split())
    for point in points:
        if len(_mots_objet(point.payload.get("title") or "") & attendus) >= _MOTS_OBJET_MINIMUM:
            return True
    return False


def _rang_chronologique(numero, date):
    """Clé d'ancienneté d'un texte : (année, date de parution).

    Le champ `date` du Journal officiel est la date de **parution sur le site**,
    pas celle du texte. Mesuré le 09/12/2026 sur les 58 226 textes : elle ne
    concorde avec l'année portée par le numéro que dans 69,2 % des cas — 25 %
    paraissent sous une date antérieure et 5,8 % sous une date postérieure. La
    « Décision n° 2023-452 » est ainsi datée du 4 novembre 2026.

    Se fier à la seule date de parution inverserait donc la chronologie d'un
    texte sur trois. L'année du numéro, qui est dans la référence du texte
    lui-même, fait foi ; la date ne sert qu'à ordonner deux textes de la même
    année.
    """
    an = annee(numero)
    if an is None:
        tete = (date or "")[:4]
        an = int(tete) if tete.isdigit() else 0
    return (an, date or "")


def abrogations_tacites(chemin, fiches, deja_marques):
    """Textes de la base dont un texte postérieur refixe les mêmes valeurs.

    `deja_marques` : numéros déjà couverts par une abrogation ou une
    modification ÉCRITE. Le constat écrit l'emporte toujours sur le déduit, et
    on ne repasse pas par-dessus.

    Garde-fous, dans l'ordre où ils écartent :
      1. le titre doit annoncer qu'il fixe une valeur (`signature_objet`) ;
      2. les deux textes doivent partager au moins 3 mots d'objet ;
      3. le remplaçant doit être STRICTEMENT postérieur, à la date du Journal
         officiel et non à l'année lue dans le numéro ;
      4. la fiche doit exister en base sous son propre numéro ;
      5. rien n'est déduit sur un texte déjà marqué par un constat écrit ;
      6. le titre de la fiche en base doit porter le MÊME objet que le titre
         moissonné. Ce garde-fou n'est pas théorique : un numéro nu est
         ambigu. Mesuré le 09/12/2026, « 2020-084 » désigne à la fois le
         décret 2020-084/PR/MERN sur un projet solaire et l'arrêté
         2020-084/PR/MENSUR sur la bourse d'excellence, et 877 numéros du
         fonds (4,7 %) sont portés par des textes de genres différents. Sans
         ce contrôle, la règle annonçait un décret sur l'énergie solaire
         « remplacé » par un arrêté sur les bourses.
    """
    groupes = collections.defaultdict(list)
    with io.open(chemin, encoding="utf-8", errors="replace") as flux:
        for ligne in flux:
            ligne = ligne.strip()
            if not ligne:
                continue
            try:
                texte = json.loads(ligne)
            except ValueError:
                continue
            titre = texte.get("titre") or ""
            signature = signature_objet(titre)
            if not signature:
                continue
            numero = numero_de_reference(texte.get("reference")) or numero_propre(titre)
            date = (texte.get("date") or "")[:10]
            if not numero or not date:
                continue
            groupes[signature].append((_rang_chronologique(numero, date),
                                       date, numero, titre))

    resultat = []
    for signature, membres in groupes.items():
        if len(membres) < 2:
            continue
        membres.sort()
        rang_recent, date_recente, numero_recent, titre_recent = membres[-1]
        for rang, date, numero, titre in membres[:-1]:
            if numero == numero_recent or rang >= rang_recent:
                continue           # garde-fou 3 : strictement postérieur
            if numero in deja_marques or numero not in fiches:
                continue           # garde-fous 4 et 5
            if not _meme_objet(fiches[numero], signature):
                continue           # garde-fou 6 : le numéro nu est ambigu
            resultat.append({
                "numero": numero,
                "relation": "remplace_tacitement",
                "perime_par": [numero_recent],
                "ecartes_car_anterieurs": [],
                "signale_fois": 0,
                "date": date,
                "date_remplacant": date_recente,
                "objet_partage": signature,
                "titre_remplacant": titre_recent[:120],
                "fiches": len(fiches[numero]),
                "titre": (fiches[numero][0].payload.get("title") or "")[:120],
                "ids": [str(p.id) for p in fiches[numero]],
            })
    resultat.sort(key=lambda e: -e["fiches"])
    return resultat


def references_du_fonds(chemin):
    """Numéro nu -> {référence complète -> mots d'objet du titre}.

    Un numéro nu ne désigne pas un texte : « 2016-199 » est porté par
    2016-199/PR/MAMCBW et par 2016-199/PR/MERN. Écrire « remplacé par
    2016-199 » dans la base enverrait donc Claude vers deux textes dont un
    seul est le bon. Ce tableau permet de nommer le texte en entier.
    """
    index = collections.defaultdict(dict)
    with io.open(chemin, encoding="utf-8", errors="replace") as flux:
        for ligne in flux:
            ligne = ligne.strip()
            if not ligne:
                continue
            try:
                texte = json.loads(ligne)
            except ValueError:
                continue
            titre = texte.get("titre") or ""
            nu = numero_de_reference(texte.get("reference")) or numero_propre(titre)
            if not nu:
                continue
            complete = re.sub(r"\s+", "", str(texte.get("reference") or "")) or nu
            index[nu][complete] = _mots_objet(titre)
    return index


def qualifier(numero, index, mots_de_la_cible):
    """Référence complète du texte désigné par ce numéro, et si elle est sûre.

    Renvoie (reference, ambigu). Quand plusieurs textes portent le numéro, on
    retient celui dont le titre partage le plus de mots d'objet avec le texte
    visé — un texte qui en modifie un autre parle du même sujet. Si ce
    départage ne tranche pas, on garde le numéro nu et on le signale : mieux
    vaut une référence vague qu'une référence fausse.
    """
    candidats = index.get(numero) or {}
    if not candidats:
        return numero, False
    if len(candidats) == 1:
        return next(iter(candidats)), False
    scores = sorted(((len(mots & mots_de_la_cible), ref)
                     for ref, mots in candidats.items()), reverse=True)
    if scores[0][0] > scores[1][0]:
        return scores[0][1], False
    return numero, True


def nommer_les_remplacants(entrees, index):
    """Remplace les numéros nus par des références complètes, quand c'est sûr."""
    for entree in entrees:
        cible = _mots_objet(entree.get("titre") or "")
        nommes, ambigus = [], []
        for numero in entree["perime_par"]:
            reference, ambigu = qualifier(numero, index, cible)
            nommes.append(reference)
            if ambigu:
                ambigus.append(numero)
        entree["perime_par"] = nommes
        if ambigus:
            entree["perime_par_ambigus"] = ambigus
    return entrees


def constat(fiches, signalements, signale_par):
    """Les textes périmés qui existent en base sous leur propre numéro.

    Deux garde-fous, et ils ne sont pas théoriques : sans eux, le premier
    passage du 09/12/2026 annonçait « 2008-0064 périmé par 2007-0117 », soit
    l'inverse de la réalité (le décret de 2008 modifie celui de 2007), et
    marquait « 2008-0103 » abrogé sans qu'aucun texte identifié ne l'abroge.
    Marquer ainsi aurait fait douter Amiin de textes en vigueur — plus
    dommageable que le silence qu'on cherchait à corriger.

    1. Un texte ne peut être périmé que par un texte POSTÉRIEUR. L'année se lit
       dans le numéro.
    2. Une marque exige au moins un remplaçant identifié. Sans lui, la
       prétention est invérifiable : on la renvoie à une relecture humaine
       plutôt que de l'écrire dans la base.
    """
    resultat, a_verifier = [], []
    for cible, relations in signalements.items():
        if cible not in fiches:
            continue  # signalé périmé, mais absent de la base : rien à marquer

        annee_cible = annee(cible)
        remplacants = sorted(
            r for r in signale_par.get(cible, ())
            if annee(r) is not None and annee_cible is not None
            and annee(r) >= annee_cible)
        ecartes = sorted(set(signale_par.get(cible, ())) - set(remplacants))

        # L'abrogation l'emporte sur la modification.
        relation = "abroge" if relations.get("abroge") else "modifie"
        entree = {
            "numero": cible,
            "relation": relation,
            "perime_par": remplacants,
            "ecartes_car_anterieurs": ecartes,
            "signale_fois": sum(relations.values()),
            "fiches": len(fiches[cible]),
            "titre": (fiches[cible][0].payload.get("title") or "")[:120],
            "ids": [str(p.id) for p in fiches[cible]],
        }
        (resultat if remplacants else a_verifier).append(entree)

    ordre = {"abroge": 0, "modifie": 1}
    resultat.sort(key=lambda e: (ordre[e["relation"]], -e["fiches"]))
    a_verifier.sort(key=lambda e: -e["fiches"])
    return resultat, a_verifier


def afficher(entrees, a_verifier, total):
    abroges = [e for e in entrees if e["relation"] == "abroge"]
    modifies = [e for e in entrees if e["relation"] == "modifie"]
    tacites = [e for e in entrees if e["relation"] == "remplace_tacitement"]
    print("Base parcourue : %d fiches" % total)
    print()
    for libelle, groupe, consigne in (
            ("ABROGES — plus aucune valeur, les citer est une faute",
             abroges, "à signaler à Claude, qui doit refuser de s'en servir"),
            ("MODIFIES — toujours en vigueur pour le reste",
             modifies, "à signaler sans écarter : les écarter serait pire"),
            ("MONTANTS DEPASSES — un texte posterieur refixe les memes valeurs, "
             "sans abrogation ecrite",
             tacites, "deduit de la chronologie : a verifier avant d'ecrire")):
        print("%s : %d texte(s), %d fiche(s)"
              % (libelle, len(groupe), sum(e["fiches"] for e in groupe)))
        print("  (%s)" % consigne)
        for e in groupe:
            print("    %-12s %2d fiche(s)  perime par %s"
                  % (e["numero"], e["fiches"], ", ".join(e["perime_par"])))
            print("        %s" % e["titre"])
            if e.get("titre_remplacant"):
                print("        remplace par (%s) %s"
                      % (e.get("date_remplacant", "?"), e["titre_remplacant"]))
                print("        objet partage : %s" % e.get("objet_partage", ""))
            if e["ecartes_car_anterieurs"]:
                print("        (ecarte comme anterieur : %s)"
                      % ", ".join(e["ecartes_car_anterieurs"]))
        print()

    touchees = sum(e["fiches"] for e in entrees)
    print("A MARQUER : %d texte(s), %d fiche(s), soit %.2f %% de la base."
          % (len(entrees), touchees, 100.0 * touchees / total if total else 0.0))

    if a_verifier:
        print()
        print("A RELIRE A LA MAIN — signales perimes, mais sans remplaçant posterieur")
        print("identifiable : %d texte(s), %d fiche(s). RIEN ne sera ecrit dessus."
              % (len(a_verifier), sum(e["fiches"] for e in a_verifier)))
        for e in a_verifier:
            print("    %-12s %2d fiche(s)  signale %d fois comme %s"
                  % (e["numero"], e["fiches"], e["signale_fois"], e["relation"]))
            print("        %s" % e["titre"])
            if e["ecartes_car_anterieurs"]:
                print("        (candidats ecartes car anterieurs : %s)"
                      % ", ".join(e["ecartes_car_anterieurs"]))


def ecrire(client, entrees, fiches):
    """Pose `statut_juridique` et `perime_par`, et RIEN d'autre.

    Deux pièges évités ici, trouvés en relisant la première version :

    1. Ne pas repasser la fiche entière par `normalize_payload`. `set_payload`
       fusionne les clés données ; lui donner une fiche normalisée complète
       aurait ré-normalisé 43 fiches au passage — une migration silencieuse que
       personne n'a demandée, sur des fiches qui servent en production.
    2. `parcourir()` ne lit qu'une partie du payload, donc la fiche reconstruite
       n'a même pas `original_id` : `normalize_payload` l'aurait refusée. La
       première version aurait planté au premier point.

    Le jeu fermé des statuts reste celui de `kb_schema`, seule source de vérité.
    """
    from kb_schema import STATUTS_JURIDIQUES

    ecrites = 0
    for entree in entrees:
        statut = entree["relation"]
        if statut not in STATUTS_JURIDIQUES:
            raise ValueError("statut_juridique invalide : %r" % statut)
        perime_par = ", ".join(entree["perime_par"])
        if not perime_par:
            raise ValueError("refus d'ecrire %s sans texte qui le perime" % entree["numero"])

        for point in fiches[entree["numero"]]:
            client.set_payload(
                collection_name=COLLECTION,
                payload={"statut_juridique": statut, "perime_par": perime_par},
                points=[point.id])
            ecrites += 1
    return ecrites


def main(argv=None) -> int:
    parseur = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parseur.add_argument("--ecrire", action="store_true",
                         help="appliquer les marques au lieu de seulement les montrer")
    parseur.add_argument("--json", default=None, help="écrire le constat dans ce fichier")
    parseur.add_argument("--journal", default=_MOISSON_PAR_DEFAUT,
                         help="moisson du Journal officiel à croiser (JSONL)")
    parseur.add_argument("--sans-journal", action="store_true",
                         help="n'utiliser que la base, comme avant la moisson")
    parseur.add_argument("--sans-tacite", action="store_true",
                         help="ne pas déduire les abrogations tacites de tarifs")
    args = parseur.parse_args(argv)

    url, api = _cle("QDRANT_URL"), _cle("QDRANT_API_KEY")
    if not url or not api:
        print("QDRANT_URL ou QDRANT_API_KEY manquante.")
        return 2
    client = QdrantClient(url=url, api_key=api, timeout=180)

    fiches, signalements, signale_par, total = analyser(client)

    journal = None
    if not args.sans_journal and args.journal and os.path.exists(args.journal):
        lus, ajoutees = ajouter_journal(signalements, signale_par, args.journal)
        journal = {"fichier": args.journal, "textes_lus": lus,
                   "relations_ajoutees": ajoutees}
        print("Journal officiel : %d texte(s) lu(s), %d relation(s) d'abrogation "
              "ou de modification." % (lus, ajoutees))
    elif args.sans_journal:
        print("Moisson ignoree (--sans-journal) : constat sur la base seule.")
    else:
        print("Pas de moisson du Journal officiel sur le disque : constat sur la")
        print("base seule. Lancer tools/moissonner_journal_officiel.py pour l'elargir.")
    print()

    entrees, a_verifier = constat(fiches, signalements, signale_par)

    tacites = []
    if journal and not args.sans_tacite:
        deja = {e["numero"] for e in entrees} | {e["numero"] for e in a_verifier}
        tacites = abrogations_tacites(args.journal, fiches, deja)
        entrees = entrees + tacites

    if journal:
        index = references_du_fonds(args.journal)
        nommer_les_remplacants(entrees, index)
        nommer_les_remplacants(a_verifier, index)
        restants = sum(len(e.get("perime_par_ambigus") or ()) for e in entrees)
        if restants:
            print("%d numero(s) remplacant(s) restent ambigus : ils sont ecrits "
                  "tels quels et signales dans le constat." % restants)
            print()

    afficher(entrees, a_verifier, total)

    if args.json:
        with io.open(args.json, "w", encoding="utf-8") as f:
            json.dump({"fiches_en_base": total, "journal_officiel": journal,
                       "textes_perimes": entrees,
                       "abrogations_tacites": tacites,
                       "a_relire_a_la_main": a_verifier},
                      f, ensure_ascii=False, indent=2)
        print("Constat ecrit : %s" % args.json)

    if not args.ecrire:
        print()
        print("Rien n'a ete ecrit. Relancer avec --ecrire pour appliquer.")
        return 0

    from kb_schema import ensure_indexes
    crees = ensure_indexes(client, COLLECTION)
    if crees:
        print()
        print("Index de payload crees : %s" % ", ".join(crees))

    nombre = ecrire(client, entrees, fiches)
    print()
    print("%d fiche(s) marquee(s)." % nombre)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
