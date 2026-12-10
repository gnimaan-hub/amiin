"""Tests du contrôle d'intégrité porté par le serveur (`surveillance.py`).

Aucun appel réseau, aucune base : Qdrant, les embeddings, PostgreSQL et l'envoi
d'e-mail sont remplacés. Ce qui est testé, c'est la logique de décision — quand
on alerte, quand on se tait, et quand on relève la référence.
"""

import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import surveillance  # noqa: E402


# ── Fausse base : la référence vit en mémoire le temps du test ────────────────

class FausseBase:
    def __init__(self):
        self.lignes = {}
        self.envoyes = []

    def reference(self, collection):
        return dict(self.lignes[collection]) if collection in self.lignes else None

    def fixer(self, collection, fiches, note=""):
        ligne = self.lignes.setdefault(collection, {"collection": collection})
        ligne.update({"fiches_attendues": fiches, "fixee_le": "maintenant",
                      "note": note})
        return dict(ligne)

    def noter(self, collection, etat, alerte):
        ligne = self.lignes.setdefault(collection, {"collection": collection})
        ligne["dernier_etat"] = etat
        if alerte:
            ligne["derniere_alerte"] = datetime.now(timezone.utc)


@pytest.fixture
def base(monkeypatch):
    faux = FausseBase()
    monkeypatch.setattr(surveillance, "reference", faux.reference)
    monkeypatch.setattr(surveillance, "fixer_reference", faux.fixer)
    monkeypatch.setattr(surveillance, "_noter_passage", faux.noter)
    monkeypatch.setattr(surveillance, "_alerter", _alerter_espion(faux))
    return faux


def _alerter_espion(faux):
    vrai = surveillance._alerter

    def espion(rapport, alertes, envoyer):
        faux.envoyes.append(list(alertes))
        return vrai(rapport, alertes, envoyer)
    return espion


class FauxQdrant:
    def __init__(self, fiches=100, dimension=1024, titres=None, lever=None):
        self.fiches, self.dimension, self.lever = fiches, dimension, lever
        self.titres = titres if titres is not None else ["Acte de Naissance (PROC-10)"]

    def count(self, collection, exact=True):
        if self.lever:
            raise RuntimeError(self.lever)
        return type("C", (), {"count": self.fiches})()

    def get_collection(self, collection):
        params = type("P", (), {"size": self.dimension})()
        return type("I", (), {"config": type("C", (), {"params": type("Q", (), {
            "vectors": params})()})()})()

    def search(self, collection, query_vector, limit, with_payload):
        return [type("H", (), {"payload": {"title": t}})() for t in self.titres[:limit]]


@pytest.fixture
def monde(monkeypatch, base):
    """Tout est branché et sain : à chaque test de dérégler une seule chose."""
    faux_qc = FauxQdrant()
    monkeypatch.setattr(surveillance, "_client_qdrant", lambda: faux_qc)
    monkeypatch.setattr(surveillance, "_controle_stockage",
                        lambda: {"ok": True, "utilise_mo": 103.0,
                                 "limite_mo": 1024.0, "part": 0.1})
    monkeypatch.setattr(surveillance.E, "collection_active", lambda: "ma_collection")
    monkeypatch.setattr(surveillance.E, "fournisseur_actif", lambda: "voyage")
    monkeypatch.setattr(surveillance.E, "lire_cle", lambda nom: "cle-de-test")
    monkeypatch.setattr(surveillance.E, "voyage",
                        lambda textes, type_texte, cle: ([[0.0] * 1024], None))
    monkeypatch.setenv("SURVEILLANCE_EMAIL", "veille@exemple.dj")
    monkeypatch.setenv("SMTP_FROM", "Amiin <no-reply@exemple.dj>")
    return faux_qc


# ── Nombre de fiches ─────────────────────────────────────────────────────────

def test_premiere_vue_ouvre_la_reference_sans_alerter(monde, base):
    """Une collection jamais vue n'est pas une anomalie : on pose le repère."""
    r = surveillance.verifier(envoyer=False)
    assert r["etat"] == "ok"
    assert r["controles"]["fiches"]["nouvelle"] is True
    assert base.lignes["ma_collection"]["fiches_attendues"] == 100


def test_une_baisse_declenche_l_alerte(monde, base):
    base.fixer("ma_collection", 100, "etat initial")
    monde.fiches = 60
    r = surveillance.verifier(envoyer=False)
    assert r["etat"] == "alerte"
    assert r["controles"]["fiches"]["manquantes"] == 40
    assert "BAISSE" in base.envoyes[-1][0]


def test_une_hausse_releve_la_reference(monde, base):
    """Sinon la prochaine baisse se mesurerait a un repere perime."""
    base.fixer("ma_collection", 100)
    monde.fiches = 30461
    r = surveillance.verifier(envoyer=False)
    assert r["etat"] == "ok"
    assert base.lignes["ma_collection"]["fiches_attendues"] == 30461


def test_la_tolerance_laisse_passer_une_petite_baisse(monde, base, monkeypatch):
    base.fixer("ma_collection", 100)
    monde.fiches = 98
    monkeypatch.setenv("SURVEILLANCE_TOLERANCE", "5")
    assert surveillance.verifier(envoyer=False)["etat"] == "ok"
    monkeypatch.setenv("SURVEILLANCE_TOLERANCE", "1")
    assert surveillance.verifier(envoyer=False)["etat"] == "alerte"


def test_une_reference_illisible_n_accuse_pas_la_base(monde, base, monkeypatch):
    """PostgreSQL muet ne doit pas se lire comme une disparition de fiches :
    cela enverrait chercher un incident qui n'existe pas."""
    def _casse(collection):
        raise RuntimeError("PostgreSQL injoignable")
    monkeypatch.setattr(surveillance, "reference", _casse)
    r = surveillance.verifier(envoyer=False)
    assert r["etat"] == "alerte"
    assert r["controles"]["fiches"]["fiches"] == 100
    message = " ".join(base.envoyes[-1])
    assert "n'est PAS en cause" in message
    assert "BAISSE" not in message
    # Les autres controles doivent quand meme avoir tourne.
    assert r["controles"]["temoin"]["ok"] is True


def test_une_collection_absente_est_le_signal_du_25_novembre(monde, base):
    monde.lever = "collection not found"
    r = surveillance.verifier(envoyer=False)
    assert r["etat"] == "alerte"
    assert r["controles"]["collection"]["ok"] is False
    # Les autres controles ne sont meme pas tentes : sans collection, ils mentiraient.
    assert "temoin" not in r["controles"]
    assert "25/11/2026" in base.envoyes[-1][0]


# ── Cohérence ────────────────────────────────────────────────────────────────

def test_une_dimension_qui_ne_correspond_pas_est_une_alerte(monde, base):
    """Le defaut le plus sournois : la recherche rend du faux sans lever."""
    base.fixer("ma_collection", 100)
    monde.dimension = 768
    r = surveillance.verifier(envoyer=False)
    assert r["etat"] == "alerte"
    assert r["controles"]["coherence"]["ok"] is False
    assert "INCOHERENCE" in " ".join(base.envoyes[-1])


# ── Question témoin ──────────────────────────────────────────────────────────

def test_le_temoin_passe_quand_la_fiche_remonte(monde, base):
    base.fixer("ma_collection", 100)
    r = surveillance.verifier(envoyer=False)
    assert r["controles"]["temoin"]["ok"] is True
    assert r["controles"]["temoin"]["rang"] == 1


def test_le_compte_juste_mais_la_recherche_cassee(monde, base):
    """La raison d'etre du temoin : 100 fiches bien la, et rien ne se trouve."""
    base.fixer("ma_collection", 100)
    monde.titres = ["Horaires des marees", "Tarifs douaniers", "Carte electorale"]
    r = surveillance.verifier(envoyer=False)
    assert r["controles"]["fiches"]["ok"] is True
    assert r["etat"] == "alerte"
    assert r["controles"]["temoin"]["ok"] is False


def test_le_temoin_accepte_la_fiche_plus_bas_dans_la_liste(monde, base):
    base.fixer("ma_collection", 100)
    monde.titres = ["Autre chose", "Encore autre", "Acte de Naissance (PROC-10)"]
    assert surveillance.verifier(envoyer=False)["controles"]["temoin"]["rang"] == 3


def test_le_temoin_est_reglable(monde, base, monkeypatch):
    base.fixer("ma_collection", 100)
    monkeypatch.setenv("SURVEILLANCE_TEMOIN_ATTENDU", "Carte electorale")
    monde.titres = ["Carte electorale"]
    assert surveillance.verifier(envoyer=False)["controles"]["temoin"]["ok"] is True


def test_une_cle_d_embedding_absente_ne_passe_pas_pour_une_base_cassee(monde, base,
                                                                      monkeypatch):
    base.fixer("ma_collection", 100)
    monkeypatch.setattr(surveillance.E, "lire_cle",
                        lambda nom: "" if "VOYAGE" in nom else "x")
    r = surveillance.verifier(envoyer=False)
    assert r["controles"]["temoin"]["ok"] is False
    assert "clé" in r["controles"]["temoin"]["raison"]


# ── Stockage ─────────────────────────────────────────────────────────────────

def test_un_stockage_presque_plein_alerte(monde, base, monkeypatch):
    base.fixer("ma_collection", 100)
    monkeypatch.setattr(surveillance, "_controle_stockage",
                        lambda: {"ok": False, "utilise_mo": 950.0,
                                 "limite_mo": 1024.0, "part": 0.928})
    r = surveillance.verifier(envoyer=False)
    assert r["etat"] == "alerte"
    assert "inscriptions" in " ".join(base.envoyes[-1])


def test_un_controle_qui_echoue_ne_fait_pas_tomber_la_verification(monde, base):
    """Un defaut de la surveillance ne doit pas passer pour un defaut de la base."""
    base.fixer("ma_collection", 100)

    def _casse():
        raise RuntimeError("PostgreSQL injoignable")
    surveillance._controle_stockage = _casse
    r = surveillance.verifier(envoyer=False)
    assert r["controles"]["stockage"]["ok"] is False
    assert "PostgreSQL injoignable" in r["controles"]["stockage"]["erreur"]
    # Les controles precedents ont bien ete rendus.
    assert r["controles"]["fiches"]["ok"] is True


# ── Envoi, silence et destinataires ──────────────────────────────────────────

def test_rien_n_est_envoye_quand_tout_va_bien(monde, base, monkeypatch):
    envois = []
    monkeypatch.setattr("auth._send_email",
                        lambda to, sujet, corps: envois.append(to))
    base.fixer("ma_collection", 100)
    surveillance.verifier(envoyer=True)
    assert envois == []


def test_l_alerte_part_aux_destinataires(monde, base, monkeypatch):
    envois = []
    monkeypatch.setattr("auth._send_email",
                        lambda to, sujet, corps: envois.append((to, corps)))
    base.fixer("ma_collection", 100)
    monde.fiches = 10
    surveillance.verifier(envoyer=True)
    assert [t for t, _ in envois] == ["veille@exemple.dj"]
    assert "BAISSE" in envois[0][1]


def test_la_meme_alerte_ne_part_pas_deux_fois_de_suite(monde, base, monkeypatch):
    """Sans ce silence, une panne qui dure remplit la boite de reception."""
    envois = []
    monkeypatch.setattr("auth._send_email",
                        lambda to, sujet, corps: envois.append(to))
    base.fixer("ma_collection", 100)
    monde.fiches = 10
    surveillance.verifier(envoyer=True)
    surveillance.verifier(envoyer=True)
    assert len(envois) == 1


def test_le_silence_expire(monde, base, monkeypatch):
    envois = []
    monkeypatch.setattr("auth._send_email",
                        lambda to, sujet, corps: envois.append(to))
    base.fixer("ma_collection", 100)
    monde.fiches = 10
    surveillance.verifier(envoyer=True)
    base.lignes["ma_collection"]["derniere_alerte"] = (
        datetime.now(timezone.utc)
        - timedelta(hours=surveillance.SILENCE_APRES_ALERTE_H + 1))
    surveillance.verifier(envoyer=True)
    assert len(envois) == 2


def test_sans_destinataire_l_alerte_est_journalisee_et_non_perdue(monde, base,
                                                                  monkeypatch, caplog):
    monkeypatch.delenv("SURVEILLANCE_EMAIL", raising=False)
    monkeypatch.delenv("ADMIN_EMAILS", raising=False)
    base.fixer("ma_collection", 100)
    monde.fiches = 10
    with caplog.at_level("ERROR"):
        r = surveillance.verifier(envoyer=True)
    assert r["etat"] == "alerte"
    assert any("sans destinataire" in m for m in caplog.messages)


def test_les_destinataires_acceptent_plusieurs_formes(monkeypatch):
    monkeypatch.setenv("SURVEILLANCE_EMAIL",
                       "Veille <a@exemple.dj>, b@exemple.dj, A@EXEMPLE.DJ")
    assert surveillance.destinataires() == ["a@exemple.dj", "b@exemple.dj"]


def test_a_defaut_on_prend_les_administrateurs(monkeypatch):
    monkeypatch.delenv("SURVEILLANCE_EMAIL", raising=False)
    monkeypatch.setenv("ADMIN_EMAILS", "admin@exemple.dj")
    assert surveillance.destinataires() == ["admin@exemple.dj"]


# ── Interrupteur ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("valeur,attendu",
                         [("0", False), ("off", False), ("non", False),
                          ("1", True), ("", True)])
def test_l_interrupteur_du_minuteur(monkeypatch, valeur, attendu):
    monkeypatch.setenv("SURVEILLANCE_ACTIVE", valeur)
    assert surveillance.actif() is attendu


def test_le_minuteur_ne_demarre_pas_s_il_est_coupe(monkeypatch):
    monkeypatch.setenv("SURVEILLANCE_ACTIVE", "0")
    assert surveillance.demarrer() is None
