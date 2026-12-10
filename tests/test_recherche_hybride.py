# -*- coding: utf-8 -*-
"""Recherche par mots exacts : détection des références et réservation de places.

Aucun réseau : Qdrant et le vecteur de question sont remplacés. Ce qui est
vérifié, c'est la logique — quelles références sont reconnues, quel filtre est
construit, et comment les places se partagent entre mots exacts et sens.
"""

import pytest


# ── Détection des références ─────────────────────────────────────────────────

@pytest.mark.parametrize("question, attendu", [
    ("Que dit la demarche PROC-29 ?", ["PROC 29"]),
    ("que dit proc 29", ["PROC 29"]),
    ("Que dit l'arrete 2016-199 sur les tarifs ?", ["2016 199"]),
    ("Que dit le decret n° 2026-105 ?", ["2026 105"]),
    ("Que prevoit la loi 212/AN/07 ?", ["212 AN 07"]),
    ("Que dit l'article 148 du Code de l'environnement ?", ["article 148"]),
    ("Que dit l'art. 45 du Code du travail ?", ["article 45"]),
])
def test_references_reconnues(api, question, attendu):
    assert api.extraire_references(question) == attendu


@pytest.mark.parametrize("question", [
    "Comment payer ma facture d'eau ?",
    "Qui est le ministre de la Sante ?",
    "Quel est le taux de cotisation CNSS ?",
    "Sidee baan u helaa kaarka aqoonsiga qaranka?",
])
def test_questions_ordinaires_sans_reference(api, question):
    """La très grande majorité des questions ne doit rien déclencher."""
    assert api.extraire_references(question) == []


def test_plusieurs_references_dans_une_question(api):
    trouvees = api.extraire_references(
        "L'arrete 2016-199 modifie-t-il l'article 12 ?")
    assert "2016 199" in trouvees
    assert "article 12" in trouvees


def test_proc_29_ne_vaut_pas_proc_290(api):
    """Le tokeniseur `word` fait de « 290 » un jeton distinct de « 29 »."""
    assert api.extraire_references("PROC-290") == ["PROC 290"]
    assert api.extraire_references("PROC-29") == ["PROC 29"]


# ── Filtre envoyé à Qdrant ───────────────────────────────────────────────────

def test_filtre_porte_sur_le_champ_demande(api):
    for champ in ("title", "document"):
        filtre = api._filtre_references(["PROC 29"], champ)
        assert [condition.key for condition in filtre.should] == [champ]
        assert filtre.should[0].match.text == "PROC 29"


def test_filtre_accepte_plusieurs_references(api):
    filtre = api._filtre_references(["PROC 29", "article 12"], "title")
    assert [condition.key for condition in filtre.should] == ["title", "title"]
    assert [c.match.text for c in filtre.should] == ["PROC 29", "article 12"]


def test_le_titre_est_interroge_avant_le_corps(hybride_active, monkeypatch):
    """Mesuré le 09/12/2026 : une fiche qui cite la référence dans son corps
    peut être plus proche de la question que la fiche qui EST le texte visé.
    Le titre doit donc être épuisé d'abord, le corps ne servant qu'en secours.
    """
    api = hybride_active
    champs = []

    def faux_recherche(embedding, k, query_filter=None, **kw):
        champ = query_filter.should[0].key
        champs.append(champ)
        return [_fiche("la_bonne", 0.9, "Loi n 129/AN/21")] if champ == "title" else [
            _fiche("la_citante", 0.2, "Dispositions diverses")]

    monkeypatch.setattr(api, "_search_with_embedding", faux_recherche)
    obtenu = api.fusionner_references("Que ratifie la loi 129/AN/21 ?", [0.0],
                                      [_fiche("sens1", 0.1)])
    assert champs == ["title"], "le corps ne doit pas etre interroge si le titre repond"
    assert obtenu[0]["id"] == "la_bonne"


def test_le_corps_sert_de_secours_si_aucun_titre_ne_porte_la_reference(hybride_active, monkeypatch):
    api = hybride_active
    champs = []

    def faux_recherche(embedding, k, query_filter=None, **kw):
        champ = query_filter.should[0].key
        champs.append(champ)
        return [] if champ == "title" else [_fiche("la_citante", 0.2)]

    monkeypatch.setattr(api, "_search_with_embedding", faux_recherche)
    obtenu = api.fusionner_references("Que ratifie la loi 129/AN/21 ?", [0.0],
                                      [_fiche("sens1", 0.1)])
    assert champs == ["title", "document"]
    assert obtenu[0]["id"] == "la_citante"


# ── Partage des places ───────────────────────────────────────────────────────

def _fiche(identifiant, distance, titre="?"):
    return {"id": identifiant, "document": "", "distance": distance,
            "metadata": {"title": titre}}


@pytest.fixture
def hybride_active(api, monkeypatch):
    monkeypatch.setattr(api, "RECHERCHE_HYBRIDE", True)
    monkeypatch.setattr(api, "MAX_FICHES_EXACTES", 2)
    monkeypatch.setattr(api, "TOP_K_FINAL", 4)
    return api


def test_sans_reference_rien_ne_change(hybride_active, monkeypatch):
    api = hybride_active
    appels = []
    monkeypatch.setattr(api, "_search_with_embedding",
                        lambda *a, **k: appels.append(1) or [])
    sens = [_fiche("a", 0.1), _fiche("b", 0.2)]
    assert api.fusionner_references("Comment payer ma facture ?", [0.0], sens) == sens
    assert appels == [], "aucune recherche exacte ne doit partir"


def test_drapeau_desactive_rien_ne_change(api, monkeypatch):
    monkeypatch.setattr(api, "RECHERCHE_HYBRIDE", False)
    monkeypatch.setattr(api, "_search_with_embedding",
                        lambda *a, **k: pytest.fail("ne doit pas être appelé"))
    sens = [_fiche("a", 0.1)]
    assert api.fusionner_references("PROC-29 ?", [0.0], sens) == sens


def test_les_fiches_exactes_passent_devant(hybride_active, monkeypatch):
    api = hybride_active
    monkeypatch.setattr(api, "_search_with_embedding",
                        lambda emb, k, **kw: [_fiche("exacte1", 0.9, "PROC-29"),
                                              _fiche("exacte2", 0.95)][:k])
    sens = [_fiche("sens1", 0.1), _fiche("sens2", 0.2),
            _fiche("sens3", 0.3), _fiche("sens4", 0.4)]
    obtenu = api.fusionner_references("Que dit PROC-29 ?", [0.0], sens)
    assert [f["id"] for f in obtenu] == ["exacte1", "exacte2", "sens1", "sens2"]
    assert len(obtenu) == api.TOP_K_FINAL


def test_pas_de_doublon_si_le_sens_avait_deja_la_fiche(hybride_active, monkeypatch):
    api = hybride_active
    monkeypatch.setattr(api, "_search_with_embedding",
                        lambda emb, k, **kw: [_fiche("commune", 0.5)])
    sens = [_fiche("commune", 0.5), _fiche("sens1", 0.1), _fiche("sens2", 0.2)]
    obtenu = api.fusionner_references("Que dit PROC-29 ?", [0.0], sens)
    assert [f["id"] for f in obtenu] == ["commune", "sens1", "sens2"]


def test_aucune_fiche_exacte_laisse_le_sens_intact(hybride_active, monkeypatch):
    api = hybride_active
    monkeypatch.setattr(api, "_search_with_embedding", lambda *a, **k: [])
    sens = [_fiche("sens1", 0.1), _fiche("sens2", 0.2)]
    assert api.fusionner_references("Que dit PROC-29 ?", [0.0], sens) == sens


def test_echec_qdrant_ne_prive_pas_claude_du_contexte(hybride_active, monkeypatch):
    """Une recherche hybride cassée doit dégrader, pas supprimer le contexte."""
    api = hybride_active

    def tombe(*args, **kwargs):
        raise RuntimeError("index plein texte absent")

    monkeypatch.setattr(api, "_search_with_embedding", tombe)
    sens = [_fiche("sens1", 0.1), _fiche("sens2", 0.2)]
    assert api.fusionner_references("Que dit PROC-29 ?", [0.0], sens) == sens
