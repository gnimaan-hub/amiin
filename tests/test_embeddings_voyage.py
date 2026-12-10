# -*- coding: utf-8 -*-
"""Tests hors réseau du module d'embedding et de la copie Voyage de la base.

Aucun appel à Voyage, Jina ni Qdrant : `requests.post` et le client Qdrant
sont remplacés. Ces tests protègent ce qui fausserait la comparaison
Jina / Voyage sans aucune erreur visible.
"""

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tests", "rag_eval"))

import embeddings as E  # noqa: E402


class _Reponse:
    def __init__(self, statut, corps=None, texte=""):
        self.status_code, self._corps, self.text = statut, corps, texte

    def json(self):
        return self._corps


@pytest.fixture
def appels(monkeypatch):
    """Rejoue une file de réponses et garde les corps envoyés."""
    etat = {"file": [], "envoyes": []}

    def faux_post(url, json=None, timeout=None, headers=None):
        etat["envoyes"].append({"url": url, "json": json, "headers": headers})
        return etat["file"].pop(0)

    monkeypatch.setattr(E.requests, "post", faux_post)
    monkeypatch.setattr(E.time, "sleep", lambda s: None)
    return etat


def test_voyage_remet_les_vecteurs_dans_l_ordre_d_envoi(appels):
    appels["file"].append(_Reponse(200, {
        "data": [{"index": 1, "embedding": [0.2]}, {"index": 0, "embedding": [0.1]}],
        "usage": {"total_tokens": 7}}))
    vecteurs, jetons = E.voyage(["a", "b"], "document", "cle")
    assert vecteurs == [[0.1], [0.2]]
    assert jetons == 7


@pytest.mark.parametrize("entree,attendu", [
    ("retrieval.query", "query"), ("retrieval.passage", "document"),
    ("query", "query"), ("document", "document")])
def test_types_jina_traduits_pour_voyage(appels, entree, attendu):
    appels["file"].append(_Reponse(200, {"data": [{"index": 0, "embedding": [1.0]}]}))
    E.voyage(["x"], entree, "cle")
    corps = appels["envoyes"][0]["json"]
    assert corps["input_type"] == attendu
    assert corps["model"] == "voyage-4-large"
    assert corps["output_dimension"] == 1024


def test_voyage_reprend_apres_un_429(appels):
    appels["file"] += [_Reponse(429, texte="trop vite"),
                       _Reponse(200, {"data": [{"index": 0, "embedding": [1.0]}]})]
    vecteurs, _ = E.voyage(["x"], "query", "cle")
    assert vecteurs == [[1.0]] and len(appels["envoyes"]) == 2


def test_une_erreur_400_est_definitive(appels):
    appels["file"].append(_Reponse(400, texte="mauvais modèle"))
    with pytest.raises(E.ErreurEmbedding):
        E.voyage(["x"], "query", "cle")
    assert len(appels["envoyes"]) == 1


def test_nombre_de_vecteurs_incoherent_refuse(appels):
    appels["file"].append(_Reponse(200, {"data": [{"index": 0, "embedding": [1.0]}]}))
    with pytest.raises(E.ErreurEmbedding):
        E.voyage(["x", "y"], "document", "cle")


def test_cle_absente_refusee_sans_appel(appels):
    with pytest.raises(E.ErreurEmbedding):
        E.voyage(["x"], "query", "")
    assert appels["envoyes"] == []


# ── Construction de la collection ────────────────────────────────────────────

import construire_collection_voyage as C  # noqa: E402


def test_lots_respectent_le_plafond_de_jetons():
    long = "x" * int(C.JETONS_MAX_PAR_LOT * C.CARS_PAR_JETON * 0.6)
    fiches = [(i, {"document": long}) for i in range(5)]
    decoupe = list(C.lots(fiches))
    assert [len(l) for l in decoupe] == [1, 1, 1, 1, 1]
    assert sum(len(l) for l in decoupe) == 5


def test_lots_respectent_le_plafond_de_textes():
    fiches = [(i, {"document": "court"}) for i in range(300)]
    tailles = [len(l) for l in C.lots(fiches)]
    assert max(tailles) <= C.TEXTES_MAX_PAR_LOT and sum(tailles) == 300


@pytest.mark.parametrize("cible", ["djibouti_knowledge", "ma_source"])
def test_ecriture_refusee_dans_la_production_ou_la_source(cible):
    argv = ["--cible", cible] + (["--source", "ma_source"] if cible == "ma_source" else [])
    with pytest.raises(SystemExit) as e:
        C.main(argv)
    assert "Refusé" in str(e.value)


# ── Garde-fou du banc de mesure ──────────────────────────────────────────────

@pytest.mark.parametrize("fournisseur,collection", [
    ("voyage", "djibouti_knowledge"), ("jina", "djibouti_knowledge_voyage4")])
def test_score_refuse_un_modele_sur_la_mauvaise_collection(monkeypatch, fournisseur, collection):
    os.environ.setdefault("JWT_SECRET_KEY", "test-secret-pour-pytest-uniquement-32o")
    import amiin_api
    import score
    monkeypatch.setattr(amiin_api, "_load_env_key", lambda nom: "valeur-factice")
    monkeypatch.setattr(amiin_api, "QDRANT_COLLECTION", amiin_api.QDRANT_COLLECTION)
    monkeypatch.setattr(amiin_api, "qdrant_client", None)
    with pytest.raises(SystemExit) as e:
        score.charger_api(False, fournisseur=fournisseur, collection=collection)
    assert "Refusé" in str(e.value)


# ── Bascule de production : fournisseur et collection actifs (10/12/2026) ────

@pytest.fixture
def config(monkeypatch):
    """Isole la configuration : ni variables d'environnement ni .env réels."""
    valeurs = {}
    monkeypatch.setattr(E, "lire_cle", lambda nom, racine=None: valeurs.get(nom, ""))
    return valeurs


def test_voyage_par_defaut_des_que_sa_cle_existe(config):
    config["VOYAGE_API_KEY"] = "k"
    assert E.fournisseur_actif() == "voyage"
    assert E.collection_active() == E.COLLECTION_VOYAGE
    assert E.modele_actif() == "voyage-4-large"


def test_repli_jina_sans_cle_voyage(config):
    assert E.fournisseur_actif() == "jina"
    assert E.collection_active() == E.COLLECTION_JINA


def test_retour_arriere_par_variable(config):
    config.update(VOYAGE_API_KEY="k", EMBEDDINGS_PROVIDER="jina")
    assert E.collection_active() == "djibouti_knowledge"


@pytest.mark.parametrize("fournisseur,collection", [
    ("voyage", "djibouti_knowledge"), ("jina", "djibouti_knowledge_voyage4")])
def test_collection_imposee_incompatible_refusee(config, fournisseur, collection):
    config.update(EMBEDDINGS_PROVIDER=fournisseur, QDRANT_COLLECTION=collection,
                  VOYAGE_API_KEY="k")
    with pytest.raises(E.ErreurEmbedding):
        E.collection_active()


def test_fournisseur_inconnu_refuse(config):
    config["EMBEDDINGS_PROVIDER"] = "openai"
    with pytest.raises(E.ErreurEmbedding):
        E.fournisseur_actif()


def test_vectoriser_decoupe_en_lots_et_garde_l_ordre(config, monkeypatch):
    config.update(VOYAGE_API_KEY="k")
    appels = []

    def faux_voyage(lot, type_texte, cle, modele=None, **_):
        appels.append((len(lot), type_texte, modele))
        return [[float(t)] for t in lot], len(lot)

    monkeypatch.setattr(E, "voyage", faux_voyage)
    textes = [str(i) for i in range(300)]
    vecteurs, jetons = E.vectoriser(textes, "document")
    assert [v[0] for v in vecteurs] == list(range(300))
    assert jetons == 300
    assert [a[0] for a in appels] == [128, 128, 44]
    assert {a[1] for a in appels} == {"document"} and {a[2] for a in appels} == {"voyage-4-large"}


def test_vectoriser_coupe_un_lot_trop_long_en_caracteres():
    longs = ["x" * 100_000] * 5
    assert [len(l) for l in E._decouper(longs, "voyage")] == [2, 2, 1]


def test_tarif_embedding_suit_le_fournisseur(monkeypatch):
    import usage
    monkeypatch.delenv("EMBED_USD_PER_MILLION", raising=False)
    monkeypatch.setattr(E, "fournisseur_actif", lambda: "voyage")
    assert usage._tarif_embedding() == 0.12
    monkeypatch.setattr(E, "fournisseur_actif", lambda: "jina")
    monkeypatch.delenv("JINA_USD_PER_MILLION", raising=False)
    assert usage._tarif_embedding() == 0.05


def test_synchronisation_detecte_ajouts_modifs_et_retraits():
    import synchroniser_sauvegarde_jina as S
    h = S.empreinte
    source = {"a": (h({"x": 1}), {}), "b": (h({"x": 2}), {}), "c": (h({"x": 3}), {})}
    cible = {"a": (h({"x": 1}), {}), "b": (h({"x": 99}), {}), "z": (h({}), {})}
    a_ecrire, a_retirer = S.ecarts(source, cible)
    assert sorted(a_ecrire) == ["b", "c"] and a_retirer == ["z"]


# ── Pénalité du fonds du Journal officiel (10/12/2026) ───────────────────────

class _Hit:
    def __init__(self, id_, score, theme):
        self.id, self.score, self.payload = id_, score, {"document": "x", "theme": theme}


class _FauxQdrant:
    def __init__(self):
        self.requetes = []

    def search_batch(self, collection_name, requests):
        self.requetes = requests
        return [[_Hit("redigee", 0.70, "edd_tarifs")],              # distance 0,30
                [_Hit("jo-proche", 0.75, "jo_fonds"),               # 0,25 + 0,10 = 0,35
                 _Hit("jo-tres-proche", 0.85, "jo_fonds")]]         # 0,15 + 0,10 = 0,25


def test_le_jo_ne_passe_devant_que_s_il_est_nettement_plus_proche(monkeypatch):
    os.environ.setdefault("JWT_SECRET_KEY", "test-secret-pour-pytest-uniquement-32o")
    import amiin_api
    faux = _FauxQdrant()
    monkeypatch.setattr(amiin_api, "qdrant_client", faux)
    monkeypatch.setattr(amiin_api, "PENALITE_JO", 0.10)
    fiches = amiin_api._search_with_embedding([0.0], 3)
    assert [f["id"] for f in fiches] == ["jo-tres-proche", "redigee", "jo-proche"]
    assert len(faux.requetes) == 2
    hors_jo, seulement_jo = faux.requetes
    assert any(c.key == "theme" for c in hors_jo.filter.must_not)
    assert any(c.key == "theme" for c in seulement_jo.filter.must)


# ── Niveaux de source, plafond, mention d'origine (10/12/2026) ───────────────

def _api():
    os.environ.setdefault("JWT_SECRET_KEY", "test-secret-pour-pytest-uniquement-32o")
    import amiin_api
    return amiin_api


def _fiche(id_, distance, **meta):
    return {"id": id_, "distance": distance, "document": "", "metadata": meta}


def test_niveaux_de_source():
    api = _api()
    assert api.niveau_source({"theme": "edd_tarifs", "type": "fiche_pratique"}) == 1
    assert api.niveau_source({"theme": "code_civil", "type": "loi_article"}) == 2
    assert api.niveau_source({"theme": "jo_fonds", "type": "loi_article"}) == 3
    # Un texte abrogé ou dépassé hors du JO est traité comme le JO…
    assert api.niveau_source({"theme": "metiers_energie", "type": "reglementation",
                              "statut_juridique": "abroge"}) == 3
    assert api.niveau_source({"theme": "metiers_energie",
                              "statut_juridique": "remplace_tacitement"}) == 3
    # … mais un texte seulement modifié reste en vigueur.
    assert api.niveau_source({"theme": "code_travail", "type": "loi_article",
                              "statut_juridique": "modifie"}) == 2


def test_plafond_niveau_3_laisse_place_aux_fiches(monkeypatch):
    api = _api()
    monkeypatch.setattr(api, "MAX_FICHES_NIVEAU_3", 2)
    fiches = [_fiche("jo1", 0.10, theme="jo_fonds"), _fiche("jo2", 0.11, theme="jo_fonds"),
              _fiche("jo3", 0.12, theme="jo_fonds"), _fiche("a", 0.30, theme="x"),
              _fiche("b", 0.31, theme="y")]
    assert [f["id"] for f in api.selectionner_finales(fiches, 4)] == ["jo1", "jo2", "a", "b"]


def test_plafond_ne_vide_pas_la_reponse_quand_seul_le_jo_repond(monkeypatch):
    api = _api()
    monkeypatch.setattr(api, "MAX_FICHES_NIVEAU_3", 2)
    fiches = [_fiche("jo%d" % i, 0.1 + i / 100, theme="jo_fonds") for i in range(5)]
    assert len(api.selectionner_finales(fiches, 4)) == 4


def test_texte_abroge_hors_jo_penalise(monkeypatch):
    api = _api()

    class Q(_FauxQdrant):
        def search_batch(self, collection_name, requests):
            h = _Hit("vieux-tarif", 0.80, "metiers_energie")
            h.payload["statut_juridique"] = "abroge"
            return [[h, _Hit("tarif-2020", 0.75, "edd_tarifs")], []]

    monkeypatch.setattr(api, "qdrant_client", Q())
    monkeypatch.setattr(api, "PENALITE_JO", 0.10)
    assert [f["id"] for f in api._search_with_embedding([0.0], 2)] == ["tarif-2020", "vieux-tarif"]


def test_mention_origine_du_jo():
    api = _api()
    m = api._mention_origine({"theme": "jo_fonds",
                              "loi": "Arrêté n°83-0208/PR/EDD portant modification des tarifs"})
    assert "de 1983" in m and "Journal officiel" in m
    assert "de 2009" in api._mention_origine({"theme": "jo_fonds", "title": "Arrêté n° 2009-0293/PR/MERN"})
    assert "de 2011" in api._mention_origine({"theme": "jo_fonds", "title": "Loi n° 152/AN/11/6ème L"})
    assert api._mention_origine({"theme": "edd_tarifs", "title": "Tarifs EDD"}) == ""
    contexte = api.build_context([_fiche("x", 0.2, theme="jo_fonds", title="Loi n° 212/AN/82", source="journalofficiel.dj")])
    assert "texte d'origine de 1982" in contexte
