import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import completer_themes_et_codes as C  # noqa: E402


def test_un_theme_par_code():
    assert C.theme_pour({"source": "Code Civil Djiboutien 2018"}) == "code_civil"
    assert C.theme_pour({"source": "Code Minier Djiboutien"}) == "code_minier_1994"


def test_pages_egouv_rejoignent_les_themes_egouv():
    assert C.theme_pour({"source": "egouv.dj", "category": "etat_civil"}) == "egouv_etat_civil_identite"
    assert C.theme_pour({"source": "egouv.dj", "category": "economie"}) == "egouv_economie"


def test_wikipedia_et_source_inconnue():
    assert C.theme_pour({"source": "Wikipedia FR", "category": "géographie"}) == "encyclopedie_geographie"
    assert C.theme_pour({"source": "site.dj", "category": None}) == "site_dj_general"
