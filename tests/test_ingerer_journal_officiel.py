# -*- coding: utf-8 -*-
"""Règles de sélection du fonds du Journal officiel (tools/ingerer_journal_officiel.py)."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import ingerer_journal_officiel as J  # noqa: E402


@pytest.mark.parametrize("reference,date,attendu", [
    ("2006-0013/PRE", "2006-01-08", 2006),
    ("83-0208/PR", "1983-05-02", 1983),
    ("45-012", "1946-03-01", 1945),        # pas 2045 : siècle le plus proche de la parution
    ("05-017/PR", "2005-02-01", 2005),
    ("", "1999-07-01", 1999),              # sans numéro : année de parution
])
def test_annee_du_texte(reference, date, attendu):
    assert J.annee_du_texte({"reference": reference, "date": date}) == attendu


def test_independance_le_27_juin_1977():
    assert J.apres_independance({"date": "1977-06-27"}, 1977)
    assert not J.apres_independance({"date": "1977-06-26"}, 1977)
    assert not J.apres_independance({"date": "1990-01-01"}, 1976)
    assert not J.apres_independance({"date": "2026-01-01"}, 2045)


@pytest.mark.parametrize("titre", [
    "Décret n° 2010-001 portant titularisation de M. X",
    "Arrêté n° 2006-0153 portant désignation des membres des bureaux de vote",
    "Décision n° 2011-0154/PR/MDN portant envoi en stage",
    "Décret portant naturalisation de Mme Y",
])
def test_actes_individuels_ecartes(titre):
    assert J.INDIVIDUELS.search(J.normaliser(titre))


def test_nomination_gardee():
    assert not J.INDIVIDUELS.search(J.normaliser("Décret n° 2024-01 portant nomination du Directeur de la CNSS"))


@pytest.mark.parametrize("titre,exclu", [
    ("Loi n° 133/AN/05/5ème L portant Code du Travail.", True),
    ("Loi n° 191/AN/86/1ère L sur les Sociétés Commerciales", True),
    ("Loi n° 42/AN/08/6émeL portant refonte du code Générale des Impôts.", True),
    ("Loi n° 221/AN/17 modifiant et complétant la loi n° 133/AN/05 portant Code du Travail.", False),
    ("Arrêté pris en application de la loi n° 75/AN/95 portant Code des Marchés Publics", False),
    ("Loi n° 106/AN/24 relative à la lutte contre le blanchiment des capitaux", False),
])
def test_codes_deja_en_base(titre, exclu):
    assert bool(J.CODES_EN_BASE.search(J.normaliser(titre))) is exclu


def test_categorie_par_mots_du_titre():
    assert J.categorie("Décret portant nomination des membres du Gouvernement") == "gouvernement"
    assert J.categorie("Arrêté fixant les tarifs de l'électricité") == "energie"
    assert J.categorie("Loi relative aux instruments de mesure") == "lois"
