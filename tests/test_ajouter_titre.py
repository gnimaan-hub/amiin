# -*- coding: utf-8 -*-
"""Remise du sujet dans le texte des fiches découpées par fenêtre de mots.

Aucun appel réseau. Les cas sont ceux de la base réelle, parce que c'est là que
les pièges sont : préfixer le titre AIDE sur « Djibouti - Histoire (partie 2) »
et NUIT sur « Visa et formalités d'entrée à Djibouti (partie 4) », dont le
contenu parle de la poste et du climat.
"""
import os
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RACINE not in sys.path:
    sys.path.insert(0, RACINE)

from tools import ajouter_titre_au_texte as outil


# ── Repérage du titre manquant ───────────────────────────────────────────────

def test_une_suite_d_article_sans_son_sujet_est_reperee():
    """Le cas réel : « Djibouti - Histoire (partie 2) »."""
    assert outil.titre_absent(
        "Djibouti - Histoire (partie 2)",
        "escale de ravitaillement pour les navires sur une route imperiale. "
        "Cependant, Leonce Lagarde etend l'influence francaise vers le nord.")


def test_une_fiche_qui_porte_deja_son_sujet_est_laissee_tranquille():
    assert not outil.titre_absent(
        "Tarifs de l'electricite a Djibouti (EDD)",
        "Les tarifs de l'electricite a Djibouti sont fixes par tranches : "
        "le prix du kWh depend de la consommation mensuelle.")


def test_l_accent_et_la_casse_ne_font_pas_de_difference():
    assert not outil.titre_absent(
        "Allocation de Maternité",
        "L'ALLOCATION DE MATERNITE correspond a une indemnite versee en "
        "faveur des femmes salariees.")


def test_un_sujet_annonce_plus_loin_dans_le_texte_compte_comme_absent():
    """On ne regarde que la tête : un sujet cité au dernier paragraphe ne
    sauve pas le début, qui est ce que la recherche voit en premier."""
    queue = "mot " * 400 + "allocation de maternite versee aux salariees"
    assert outil.titre_absent("Allocation de Maternité", queue)


def test_un_titre_sans_mot_porteur_ne_declenche_rien():
    """Rien à recoller : mieux vaut ne rien faire que préfixer du bruit."""
    assert not outil.titre_absent("A B C", "un texte quelconque sur Djibouti")


@pytest.mark.parametrize("titre, document", [
    ("", "un texte"),
    ("Un titre", ""),
])
def test_une_fiche_incomplete_ne_fait_pas_tomber_le_releve(titre, document):
    outil.titre_absent(titre, document)      # ne doit pas lever


# ── Refus des fiches que le titre ne sauverait pas ───────────────────────────

def test_une_table_de_concordance_est_refusee():
    """Les 13 fiches du Code général des impôts : des nombres, pas des phrases.

    Aucun titre ne rend répondable une fiche qui ne contient aucune phrase, et
    la vectoriser à nouveau serait des jetons dépensés pour rien.
    """
    assert outil.surtout_des_nombres(
        "CGI 139 11.82.02 du CGI 128 11.12.01 du CGI 140 11.83.01 du "
        "CGI 129 11.12.02 du CGI 141 12.11.01 du CGI 145 11.13.01")


def test_un_texte_normal_contenant_des_chiffres_passe():
    assert not outil.surtout_des_nombres(
        "Le prix du kWh est de 52 francs djiboutiens pour la premiere tranche, "
        "puis 61 francs au-dela de 200 kWh par mois selon l'arrete de 2020.")


def test_une_fiche_vide_est_refusee():
    assert outil.surtout_des_nombres("")


def test_les_sources_a_titre_trompeur_sont_hors_liste_blanche():
    """Le défaut que la liste blanche évite.

    « Visa et formalités d'entrée à Djibouti (partie 4) » parle de la poste et
    du climat. Préfixer ce titre ferait passer une fiche sur la location de
    voiture pour une fiche sur les visas : une réponse fausse à une question
    fréquente, pire que le silence actuel.
    """
    for source in ("guide.visitdjibouti.dj", "justice.gouv.dj",
                   "banque-centrale.dj", "Code General des Impots Djiboutien"):
        assert source not in outil.SOURCES_SURES, source


def test_les_sources_verifiees_sont_dans_la_liste_blanche():
    for source in ("Wikipedia FR", "egouv.dj", "Code Civil Djiboutien 2018"):
        assert source in outil.SOURCES_SURES, source


# ── Le relevé trie bien les deux populations ─────────────────────────────────

class _Point:
    def __init__(self, identifiant, payload):
        self.id = identifiant
        self.payload = payload


def _faux_client(fiches):
    class C:
        def scroll(self, *a, **k):
            return [_Point(i, f) for i, f in enumerate(fiches)], None
    return C()


_HISTOIRE = {"title": "Djibouti - Histoire (partie 2)",
             "document": "escale de ravitaillement pour les navires sur une "
                         "route imperiale, puis Leonce Lagarde etend son "
                         "influence vers le nord du territoire.",
             "source": "Wikipedia FR", "type": "encyclopedie"}
_VISA = {"title": "Visa et formalites d'entree a Djibouti (partie 4)",
         "document": "Poste Pour ceux qui collectionnent les timbres, Djibouti "
                     "a longtemps ete reclame par les philatelistes. Climat, "
                     "quand partir ? Le climat est de type desertique.",
         "source": "guide.visitdjibouti.dj", "type": "page_web"}
_TABLE = {"title": "Art. 7 a 8 | Dispositions diverses et finales",
          "document": "139 11.82.02 128 11.12.01 140 11.83.01 129 11.12.02",
          "source": "Code General des Impots Djiboutien", "type": "loi_article"}


def test_le_releve_separe_le_corrigeable_de_l_ecarte():
    a_corriger, ecartees, total = outil.relever(
        _faux_client([_HISTOIRE, _VISA, _TABLE]))
    assert total == 3
    assert [e["source"] for e in a_corriger] == ["Wikipedia FR"]
    raisons = {e["source"]: e["ecartee_car"] for e in ecartees}
    assert "hors liste blanche" in raisons["guide.visitdjibouti.dj"]
    assert "nombres" in raisons["Code General des Impots Djiboutien"]


def test_la_table_reste_refusee_meme_avec_toutes_les_sources():
    """`--toutes-sources` lève la liste blanche, pas le refus des grilles."""
    a_corriger, ecartees, _ = outil.relever(
        _faux_client([_TABLE]), toutes_sources=True)
    assert a_corriger == []
    assert "nombres" in ecartees[0]["ecartee_car"]


def test_toutes_sources_laisse_passer_une_source_hors_liste():
    a_corriger, ecartees, _ = outil.relever(
        _faux_client([_VISA]), toutes_sources=True)
    assert [e["source"] for e in a_corriger] == ["guide.visitdjibouti.dj"]
    assert ecartees == []


def test_une_fiche_deja_titree_n_apparait_dans_aucune_des_deux_listes():
    bonne = {"title": "Allocation de Maternite",
             "document": "L'allocation de maternite est versee aux salariees.",
             "source": "egouv.dj", "type": "page_web"}
    a_corriger, ecartees, total = outil.relever(_faux_client([bonne]))
    assert (a_corriger, ecartees, total) == ([], [], 1)
