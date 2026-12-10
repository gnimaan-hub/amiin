"""Tests du convertisseur du journal de suivi RAG en Markdown.

Le journal de l'audit vit dans un doc Claude et sa copie versionnee est
JOURNAL_AUDIT_RAG.md. Si la conversion perd un statut, une cellule ou une ligne
de tableau, la copie mentirait sans que rien ne le signale : d'ou ces tests.
"""

import json
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))

from journal_audit_en_markdown import (  # noqa: E402
    MARQUEUR_DESYNC,
    en_markdown,
    main,
    xml_du_fichier,
)


def _doc(interieur: str) -> str:
    return f"<doc node='n' rev='1'>{interieur}</doc>"


# --- Titres et texte courant -------------------------------------------------

def test_les_titres_prennent_le_bon_nombre_de_dieses():
    xml = _doc(
        "<paragraph id='.1' heading='1'><text id='.2'>Titre</text></paragraph>"
        "<paragraph id='.3' heading='2'><text id='.4'>Section</text></paragraph>"
    )
    rendu = en_markdown(xml)
    assert "# Titre" in rendu
    assert "## Section" in rendu


def test_le_gras_le_code_et_les_liens_sont_rendus():
    xml = _doc(
        "<paragraph id='.1'>"
        "<text id='.2'><bold>gras</bold></text>"
        "<text id='.3'> et </text>"
        "<text id='.4'><code>kb_schema.py</code></text>"
        "<text id='.5'> et </text>"
        "<text id='.6'><link href='https://exemple.dj'>un lien</link></text>"
        "</paragraph>"
    )
    rendu = en_markdown(xml)
    assert "**gras**" in rendu
    assert "`kb_schema.py`" in rendu
    assert "[un lien](https://exemple.dj)" in rendu


def test_le_souligne_d_un_bloc_de_code_n_est_pas_echappe():
    """Un `_` echappe dans un bloc de code s'afficherait tel quel : \\_."""
    xml = _doc("<paragraph id='.1'><text id='.2'><code>mal_ecrites</code></text></paragraph>")
    rendu = en_markdown(xml)
    assert "`mal_ecrites`" in rendu
    assert "mal\\_ecrites" not in rendu


def test_le_souligne_du_texte_courant_est_echappe():
    xml = _doc("<paragraph id='.1'><text id='.2'>lot sujet_dans_le_titre</text></paragraph>")
    assert "sujet\\_dans\\_le\\_titre" in en_markdown(xml)


def test_la_date_et_la_mention_gardent_leur_valeur():
    xml = _doc(
        "<paragraph id='.1'>"
        "<date id='.2' value='2026-12-09'/><text id='.3'> · </text>"
        "<mention id='.4' user='u_X' name='Guuleed' self='true'/>"
        "</paragraph>"
    )
    rendu = en_markdown(xml)
    assert "2026-12-09" in rendu
    assert "@Guuleed" in rendu


# --- Statuts ----------------------------------------------------------------

def test_le_statut_d_une_action_est_conserve():
    """Un menu deroulant porte le statut : le perdre viderait la colonne."""
    xml = _doc(
        "<table id='.1'><row id='.2'>"
        "<cell id='.3'><paragraph id='.4'><text id='.5'>Reranker Jina</text></paragraph></cell>"
        "<cell id='.6'><paragraph id='.7'>"
        "<dropdown id='.8' enum='d55dae6f-1736' index='0'>À faire</dropdown>"
        "</paragraph></cell>"
        "</row></table>"
    )
    rendu = en_markdown(xml)
    assert "| Reranker Jina | À faire |" in rendu


def test_un_statut_sans_libelle_retombe_sur_son_index():
    xml = _doc(
        "<table id='.1'><row id='.2'><cell id='.3'><paragraph id='.4'>"
        "<dropdown id='.5' enum='e' index='2'></dropdown>"
        "</paragraph></cell></row></table>"
    )
    assert "| 2 |" in en_markdown(xml)


# --- Tableaux ---------------------------------------------------------------

def test_l_en_tete_et_l_alignement_a_droite_sont_rendus():
    xml = _doc(
        "<table id='.1'>"
        "<row id='.2'>"
        "<cell id='.3' header='true'><paragraph id='.4'><text id='.5'>Type</text></paragraph></cell>"
        "<cell id='.6' header='true' align='right'><paragraph id='.7'><text id='.8'>Fiches</text></paragraph></cell>"
        "</row>"
        "<row id='.9'>"
        "<cell id='.10'><paragraph id='.11'><text id='.12'>annuaire</text></paragraph></cell>"
        "<cell id='.13' align='right'><paragraph id='.14'><text id='.15'>899</text></paragraph></cell>"
        "</row>"
        "</table>"
    )
    lignes = en_markdown(xml).splitlines()
    assert "| Type | Fiches |" in lignes
    assert "| --- | --: |" in lignes
    assert "| annuaire | 899 |" in lignes


def test_une_cellule_a_plusieurs_paragraphes_tient_sur_une_ligne():
    """Un tableau Markdown n'a pas de saut de ligne dans une cellule."""
    xml = _doc(
        "<table id='.1'><row id='.2'><cell id='.3'>"
        "<paragraph id='.4'><text id='.5'>Premier</text></paragraph>"
        "<paragraph id='.6'><text id='.7'>Second</text></paragraph>"
        "</cell></row></table>"
    )
    rendu = en_markdown(xml)
    assert "| Premier Second |" in rendu


def test_une_barre_verticale_dans_une_cellule_est_echappee():
    xml = _doc(
        "<table id='.1'><row id='.2'><cell id='.3'><paragraph id='.4'>"
        "<text id='.5'>avant | apres</text>"
        "</paragraph></cell></row></table>"
    )
    assert "avant \\| apres" in en_markdown(xml)


def test_une_ligne_plus_courte_est_completee():
    """Sinon la ligne casse le tableau au rendu."""
    xml = _doc(
        "<table id='.1'>"
        "<row id='.2'>"
        "<cell id='.3'><paragraph id='.4'><text id='.5'>A</text></paragraph></cell>"
        "<cell id='.6'><paragraph id='.7'><text id='.8'>B</text></paragraph></cell>"
        "</row>"
        "<row id='.9'><cell id='.10'><paragraph id='.11'><text id='.12'>seule</text></paragraph></cell></row>"
        "</table>"
    )
    lignes = [l for l in en_markdown(xml).splitlines() if l.startswith("|")]
    assert all(l.count("|") == 3 for l in lignes), lignes


def test_un_tableau_sans_ligne_ne_produit_rien():
    xml = _doc("<table id='.1'></table><paragraph id='.2'><text id='.3'>suite</text></paragraph>")
    rendu = en_markdown(xml)
    assert "|" not in rendu.split("-->")[1]


# --- Listes -----------------------------------------------------------------

def test_une_liste_a_puces_et_une_liste_numerotee():
    xml = _doc(
        "<list id='.1' kind='bullet'>"
        "<listItem id='.2'><paragraph id='.3'><text id='.4'>un</text></paragraph></listItem>"
        "</list>"
        "<list id='.5' kind='ordered'>"
        "<listItem id='.6'><paragraph id='.7'><text id='.8'>premier</text></paragraph></listItem>"
        "<listItem id='.9'><paragraph id='.10'><text id='.11'>second</text></paragraph></listItem>"
        "</list>"
    )
    rendu = en_markdown(xml)
    assert "- un" in rendu
    assert "1. premier" in rendu
    assert "2. second" in rendu


def test_une_liste_imbriquee_est_retraitee():
    xml = _doc(
        "<list id='.1' kind='bullet'><listItem id='.2'>"
        "<paragraph id='.3'><text id='.4'>parent</text></paragraph>"
        "<list id='.5' kind='bullet'><listItem id='.6'>"
        "<paragraph id='.7'><text id='.8'>enfant</text></paragraph>"
        "</listItem></list>"
        "</listItem></list>"
    )
    assert "  - enfant" in en_markdown(xml)


# --- Entree -----------------------------------------------------------------

def test_l_entete_rappelle_de_ne_pas_editer_la_copie():
    rendu = en_markdown(_doc("<paragraph id='.1'><text id='.2'>x</text></paragraph>"))
    assert "NE PAS editer ici" in rendu
    assert "tools/journal_audit_en_markdown.py" in rendu


def test_l_entree_accepte_le_json_de_l_outil_read(tmp_path):
    chemin = tmp_path / "lu.txt"
    charge = {"verdict": "allow", "data": {"xml": _doc("<paragraph id='.1'><text id='.2'>ok</text></paragraph>")}}
    # L'outil ecrit le JSON sur la premiere ligne, suivi d'avertissements.
    chemin.write_text(json.dumps(charge) + "\n\nREQUIREMENTS: ...\n", encoding="utf-8")
    assert "ok" in en_markdown(xml_du_fichier(chemin))


def test_l_entree_accepte_le_xml_tout_seul(tmp_path):
    chemin = tmp_path / "doc.xml"
    chemin.write_text(_doc("<paragraph id='.1'><text id='.2'>brut</text></paragraph>"), encoding="utf-8")
    assert "brut" in en_markdown(xml_du_fichier(chemin))


def test_une_entree_inutilisable_est_refusee_clairement(tmp_path):
    chemin = tmp_path / "rien.txt"
    chemin.write_text("bonjour", encoding="utf-8")
    with pytest.raises(SystemExit):
        xml_du_fichier(chemin)


# --- Garde-fou de desynchronisation -----------------------------------------

def _entree(tmp_path, texte="frais"):
    chemin = tmp_path / "lu.txt"
    charge = {"data": {"xml": _doc(f"<paragraph id='.1'><text id='.2'>{texte}</text></paragraph>")}}
    chemin.write_text(json.dumps(charge), encoding="utf-8")
    return chemin


def test_une_copie_en_avance_sur_le_doc_n_est_pas_ecrasee(tmp_path):
    """Sans ce refus, des mises a jour ecrites a la main partiraient en silence."""
    sortie = tmp_path / "copie.md"
    sortie.write_text(f"> {MARQUEUR_DESYNC} : mise a jour du 10/12\n", encoding="utf-8")
    with pytest.raises(SystemExit) as refus:
        main([str(_entree(tmp_path)), "-s", str(sortie)])
    assert MARQUEUR_DESYNC in str(refus.value)
    # La copie doit etre intacte.
    assert "mise a jour du 10/12" in sortie.read_text(encoding="utf-8")


def test_forcer_ecrase_la_copie_en_avance(tmp_path):
    sortie = tmp_path / "copie.md"
    sortie.write_text(f"> {MARQUEUR_DESYNC}\n", encoding="utf-8")
    assert main([str(_entree(tmp_path)), "-s", str(sortie), "--forcer"]) == 0
    assert "frais" in sortie.read_text(encoding="utf-8")


def test_une_copie_ordinaire_est_regeneree_sans_rien_demander(tmp_path):
    sortie = tmp_path / "copie.md"
    sortie.write_text("ancienne version\n", encoding="utf-8")
    assert main([str(_entree(tmp_path)), "-s", str(sortie)]) == 0
    assert "frais" in sortie.read_text(encoding="utf-8")


# --- La copie reelle --------------------------------------------------------

def test_la_copie_du_depot_porte_les_reperes_attendus():
    copie = RACINE / "JOURNAL_AUDIT_RAG.md"
    if not copie.exists():
        pytest.skip("JOURNAL_AUDIT_RAG.md pas encore genere")
    texte = copie.read_text(encoding="utf-8")
    assert "NE PAS editer ici" in texte
    assert "# Amiin — journal de suivi RAG" in texte
    # Un seul releve porte l'etiquette de reference, sinon deux scores font foi.
    assert texte.count("RELEVÉ DE RÉFÉRENCE") == 1
    for section in ("## État actuel de la base", "## Mises en sécurité",
                    "## Chantiers", "## Score de référence",
                    "## Journal des interventions"):
        assert section in texte, section
