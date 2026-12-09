# -*- coding: utf-8 -*-
"""Notation de la campagne de mesure (tests/simulation/cache_campaign_lib.py).

La campagne coûte des crédits : sa notation doit être juste AVANT de la lancer.
Un faux négatif ici ferait conclure à tort que la recherche documentaire ne
retrouve pas les démarches, et donc garder un catalogue de 18 000 jetons dans
le prompt pour rien. Ces tests sont gratuits.
"""
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests", "simulation"))

from cache_campaign_lib import (cout_usage, delai_present, fiche_pour_amiin,  # noqa: E402
                                jetons_organisme, normalise, pieces_presentes,
                                total_usages)


# ── Normalisation ────────────────────────────────────────────────────────────

def test_normalise_accents_et_apostrophes():
    assert normalise("Délai : 2 à 3 Jours") == "delai 2 a 3 jours"
    assert normalise("l’Éducation") == "l'education"


# ── Reconnaissance du guichet ────────────────────────────────────────────────

@pytest.mark.parametrize("nom, reponse", [
    # Le sigle entre parenthèses est la forme qu'emploie une réponse naturelle
    ("Direction Générale de la Police Nationale (DGPN)", "Va à la DGPN avec ta plainte."),
    ("Direction Générale de la Police Nationale (DGPN)", "C'est la police nationale qui s'en charge."),
    ("Préfecture de Djibouti & Collectivités Locales", "Rendez-vous à la préfecture."),
    ("MVUH & Géomètres agréés", "Il faut passer par un géomètre agréé (MVUH)."),
])
def test_guichet_reconnu(nom, reponse):
    jetons = jetons_organisme(nom)
    assert jetons, nom
    assert any(j in normalise(reponse) for j in jetons), (nom, jetons)


def test_guichet_non_reconnu_quand_absent():
    jetons = jetons_organisme("Direction Générale de la Police Nationale (DGPN)")
    assert not any(j in normalise("Je ne sais pas, renseigne-toi en ligne.") for j in jetons)


def test_guichet_ne_valide_pas_un_mot_vide():
    """« Djibouti » ou « Direction » apparaissent dans presque toute réponse :
    s'ils comptaient, le guichet serait validé à tort partout."""
    jetons = jetons_organisme("Direction Générale de la Population et de la Famille (DGPF)")
    assert "djibouti" not in jetons and "direction" not in jetons
    assert "dgpf" in jetons


# ── Reconnaissance du délai ──────────────────────────────────────────────────

@pytest.mark.parametrize("delai, reponse, attendu", [
    ("2 à 3 Jours", "Compte 2 à 3 jours après le dépôt.", True),
    ("2 à 3 Jours", "Compte 3 jours.", False),          # fourchette incomplète
    ("3 jours", "C'est délivré en 3 jours.", True),
    ("Trois à quatre semaines", "Il faut trois à quatre semaines.", True),
    ("Immédiat", "La délivrance est immédiate.", True),
    ("10 Jours Ouvrés", "Prévois 10 jours ouvrés.", True),
    ("7 jours", "Le délai est de 2 mois.", False),
    ("48 heures", "Sous 48 heures.", True),
    ("1 jour", "Aucune idée du délai.", False),
])
def test_delai(delai, reponse, attendu):
    assert delai_present(delai, reponse) is attendu, (delai, reponse)


def test_delai_vide_jamais_valide():
    assert delai_present("", "3 jours") is False


# ── Reconnaissance des pièces ────────────────────────────────────────────────

def test_pieces_comptees():
    pieces = ["Carte d'identité", "Facture (EDD ou ONEAD)", "Demande timbrée",
              "Passeport avec un Visa Valide"]
    r = "Apporte ta carte d'identité, une facture ONEAD et une demande timbrée."
    assert pieces_presentes(pieces, r) == 3


def test_pieces_aucune_quand_reponse_vague():
    pieces = ["Carte d'identité", "Titre foncier"]
    assert pieces_presentes(pieces, "Renseigne-toi auprès du service compétent.") == 0


# ── Fiche transmise à Amiin : format identique à l'app ───────────────────────

def test_fiche_pour_amiin_reprend_le_format_de_l_app():
    fiche = {
        "id": 100002, "title": "Demande du certificat de résidence",
        "type": "démarche", "description": "Objet de la démarche.",
        "beneficiaires": "Particuliers", "conditions": "Base juridique : loi X.",
        "pieces_justificatives": [{"cas": "Djiboutiens", "documents": ["Carte d'identité"]},
                                  "Demande timbrée"],
        "etapes": [{"titre": "Réunir les pièces", "description": "Rassembler les pièces."}],
        "delai": "1 jour", "cout": "1 timbre de 1000 FDJ",
        "organisme": {"nom": "Préfecture de Djibouti", "adresse": "Djibouti-ville",
                      "horaires": "", "contact": ""},
        "resultat": "", "url": "https://www.egouv.dj/service/abc",
    }
    texte = fiche_pour_amiin(fiche, "Identité - Famille")
    for attendu in ("# Demande du certificat de résidence", "Catégorie : Identité - Famille",
                    "Type : Démarche (procédure)", "Bénéficiaires : Particuliers",
                    "## Pièces justificatives", "[Djiboutiens] - Carte d'identité",
                    "- Demande timbrée", "## Étapes", "1. Rassembler les pièces.",
                    "## Délai\n1 jour", "## Coût\n1 timbre de 1000 FDJ",
                    "## Organisme compétent\nPréfecture de Djibouti",
                    "Source : https://www.egouv.dj/service/abc"):
        assert attendu in texte, attendu
    # Les champs vides ne doivent pas produire de lignes fantômes
    assert "Horaires :" not in texte and "Contact :" not in texte
    assert "## Résultat attendu" not in texte


def test_fiche_pour_amiin_sur_le_vrai_catalogue():
    """Toutes les fiches livrées doivent se formater sans lever."""
    items = json.load(open(os.path.join(
        ROOT, "amiin_app_flutter", "assets", "data", "demarches_catalog.json"),
        encoding="utf-8"))
    for d in items:
        texte = fiche_pour_amiin(d, d.get("category", "?"))
        assert d["title"] in texte
        assert len(texte) > 40, d["id"]


# ── Coût : le TTL change le prix d'une écriture ──────────────────────────────

def test_prix_identiques_a_usage_py():
    """`PRIX` est une copie de `MODEL_PRICES` : si l'un bouge sans l'autre, une
    campagne qui compare des modèles chiffre le mauvais tarif en silence.
    `usage.py` exige JWT_SECRET_KEY à l'import : on la fournit, c'est un test."""
    os.environ.setdefault("JWT_SECRET_KEY", "test-cache-campaign-prix-32-caracteres")
    sys.path.insert(0, ROOT)
    from usage import MODEL_PRICES
    from cache_campaign_lib import PRIX
    assert PRIX == MODEL_PRICES


def test_cout_modele_inconnu_ne_prend_pas_le_tarif_le_moins_cher():
    """Un nom de modèle non listé doit coûter CHER, pas Haiku 5.5 : une
    sous-estimation silencieuse est pire qu'une surestimation visible."""
    u = {"claude_input": 1_000_000}
    assert cout_usage(u, "modele-inconnu-xyz", "5m") == pytest.approx(2.00)


def test_cout_reconnait_un_modele_date():
    """Le somali et l'arabe tournent sur « claude-haiku-4-5-20251001 » : le
    tarif doit être celui de Haiku 4.5, pas le tarif prudent par défaut."""
    u = {"claude_input": 1_000_000}
    assert cout_usage(u, "claude-haiku-4-5-20251001", "5m") == pytest.approx(1.00)


def test_cout_ecriture_plus_chere_en_1h():
    u = {"claude_input": 0, "claude_output": 0,
         "claude_cache_read": 0, "claude_cache_write": 20000}
    c5 = cout_usage(u, "claude-haiku-5-5", "5m")
    c1 = cout_usage(u, "claude-haiku-5-5", "1h")
    assert c1 == pytest.approx(c5 * 2 / 1.25)
    # 20 000 jetons écrits à 1,25 × 0,10 $/M
    assert c5 == pytest.approx(20000 * 1.25 * 0.10 / 1e6)


def test_cout_lecture_dix_fois_moins_chere_qu_une_entree_pleine():
    lu = cout_usage({"claude_cache_read": 20000}, "claude-haiku-5-5", "5m")
    plein = cout_usage({"claude_input": 20000}, "claude-haiku-5-5", "5m")
    assert lu == pytest.approx(plein * 0.10)


def test_total_usages_cumule_les_passes():
    usages = [{"claude_input": 10, "claude_output": 5, "claude_cache_read": 100,
               "claude_cache_write": 0},
              {"claude_input": 20, "claude_output": 7, "claude_cache_read": 100,
               "claude_cache_write": 0}]
    t = total_usages(usages, "claude-haiku-5-5", "5m")
    assert t["entree"] == 30 and t["sortie"] == 12
    assert t["cache_lu"] == 200 and t["cache_ecrit"] == 0
    assert t["passes"] == 2
    assert t["cout_usd"] > 0


# ── Notation d'ensemble ──────────────────────────────────────────────────────

def _fiche_test():
    return {"id": 100030, "proc": "PROC-30", "title": "Dépôt d'une plainte",
            "delai": "1 jour", "pieces_justificatives": ["Carte d'identité", "Récépissé"],
            "organisme": {"nom": "Direction Générale de la Police Nationale (DGPN)"}}


def test_notation_reponse_juste():
    from run_cache_campaign import noter_demarche
    res = {"texte": "Va à la DGPN avec ta carte d'identité ; c'est délivré en 1 jour.",
           "outils": [], "sources": []}
    note = noter_demarche(_fiche_test(), res)
    assert note["guichet_ok"] and note["delai_ok"] and note["pieces_vues"] >= 1
    assert note["trouvee"]


def test_notation_reponse_evasive_echoue():
    from run_cache_campaign import noter_demarche
    res = {"texte": "Je te conseille de te renseigner auprès des services compétents.",
           "outils": [], "sources": []}
    note = noter_demarche(_fiche_test(), res)
    assert not note["trouvee"]
    assert not note["guichet_ok"] and not note["delai_ok"]


def test_notation_reponse_vide_echoue():
    from run_cache_campaign import noter_demarche
    note = noter_demarche(_fiche_test(), {"texte": "   ", "outils": [], "sources": []})
    assert note["vide"] and not note["trouvee"]


def test_notation_un_seul_fait_ne_suffit_pas():
    """Le bon guichet sans aucune pièce peut venir d'une devinette plausible
    (la police pour une plainte) : ce n'est pas « retrouvé »."""
    from run_cache_campaign import noter_demarche
    res = {"texte": "Adresse-toi à la DGPN.", "outils": [], "sources": []}
    assert not noter_demarche(_fiche_test(), res)["trouvee"]


def test_notation_repere_l_appel_d_outil_et_les_sources():
    from run_cache_campaign import noter_demarche
    res = {"texte": "Va à la DGPN avec ta carte d'identité, 1 jour.",
           "outils": ["get_demarche_detail"],
           "sources": [{"title": "Dépôt d'une plainte (PROC-30)", "source": "egouv.dj"}]}
    note = noter_demarche(_fiche_test(), res)
    assert note["outil_appele"] and note["sources_egouv"] == 1


# ── Cohérence du jeu de questions ────────────────────────────────────────────

def test_toutes_les_references_existent_et_sont_notables():
    """Une question dont la fiche n'a ni guichet, ni délai, ni pièce serait
    impossible à noter : autant ne pas la poser."""
    from run_cache_campaign import (QUESTIONS_PROC, QUESTIONS_TEMOIN,
                                    charger_catalogue)
    par_id, par_proc, _ = charger_catalogue()
    for proc, question in QUESTIONS_PROC:
        assert proc in par_proc, proc
        f = par_proc[proc]
        assert f["delai"], proc
        assert (f["organisme"] or {}).get("nom"), proc
        assert f["pieces_justificatives"], proc
        assert jetons_organisme(f["organisme"]["nom"]), proc
        # La question ne doit pas contenir la réponse
        assert proc.lower() not in question.lower(), proc
    for cle, _ in QUESTIONS_TEMOIN:
        assert cle in par_id, cle
        assert par_id[cle]["id"] < 100000, f"{cle} n'est pas une fiche rédigée"


def test_les_questions_proc_ne_sont_pas_des_fiches_redigees():
    """Si une démarche existe aussi dans l'ancien portail, elle est présente
    dans les trois modes et ne mesure donc rien."""
    from run_cache_campaign import QUESTIONS_PROC, charger_catalogue
    import unicodedata
    import re as _re

    def cle(t):
        t = unicodedata.normalize("NFKD", t.lower())
        t = "".join(c for c in t if not unicodedata.combining(c))
        t = _re.sub(r"\b(demande|d'une?|d'un|de|du|des|la|le|les|l|pour|en|a|au|aux)\b", " ", t)
        return " ".join(_re.sub(r"[^a-z0-9 ]", " ", t).split())

    par_id, par_proc, _ = charger_catalogue()
    redigees = {cle(d["title"]) for d in par_id.values() if d["id"] < 100000}
    for proc, _ in QUESTIONS_PROC:
        assert cle(par_proc[proc]["title"]) not in redigees, proc


def test_scenarios_profil_couvrent_les_trois_cas_de_la_regle():
    from run_cache_campaign import SCENARIOS_PROFIL
    genres = {s[2] for s in SCENARIOS_PROFIL}
    assert {"identite", "situation", "ouverte", "discretion"} <= genres
    # Au moins trois questions ouvertes : c'est le cas le plus difficile
    assert sum(1 for s in SCENARIOS_PROFIL if s[2] == "ouverte") >= 3


# ── Utilité « absolue » : une bonne réponse venue d'ailleurs reste une réussite ─

def test_utile_sans_etre_fidele():
    """Cas réel observé au premier essai : à « on m'a volé mon téléphone »,
    Amiin répond depuis une fiche rédigée (commissariat, le jour même) sans
    citer PROC-30. La réponse sert l'utilisateur : « utile » sans être
    « fidèle »."""
    from run_cache_campaign import noter_demarche
    res = {"texte": ("Allez au commissariat de police le plus proche pour déposer "
                     "plainte : c'est gratuit et enregistré en 1 jour."),
           "outils": [], "sources": []}
    note = noter_demarche(_fiche_test(), res)
    assert note["utile"], "un guichet et un délai concrets sont nommés"
    assert not note["fidele"], "aucune pièce de la fiche PROC-30 n'est citée"


def test_fidele_implique_presque_toujours_utile():
    from run_cache_campaign import noter_demarche
    res = {"texte": "Va à la DGPN avec ta carte d'identité ; c'est délivré en 1 jour.",
           "outils": [], "sources": []}
    note = noter_demarche(_fiche_test(), res)
    assert note["fidele"] and note["utile"]


def test_reponse_evasive_n_est_ni_utile_ni_fidele():
    from run_cache_campaign import noter_demarche
    res = {"texte": "Je vous invite à vous rapprocher des autorités concernées.",
           "outils": [], "sources": []}
    note = noter_demarche(_fiche_test(), res)
    assert not note["utile"] and not note["fidele"]


def test_rang_de_la_fiche_proc_dans_les_sources():
    from run_cache_campaign import noter_demarche
    res = {"texte": "Va à la DGPN avec ta carte d'identité, 1 jour.", "outils": [],
           "sources": [{"title": "Porter plainte à Djibouti (1/2)"},
                       {"title": "Dépôt d'une plainte (PROC-30)"}]}
    assert noter_demarche(_fiche_test(), res)["proc_rang_sources"] == 2
    res["sources"] = [{"title": "Porter plainte à Djibouti (1/2)"}]
    assert noter_demarche(_fiche_test(), res)["proc_rang_sources"] == 0
