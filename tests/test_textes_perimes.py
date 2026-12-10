# -*- coding: utf-8 -*-
"""Textes périmés : détection, et mention dans le contexte envoyé à Claude.

Aucun appel réseau. La détection est testée sur des titres réels de la base,
parce que c'est là que les pièges sont : le premier passage du 09/12/2026
annonçait « 2008-0064 périmé par 2007-0117 », soit l'inverse de la réalité.
"""
import os
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RACINE not in sys.path:
    sys.path.insert(0, RACINE)

import kb_schema
from tools import detecter_textes_perimes as det


# ── Lecture de l'année portée par un numéro ──────────────────────────────────

@pytest.mark.parametrize("numero, attendu", [
    ("2008-0064", 2008),
    ("2016-199", 2016),
    ("83-0208", 1983),    # deux chiffres >= 50 : annees 1900
    ("80-090", 1980),
    ("71-954", 1971),
    ("2000-0002", 2000),
    ("sans-numero", None),
])
def test_annee_lue_dans_le_numero(numero, attendu):
    assert det.annee(numero) == attendu


# ── Numéro propre d'un texte ─────────────────────────────────────────────────

def test_le_numero_propre_est_celui_du_debut_du_titre():
    """Piège central : le titre d'un texte modificateur cite le vieux numéro."""
    titre = ("Arrêté n° 2000-0002 /MERN Abrogeant l'arrêté 83-0208/PR/ED et "
             "portant modification des tarifs de Vente d'énergie")
    assert det.numero_propre(titre) == "2000-0002"


def test_un_titre_sans_numero_ne_donne_rien():
    assert det.numero_propre("Tarifs de l'électricité à Djibouti (EDD)") is None
    assert det.numero_propre("") is None


# ── Relations citées ─────────────────────────────────────────────────────────

def test_abrogation_reconnue_et_cible_extraite():
    titre = "Arrêté n° 2000-0002 /MERN Abrogeant l'arrêté 83-0208/PR/ED"
    relations = det.relations_citees(titre, "", "2000-0002")
    assert relations == {"83-0208": "abroge"}


def test_modification_reconnue():
    titre = "Décret n° 2019-342/PR/MERN modifiant le Décret n° 2009-0218/PR/MERN"
    assert det.relations_citees(titre, "", "2019-342") == {"2009-0218": "modifie"}


def test_un_texte_ne_se_signale_pas_lui_meme():
    titre = "Arrêté n° 2016-199 portant modification de l'Arrêté 2016-199"
    assert det.relations_citees(titre, "", "2016-199") == {}


def test_abroger_et_remplacer_vaut_abrogation_pas_modification():
    titre = "Décret n° 2020-100 abrogeant et remplaçant le décret n° 2010-050"
    assert det.relations_citees(titre, "", "2020-100") == {"2010-050": "abroge"}


# ── Garde-fous du constat ────────────────────────────────────────────────────

def _faux_point(identifiant, titre):
    class P:
        pass
    p = P()
    p.id = identifiant
    p.payload = {"title": titre}
    return p


def test_un_texte_anterieur_ne_peut_pas_perimer_un_texte_posterieur():
    """Le défaut réel du premier passage : la relation lue à l'envers."""
    fiches = {"2008-0064": [_faux_point(1, "Décret n°2008-0064/PRE")]}
    signalements = {"2008-0064": {"modifie": 1}}
    signale_par = {"2008-0064": {"2007-0117"}}   # antérieur : à écarter
    marques, a_verifier = det.constat(fiches, signalements, signale_par)
    assert marques == [], "un texte de 2007 ne perime pas un texte de 2008"
    assert [e["numero"] for e in a_verifier] == ["2008-0064"]
    assert a_verifier[0]["ecartes_car_anterieurs"] == ["2007-0117"]


def test_sans_remplacant_identifie_rien_n_est_marque():
    fiches = {"2008-0103": [_faux_point(1, "Décret n° 2008-0103/PR/MJAP")]}
    marques, a_verifier = det.constat(fiches, {"2008-0103": {"abroge": 1}}, {})
    assert marques == []
    assert [e["numero"] for e in a_verifier] == ["2008-0103"]


def test_un_remplacant_posterieur_est_retenu():
    fiches = {"83-0208": [_faux_point(1, "Arrêté n°83-0208/PR/EDD")]}
    marques, a_verifier = det.constat(
        fiches, {"83-0208": {"abroge": 18}}, {"83-0208": {"2000-0002"}})
    assert a_verifier == []
    assert len(marques) == 1
    assert marques[0]["relation"] == "abroge"
    assert marques[0]["perime_par"] == ["2000-0002"]


def test_l_abrogation_l_emporte_sur_la_modification():
    fiches = {"83-0208": [_faux_point(1, "Arrêté n°83-0208")]}
    marques, _ = det.constat(
        fiches, {"83-0208": {"modifie": 9, "abroge": 1}}, {"83-0208": {"2000-0002"}})
    assert marques[0]["relation"] == "abroge"


def test_un_texte_absent_de_la_base_n_est_pas_marque():
    marques, a_verifier = det.constat({}, {"1950-001": {"abroge": 1}},
                                      {"1950-001": {"2000-0002"}})
    assert marques == [] and a_verifier == []


# ── Le schéma protège les deux champs ────────────────────────────────────────

def _fiche_minimale(**extra):
    base = {"document": "x", "title": "Arrêté n°83-0208", "source": "journalofficiel.dj",
            "type": "reglementation", "category": "energie", "original_id": "t1"}
    base.update(extra)
    return base


def test_le_schema_conserve_les_deux_champs():
    sortie = kb_schema.normalize_payload(
        _fiche_minimale(statut_juridique="abroge", perime_par="2000-0002"))
    assert sortie["statut_juridique"] == "abroge"
    assert sortie["perime_par"] == "2000-0002"


def test_le_schema_refuse_un_statut_hors_du_jeu_ferme():
    with pytest.raises(ValueError, match="statut_juridique invalide"):
        kb_schema.normalize_payload(
            _fiche_minimale(statut_juridique="perime", perime_par="2000-0002"))


def test_le_schema_refuse_un_statut_sans_texte_qui_le_perime():
    """Une mention invérifiable ne doit pas atteindre la base."""
    with pytest.raises(ValueError, match="sans perime_par"):
        kb_schema.normalize_payload(_fiche_minimale(statut_juridique="abroge"))


def test_une_fiche_sans_statut_reste_sans_statut():
    sortie = kb_schema.normalize_payload(_fiche_minimale())
    assert "statut_juridique" not in sortie
    assert "perime_par" not in sortie


# ── Mention dans le contexte envoyé à Claude ─────────────────────────────────

@pytest.fixture
def api():
    os.environ.setdefault("JWT_SECRET_KEY", "test-textes-perimes-32-caracteres-ok")
    import amiin_api
    return amiin_api


def _chunk(**meta):
    plein = {"source": "journalofficiel.dj", "title": "Arrêté n°83-0208",
             "category": "energie"}
    plein.update(meta)
    return {"id": "1", "document": "Tarif de 1983.", "metadata": plein}


def test_sans_statut_l_en_tete_ne_change_pas(api):
    contexte = api.build_context([_chunk()])
    assert "ABROGE" not in contexte and "MODIFIE" not in contexte


def test_un_texte_abroge_est_signale_avec_le_texte_qui_l_abroge(api):
    contexte = api.build_context(
        [_chunk(statut_juridique="abroge", perime_par="2000-0002")])
    assert "ABROGE" in contexte
    assert "2000-0002" in contexte
    assert "ne pas le presenter comme en vigueur" in contexte


def test_un_texte_modifie_est_signale_sans_etre_disqualifie(api):
    contexte = api.build_context(
        [_chunk(statut_juridique="modifie", perime_par="2019-342")])
    assert "MODIFIE" in contexte
    assert "2019-342" in contexte
    assert "ABROGE" not in contexte, "une modification n'est pas une abrogation"
    assert "en vigueur pour ce que la modification n'a pas touche" in contexte


def test_la_mention_n_efface_pas_le_texte_ni_l_en_tete(api):
    contexte = api.build_context(
        [_chunk(statut_juridique="abroge", perime_par="2000-0002")])
    assert "Tarif de 1983." in contexte, "le texte doit rester lisible"
    assert "journalofficiel.dj" in contexte
    assert "Arrêté n°83-0208" in contexte


def test_un_statut_inconnu_dans_le_payload_ne_casse_rien(api):
    """Ceinture : une vieille fiche portant une valeur hors jeu reste servie."""
    contexte = api.build_context([_chunk(statut_juridique="bizarre")])
    assert "Tarif de 1983." in contexte
    assert "bizarre" not in contexte


# ── Moisson du Journal officiel ──────────────────────────────────────────────
#
# La moisson est la source la plus sûre du numéro propre d'un texte : le champ
# `reference` du Journal officiel est renseigné sur 299 titres sur 300, là où
# l'expression régulière dépend de la façon dont le titre est tourné.

@pytest.mark.parametrize("reference, attendu", [
    ("2006-0013/PRE", "2006-0013"),
    ("2014-132/PR/MERN", "2014-132"),
    ("2000-0002/PR/MEFPP", "2000-0002"),
    ("83-0208", "83-0208"),
    ("  2006-0013/PRE  ", "2006-0013"),
])
def test_le_numero_se_lit_dans_la_reference_du_journal(reference, attendu):
    assert det.numero_de_reference(reference) == attendu


@pytest.mark.parametrize("reference", [None, "", "n/a", "2006", "sans numero"])
def test_une_reference_inutilisable_ne_donne_pas_de_numero(reference):
    """Mieux vaut pas de numéro qu'un numéro inventé : il servirait à marquer."""
    assert det.numero_de_reference(reference) is None


def _moisson(tmp_path, textes):
    import json
    chemin = tmp_path / "textes.jsonl"
    chemin.write_text("\n".join(json.dumps(t, ensure_ascii=False) for t in textes),
                      encoding="utf-8")
    return str(chemin)


def _vides():
    import collections
    return (collections.defaultdict(lambda: collections.Counter()),
            collections.defaultdict(set))


def test_la_moisson_fait_voir_une_abrogation_absente_de_la_base(tmp_path):
    """Le cas qui justifie la moisson : l'abrogeant n'est pas indexé.

    La base contient l'arrêté 83-0208 mais pas celui de 2000 qui l'abroge.
    Depuis la base seule, la relation est invisible.
    """
    chemin = _moisson(tmp_path, [{
        "reference": "2000-0002/PR/MEFPP",
        "titre": "Arrêté n° 2000-0002/PR/MEFPP abrogeant l'arrêté n° 83-0208 "
                 "portant modification des tarifs de l'électricité",
        "texte": "",
    }])
    signalements, signale_par = _vides()
    lus, ajoutees = det.ajouter_journal(signalements, signale_par, chemin)
    assert (lus, ajoutees) == (1, 1)
    assert signalements["83-0208"]["abroge"] == 1
    assert signale_par["83-0208"] == {"2000-0002"}


def test_la_moisson_n_elargit_pas_ce_qui_est_marque(tmp_path):
    """Garde-fou de périmètre : sans fiche en base, rien n'est proposé."""
    chemin = _moisson(tmp_path, [{
        "reference": "2000-0002/PR/MEFPP",
        "titre": "Arrêté n° 2000-0002 abrogeant l'arrêté n° 83-0208",
        "texte": "",
    }])
    signalements, signale_par = _vides()
    det.ajouter_journal(signalements, signale_par, chemin)
    entrees, a_verifier = det.constat({}, signalements, signale_par)
    assert entrees == [] and a_verifier == []


def test_un_texte_de_la_moisson_qui_se_cite_lui_meme_est_ignore(tmp_path):
    chemin = _moisson(tmp_path, [{
        "reference": "2000-0002/PR/MEFPP",
        "titre": "Arrêté n° 2000-0002 modifiant l'arrêté n° 2000-0002",
        "texte": "",
    }])
    signalements, signale_par = _vides()
    lus, ajoutees = det.ajouter_journal(signalements, signale_par, chemin)
    assert (lus, ajoutees) == (1, 0)
    assert dict(signalements) == {}


def test_la_moisson_tolere_une_ligne_illisible(tmp_path):
    """Un fichier de 58 000 lignes ne doit pas tomber sur une ligne tronquée."""
    chemin = tmp_path / "textes.jsonl"
    chemin.write_text(
        '{"reference": "2000-0002/PRE", "titre": "Arrêté n° 2000-0002 '
        'abrogeant l\'arrêté n° 83-0208", "texte": ""}\n'
        '{"reference": "tronq\n'
        '\n',
        encoding="utf-8")
    signalements, signale_par = _vides()
    lus, ajoutees = det.ajouter_journal(signalements, signale_par, str(chemin))
    assert (lus, ajoutees) == (1, 1)


def test_la_chronologie_vaut_aussi_pour_la_moisson(tmp_path):
    """Un texte antérieur ne périme pas un texte postérieur, moisson ou pas."""
    chemin = _moisson(tmp_path, [{
        "reference": "2007-0117/PR/MH",
        "titre": "Décret n° 2007-0117 modifiant le décret n° 2008-0064",
        "texte": "",
    }])
    signalements, signale_par = _vides()
    det.ajouter_journal(signalements, signale_par, chemin)
    fiches = {"2008-0064": [_faux_point(1, "Décret n°2008-0064/PRE")]}
    entrees, a_verifier = det.constat(fiches, signalements, signale_par)
    assert entrees == [], "2007 ne peut pas perimer 2008"
    assert [e["numero"] for e in a_verifier] == ["2008-0064"]


# ── Abrogation tacite des textes qui fixent une valeur ───────────────────────
#
# Le cas réel : trois arrêtés « portant modification des Tarifs de vente
# d'énergie électrique » (2001, 2005, 2007) se succèdent sans qu'aucun n'abroge
# le précédent. L'abrogation écrite ne les voit pas.

_TARIF_2000 = {
    "reference": "2000-0002 /MERN",
    "date": "2000-01-15",
    "titre": "Arrêté n° 2000-0002 /MERN Abrogeant l'arrêté 83-0208/PR/ED et "
             "portant modification des tarifs de Vente d'Énergie Électrique "
             "et des Redevances Accessoires",
    "texte": "",
}
_TARIF_2016 = {
    "reference": "2016-199/PR/MERN",
    "date": "2016-03-22",
    "titre": "Arrêté n° 2016-199/PR/MERN portant modification des Tarifs de "
             "vente d'Energie Electrique et des Redevances Accessoires.",
    "texte": "",
}


def _fiches_de(numero, titre):
    return {numero: [_faux_point(1, titre)]}


def test_un_tarif_refixe_plus_tard_est_signale_sans_abrogation_ecrite(tmp_path):
    chemin = _moisson(tmp_path, [_TARIF_2000, _TARIF_2016])
    fiches = _fiches_de("2000-0002", _TARIF_2000["titre"] + " | Art. 1 à 4")
    trouves = det.abrogations_tacites(chemin, fiches, deja_marques=set())
    assert [e["numero"] for e in trouves] == ["2000-0002"]
    assert trouves[0]["relation"] == "remplace_tacitement"
    assert trouves[0]["perime_par"] == ["2016-199"]


def test_le_texte_le_plus_recent_n_est_jamais_signale_lui_meme(tmp_path):
    chemin = _moisson(tmp_path, [_TARIF_2000, _TARIF_2016])
    fiches = _fiches_de("2016-199", _TARIF_2016["titre"])
    assert det.abrogations_tacites(chemin, fiches, deja_marques=set()) == []


def test_un_constat_ecrit_l_emporte_sur_le_deduit(tmp_path):
    """On ne superpose pas une déduction à une abrogation réellement écrite."""
    chemin = _moisson(tmp_path, [_TARIF_2000, _TARIF_2016])
    fiches = _fiches_de("2000-0002", _TARIF_2000["titre"])
    trouves = det.abrogations_tacites(chemin, fiches, deja_marques={"2000-0002"})
    assert trouves == []


def test_un_texte_qui_ne_fixe_aucune_valeur_echappe_a_la_regle(tmp_path):
    """La règle ne vaut que pour les valeurs : un texte normatif s'accumule.

    Deux décrets peuvent créer deux organes sans que le second efface le
    premier. Appliquer « le plus récent fait foi » écarterait des textes en
    vigueur, ce qui est pire que le silence qu'on corrige.
    """
    chemin = _moisson(tmp_path, [
        {"reference": "2009-0218/PR/MERN", "date": "2009-09-01",
         "titre": "Décret n° 2009-0218/PR/MERN portant création de la "
                  "Commission Nationale de l'Energie.", "texte": ""},
        {"reference": "2019-342/PR/MERN", "date": "2019-11-01",
         "titre": "Décret n° 2019-342/PR/MERN portant création de la "
                  "Commission Nationale de l'Energie.", "texte": ""},
    ])
    fiches = _fiches_de("2009-0218", "Décret n° 2009-0218/PR/MERN portant "
                                     "création de la Commission Nationale de l'Energie.")
    assert det.abrogations_tacites(chemin, fiches, deja_marques=set()) == []


def test_un_numero_nu_porte_par_deux_textes_ne_fait_pas_un_remplacement(tmp_path):
    """Le défaut réel du premier passage de la règle tacite.

    « 2020-084 » désigne à la fois un décret sur un projet solaire et un
    arrêté sur la bourse d'excellence. La règle annonçait le premier
    « remplacé » par un texte sur les bourses.
    """
    chemin = _moisson(tmp_path, [
        {"reference": "2020-084/PR/MENSUR", "date": "2020-08-06",
         "titre": "Arrêté n° 2020-084/PR/MENSUR fixant le montant de la "
                  "contribution des établissements publics à la Bourse "
                  "d'excellence pour la rentrée", "texte": ""},
        {"reference": "2026-109/PR/MENSUR", "date": "2026-07-14",
         "titre": "Arrêté n° 2026-109/PR/MENSUR fixant le montant de la "
                  "contribution des établissements publics à la bourse "
                  "d'excellence pour la rentrée", "texte": ""},
    ])
    # En base, 2020-084 est l'AUTRE texte : le décret sur le projet solaire.
    fiches = _fiches_de("2020-084", "Décret n° 2020-084/PR/MERN portant "
                                    "approbation de l'évaluation préalable du "
                                    "projet solaire. | Art. 1 à 3")
    assert det.abrogations_tacites(chemin, fiches, deja_marques=set()) == [], \
        "un projet solaire n'est pas remplace par une bourse d'excellence"


def test_l_objet_se_lit_meme_quand_le_titre_commence_par_abrogeant():
    """L'arrêté 2000-0002 énonce son objet APRÈS la clause « Abrogeant … »."""
    mots = det._mots_objet(_TARIF_2000["titre"])
    assert {"tarifs", "energie", "electrique"} <= mots


# ── Nommer le texte remplaçant en entier ─────────────────────────────────────

def test_un_numero_unique_est_remplace_par_la_reference_complete(tmp_path):
    index = det.references_du_fonds(_moisson(tmp_path, [_TARIF_2016]))
    reference, ambigu = det.qualifier("2016-199", index, set())
    assert (reference, ambigu) == ("2016-199/PR/MERN", False)


def test_un_numero_partage_se_tranche_par_l_objet(tmp_path):
    """Deux textes portent « 2016-199 » : c'est l'objet qui désigne le bon."""
    index = det.references_du_fonds(_moisson(tmp_path, [
        _TARIF_2016,
        {"reference": "2016-199/PR/MAMCBW", "date": "2016-03-22",
         "titre": "Arrêté n° 2016-199/PR/MAMCBW portant nomination au "
                  "ministère de l'agriculture", "texte": ""},
    ]))
    cible = det._mots_objet(_TARIF_2000["titre"])
    reference, ambigu = det.qualifier("2016-199", index, cible)
    assert (reference, ambigu) == ("2016-199/PR/MERN", False)


def test_un_numero_indepartageable_reste_nu_et_est_signale(tmp_path):
    """Mieux vaut une référence vague qu'une référence fausse."""
    index = det.references_du_fonds(_moisson(tmp_path, [
        {"reference": "2016-199/PR/A", "date": "2016-01-01",
         "titre": "Arrêté n° 2016-199/PR/A portant nomination", "texte": ""},
        {"reference": "2016-199/PR/B", "date": "2016-01-01",
         "titre": "Arrêté n° 2016-199/PR/B portant nomination", "texte": ""},
    ]))
    reference, ambigu = det.qualifier("2016-199", index, {"tarifs"})
    assert (reference, ambigu) == ("2016-199", True)


def test_un_numero_inconnu_du_fonds_est_rendu_tel_quel(tmp_path):
    index = det.references_du_fonds(_moisson(tmp_path, [_TARIF_2016]))
    assert det.qualifier("1999-999", index, set()) == ("1999-999", False)


# ── Le nouveau statut, du schéma jusqu'au contexte ───────────────────────────

def test_le_schema_connait_le_remplacement_tacite():
    assert "remplace_tacitement" in kb_schema.STATUTS_JURIDIQUES
    garde = kb_schema.normalize_payload(dict(
        original_id="x:1", document="Tarif de 2000.", title="Arrêté 2000-0002",
        type="loi_article", source="journalofficiel.dj", theme="energie",
        statut_juridique="remplace_tacitement", perime_par="2016-199/PR/MERN"))
    assert garde["statut_juridique"] == "remplace_tacitement"
    assert garde["perime_par"] == "2016-199/PR/MERN"


def test_claude_est_averti_que_les_montants_sont_depasses(api):
    contexte = api.build_context(
        [_chunk(statut_juridique="remplace_tacitement",
                perime_par="2016-199/PR/MERN")])
    assert "DEPASSES" in contexte
    assert "2016-199/PR/MERN" in contexte
    assert "ABROGE" not in contexte, "rien n'abroge ce texte : ne pas le pretendre"
    assert "Tarif de 1983." in contexte, "le texte doit rester lisible"
