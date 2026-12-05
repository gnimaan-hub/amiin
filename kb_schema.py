# -*- coding: utf-8 -*-
"""
kb_schema.py — Schéma unique des fiches de la base de connaissances Amiin (Qdrant).

Toute fiche écrite dans `djibouti_knowledge` doit passer par `normalize_payload()`.
Les scripts d'enrichissement (scrapers, indexers) l'importent pour rester cohérents.

Champs communs (toutes les fiches)
──────────────────────────────────
  document         str   texte embarqué (Jina v3, task=retrieval.passage) et envoyé à Claude
  title            str   titre lisible, affiché dans le contexte RAG
  source           str   origine stable (nom de code juridique, domaine web, « Annuaire Amiin »…)
  type             str   nature du contenu — voir TYPES
  category         str   domaine thématique — voir CATEGORIES (filtrable)
  original_id      str   identifiant stable de la fiche (sert aussi à générer l'ID Qdrant)
  langue           str   « fr »
  date_indexation  str   AAAA-MM-JJ, date de la dernière (ré)indexation du texte
  url              str   adresse web réelle, ABSENTE si la fiche n'a pas d'URL
  chunk_index      int   rang du morceau dans son document d'origine (si découpé)
  theme            str   sous-thème libre (ex. CNSS : retraite, cotisations…), facultatif

Champs propres aux articles de loi (type=loi_article)
  loi, livre, titre, chapitre, section, paragraphe, contexte, article_debut, article_fin

Champs propres aux établissements (type=annuaire et type=etablissement)
  nom, categorie, sous_categorie, quartier, ville_region, adresse, telephone,
  email, site_web, horaires, statut, latitude (float), longitude (float)
  ⚠ Ces noms sont lus par amiin_api.py (/v1/annuaire/*) et l'app Flutter : ne pas les renommer.

Index Qdrant (keyword) : voir PAYLOAD_INDEXES.
"""
from __future__ import annotations

import datetime as _dt
import re

TYPES = {
    "loi_article":    "Article(s) d'un code ou d'une loi nationale",
    "reglementation": "Texte réglementaire sectoriel (décret, arrêté, recueil métiers)",
    "page_web":       "Page d'un site officiel ou institutionnel",
    "document_pdf":   "Morceau d'un PDF téléchargé (brochure, formulaire, texte)",
    "encyclopedie":   "Article encyclopédique (Wikipédia)",
    "fiche_pratique": "Guide synthétique rédigé (fiche sectorielle, conseils)",
    "annuaire":       "Établissement de l'annuaire officiel Amiin (endpoint /v1/annuaire)",
    "etablissement":  "Fiche établissement hors annuaire officiel (ancien annuaire vie pratique)",
}

CATEGORIES = {
    "lois", "reglementation", "juridique", "administration", "etat_civil",
    "gouvernement", "institution", "travail", "protection_sociale", "sante",
    "education", "economie", "transport", "energie", "numerique", "urbanisme",
    "securite", "geographie", "culture", "tourisme", "vie_pratique",
    "actualites", "general",
}

# Anciennes valeurs -> valeur canonique
CATEGORY_ALIASES = {
    "ministères": "gouvernement", "ministeres": "gouvernement",
    "presidence": "gouvernement", "présidence": "gouvernement",
    "economie_commerce": "economie", "économie": "economie",
    "administrative": "administration",
    "energie_eau": "energie", "énergie_eau": "energie",
    "santé": "sante", "géographie": "geographie", "éducation": "education",
    "état_civil": "etat_civil", "sécurité": "securite", "numérique": "numerique",
    "actualités": "actualites", "général": "general",
    "reglementation_metiers": "reglementation",
    "securite_sociale": "protection_sociale",
}

# Champs annuaire conservés tels quels (API + Flutter)
ANNUAIRE_FIELDS = ("nom", "categorie", "sous_categorie", "quartier", "ville_region", "adresse",
                   "telephone", "email", "site_web", "horaires", "statut", "latitude", "longitude")
LOI_FIELDS = ("loi", "livre", "titre", "chapitre", "section", "paragraphe", "contexte",
              "article_debut", "article_fin")
COMMON_FIELDS = ("document", "title", "source", "type", "category", "original_id", "langue",
                 "date_indexation", "url", "chunk_index", "theme")

PAYLOAD_INDEXES = ("type", "category", "source", "url", "original_id", "theme",
                   "categorie", "sous_categorie", "quartier", "ville_region")

_NAN = {"", "nan", "none", "null"}


def today() -> str:
    return _dt.date.today().isoformat()


def _clean(v):
    if v is None:
        return None
    if isinstance(v, str):
        v = v.strip()
        return None if v.lower() in _NAN else v
    return v


def _to_float(v):
    try:
        return float(v) if _clean(v) is not None else None
    except (TypeError, ValueError):
        return None


def _to_int(v):
    try:
        return int(v) if _clean(v) is not None else None
    except (TypeError, ValueError):
        return None


def canonical_category(cat: str | None) -> str:
    c = (_clean(cat) or "general").lower()
    c = CATEGORY_ALIASES.get(c, c)
    if c not in CATEGORIES:
        raise ValueError(f"Catégorie inconnue : {cat!r} (ajouter à CATEGORIES ou CATEGORY_ALIASES)")
    return c


_NAN_SEGMENT = re.compile(r"\s*\|?\s*[A-Za-zÀ-ÿ'’ ]{2,20}\d?\s*:\s*nan\b\s*", re.IGNORECASE)


def clean_document(text: str) -> str:
    """Retire les champs vides « Xxx : nan » et les séparateurs orphelins."""
    out = []
    for line in text.split("\n"):
        line = _NAN_SEGMENT.sub(" | ", line)
        line = re.sub(r"(\s*\|\s*)+", " | ", line).strip(" |")
        if line or (out and out[-1]):
            out.append(line)
    return "\n".join(out).strip()


def normalize_payload(p: dict, *, type_: str | None = None, date: str | None = None) -> dict:
    """Renvoie une fiche conforme au schéma. Lève ValueError si un champ obligatoire manque."""
    t = type_ or p.get("type")
    if t not in TYPES:
        raise ValueError(f"type invalide : {t!r}")
    out = {
        "document": (p.get("document") or "").strip(),
        "title": _clean(p.get("title")) or _clean(p.get("nom")) or "",
        "source": _clean(p.get("source")),
        "type": t,
        "category": canonical_category(p.get("category")),
        "original_id": _clean(p.get("original_id")),
        "langue": p.get("langue") or "fr",
        "date_indexation": date or p.get("date_indexation") or today(),
    }
    url = _clean(p.get("url"))
    if url and url.startswith(("http://", "https://")):
        out["url"] = url
    ci = _to_int(p.get("chunk_index"))
    if ci is not None:
        out["chunk_index"] = ci
    if _clean(p.get("theme")):
        out["theme"] = _clean(p["theme"])

    if t == "loi_article":
        out["article_debut"] = _clean(p.get("article_debut") or p.get("article_num") or p.get("article_ref"))
        out["article_fin"] = _clean(p.get("article_fin") or p.get("article_num_fin") or p.get("article_ref_fin"))
        out["paragraphe"] = _clean(p.get("paragraphe") or p.get("ctx_court"))
        for k in ("loi", "livre", "titre", "chapitre", "section", "contexte"):
            out[k] = _clean(p.get(k))

    if t in ("annuaire", "etablissement"):
        out["nom"] = _clean(p.get("nom")) or _clean(p.get("noms")) or out["title"]
        out["categorie"] = _clean(p.get("categorie")) or _clean(p.get("secteur"))
        for k in ANNUAIRE_FIELDS[2:11]:
            out[k] = _clean(p.get(k))
        lat, lon = _to_float(p.get("latitude")), _to_float(p.get("longitude"))
        if lat is not None and lon is not None:
            out["latitude"], out["longitude"] = lat, lon

    out = {k: v for k, v in out.items() if v not in (None, "")}
    # Les champs annuaire lus par l'API restent présents même vides (chaîne vide)
    if t == "annuaire":
        for k in ANNUAIRE_FIELDS[:11]:
            out.setdefault(k, "")
    for k in ("document", "title", "source", "original_id"):
        if not out.get(k):
            raise ValueError(f"champ obligatoire vide : {k} (original_id={p.get('original_id')!r})")
    return out


def ensure_indexes(client, collection: str = "djibouti_knowledge") -> list:
    """Crée les index keyword manquants. Renvoie la liste des index créés."""
    from qdrant_client.models import PayloadSchemaType
    existing = set((client.get_collection(collection).payload_schema or {}).keys())
    created = []
    for f in PAYLOAD_INDEXES:
        if f not in existing:
            client.create_payload_index(collection, f, PayloadSchemaType.KEYWORD)
            created.append(f)
    return created
