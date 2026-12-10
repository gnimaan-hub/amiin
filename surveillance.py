"""Contrôle d'intégrité de la base de connaissances, porté par le serveur.

Pourquoi ici et pas dans `tools/` : `tools/surveiller_base.py` fait le même travail
depuis le PC, mais il ne surveille la base que quand ce PC est allumé. Le serveur
Render, lui, tourne en permanence — l'instance est payante (0,5 CPU / 512 Mo) et ne
se met donc jamais en veille, ce qui rend un minuteur interne fiable. Les deux
coexistent : celui-ci veille en continu, celui de `tools/` sert au diagnostic à la
main et garde ses propres réglages.

L'incident fondateur : le 25 novembre 2026, la collection Qdrant a disparu puis a
été reconstruite depuis une copie d'avril. Personne ne l'a vu pendant cinq jours.

Quatre contrôles, et le premier ne suffit pas :

1. **Nombre de fiches** contre une référence. C'est le signal de l'incident.
2. **Cohérence** entre le fournisseur d'embeddings actif, la collection qu'il
   désigne et la dimension réelle des vecteurs. Un décalage ici est silencieux et
   catastrophique : la recherche rend n'importe quoi sans lever d'erreur.
3. **Question témoin.** Le compte peut être juste pendant que la recherche est
   cassée. On pose une question dont la bonne fiche est connue et on vérifie
   qu'elle remonte. C'est le seul contrôle qui teste la chaîne entière.
4. **Stockage PostgreSQL**, parce que l'autoscaling est désactivé sur `amiin-db`
   et qu'une base pleine cesse d'accepter les inscriptions.

La référence vit dans PostgreSQL : le disque de Render est effacé à chaque
déploiement, un fichier n'y survivrait pas. Elle est **par collection**, de sorte
qu'un changement de fournisseur ouvre une référence neuve au lieu de déclencher
une fausse alerte.

Réglages (variables d'environnement, toutes facultatives) :

    SURVEILLANCE_ACTIVE=0        arrête le minuteur (les contrôles à la main restent)
    SURVEILLANCE_INTERVAL_H=24   période du minuteur, en heures
    SURVEILLANCE_EMAIL=...       destinataires ; à défaut ADMIN_EMAILS
    SURVEILLANCE_TOLERANCE=0     fiches manquantes tolérées avant l'alerte
    SURVEILLANCE_TEMOIN=...      question témoin
    SURVEILLANCE_TEMOIN_ATTENDU=...  fragment attendu dans le titre d'une fiche
    SURVEILLANCE_DB_LIMITE_MO=1024   taille du disque PostgreSQL, en Mo
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone

import embeddings as E

# ── Réglages ──────────────────────────────────────────────────────────────────

# La question témoin par défaut : « Délivrance d'un Acte de Naissance (PROC-10) »
# d'egouv.dj sort en tête avec une marge nette (0,690 contre 0,671 à la suivante),
# c'est une fiche rédigée et non un texte du Journal officiel, et « PROC-10 » est
# un marqueur exact qu'aucune autre fiche ne porte.
TEMOIN_DEFAUT = "Comment obtenir un extrait d'acte de naissance a Djibouti ?"
TEMOIN_ATTENDU_DEFAUT = "PROC-10"
TEMOIN_RANG_MAX = 5

INTERVALLE_DEFAUT_H = 24.0
# Deux alertes identiques à quelques heures d'écart n'apprennent rien et finissent
# en spam : on n'en renvoie pas avant ce délai, sauf si l'état change.
SILENCE_APRES_ALERTE_H = 12.0

_LOG = logging.getLogger("surveillance")


def _env(nom: str, defaut: str = "") -> str:
    return (os.environ.get(nom) or defaut).strip()


def _flottant(nom: str, defaut: float) -> float:
    try:
        return float(_env(nom) or defaut)
    except ValueError:
        return defaut


def actif() -> bool:
    return _env("SURVEILLANCE_ACTIVE", "1") not in ("0", "off", "non", "false")


def destinataires() -> list:
    """`SURVEILLANCE_EMAIL`, sinon `ADMIN_EMAILS`. Accepte « Nom <adresse> »."""
    from email.utils import getaddresses
    brut = _env("SURVEILLANCE_EMAIL") or _env("ADMIN_EMAILS")
    adresses = [a for _, a in getaddresses([brut]) if "@" in a]
    # Dédoublonner en gardant l'ordre : le premier nommé est le destinataire voulu.
    vues, sortie = set(), []
    for a in adresses:
        if a.lower() not in vues:
            vues.add(a.lower())
            sortie.append(a)
    return sortie


# ── Référence en base ─────────────────────────────────────────────────────────

def _conn():
    """Connexion courte, même contrat que `auth._get_conn` (commit/rollback/close)."""
    import auth
    return auth._get_conn()


def ensure_surveillance_schema() -> None:
    """Crée la table si besoin. Ne lève pas : l'API doit démarrer sans elle."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS surveillance_base (
                    collection       TEXT PRIMARY KEY,
                    fiches_attendues BIGINT      NOT NULL,
                    fixee_le         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    note             TEXT        NOT NULL DEFAULT '',
                    derniere_verif   TIMESTAMPTZ,
                    dernier_etat     TEXT,
                    derniere_alerte  TIMESTAMPTZ
                )
            """)


def reference(collection: str) -> dict | None:
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM surveillance_base WHERE collection = %s",
                        (collection,))
            ligne = cur.fetchone()
    return dict(ligne) if ligne else None


def fixer_reference(collection: str, fiches: int, note: str = "") -> dict:
    """Pose ou relève la référence. À appeler après une suppression voulue."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO surveillance_base (collection, fiches_attendues, note)
                VALUES (%s, %s, %s)
                ON CONFLICT (collection) DO UPDATE
                   SET fiches_attendues = EXCLUDED.fiches_attendues,
                       fixee_le         = NOW(),
                       note             = EXCLUDED.note
                RETURNING *
            """, (collection, fiches, note))
            return dict(cur.fetchone())


def _noter_passage(collection: str, etat: str, alerte: bool) -> None:
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE surveillance_base
                   SET derniere_verif  = NOW(),
                       dernier_etat    = %s,
                       derniere_alerte = CASE WHEN %s THEN NOW() ELSE derniere_alerte END
                 WHERE collection = %s
            """, (etat, alerte, collection))


# ── Les quatre contrôles ──────────────────────────────────────────────────────

def _client_qdrant():
    from qdrant_client import QdrantClient
    url, cle = E.lire_cle("QDRANT_URL"), E.lire_cle("QDRANT_API_KEY")
    if not url or not cle:
        raise RuntimeError("QDRANT_URL ou QDRANT_API_KEY absente.")
    return QdrantClient(url=url, api_key=cle, timeout=60)


def _controle_coherence(qc, collection: str) -> dict:
    """La collection désignée par le fournisseur actif est-elle bien celle-ci,
    et ses vecteurs ont-ils la dimension que ce fournisseur produit ?"""
    info = qc.get_collection(collection)
    params = info.config.params.vectors
    dimension = getattr(params, "size", None)
    if dimension is None and isinstance(params, dict):          # vecteurs nommés
        dimension = next((getattr(v, "size", None) for v in params.values()), None)
    attendue = E.VOYAGE_DIMENSION if E.fournisseur_actif() == "voyage" else 1024
    return {
        "ok": dimension == attendue,
        "fournisseur": E.fournisseur_actif(),
        "collection": collection,
        "dimension": dimension,
        "dimension_attendue": attendue,
    }


def _controle_temoin(qc, collection: str) -> dict:
    """Pose la question témoin et vérifie que la fiche connue remonte."""
    question = _env("SURVEILLANCE_TEMOIN") or TEMOIN_DEFAUT
    attendu = _env("SURVEILLANCE_TEMOIN_ATTENDU") or TEMOIN_ATTENDU_DEFAUT
    fournisseur = E.fournisseur_actif()
    cle = E.lire_cle("VOYAGE_API_KEY" if fournisseur == "voyage" else "JINA_API_KEY")
    if not cle:
        return {"ok": False, "raison": f"clé {fournisseur} absente"}

    vecteurs, _ = (E.voyage if fournisseur == "voyage" else E.jina)(
        [question], "query", cle)
    trouves = qc.search(collection, query_vector=vecteurs[0],
                        limit=TEMOIN_RANG_MAX, with_payload=["title"])
    titres = [(t.payload or {}).get("title") or "" for t in trouves]
    rang = next((i + 1 for i, t in enumerate(titres) if attendu.lower() in t.lower()),
                None)
    return {
        "ok": rang is not None,
        "question": question,
        "attendu": attendu,
        "rang": rang,
        "titres": titres[:3],
    }


def _controle_stockage() -> dict:
    """Taille de la base PostgreSQL. L'autoscaling est désactivé sur `amiin-db` :
    une base pleine cesse d'accepter les écritures, donc les inscriptions."""
    limite_mo = _flottant("SURVEILLANCE_DB_LIMITE_MO", 1024.0)
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_database_size(current_database()) AS octets")
            octets = int(cur.fetchone()["octets"])
    utilise_mo = octets / (1024 * 1024)
    part = utilise_mo / limite_mo if limite_mo else 0.0
    return {
        "ok": part < 0.85,
        "utilise_mo": round(utilise_mo, 1),
        "limite_mo": limite_mo,
        "part": round(part, 3),
    }


# ── Vérification complète ─────────────────────────────────────────────────────

def _controle_fiches(collection: str, fiches: int, alertes: list) -> dict:
    """Compare le nombre de fiches a la reference, et entretient cette reference.

    Trois cas, et le troisieme est le piege : une reference illisible n'est PAS
    une baisse de fiches. Le dire serait accuser la base a la place de la
    surveillance, et envoyer chercher un incident qui n'existe pas."""
    try:
        ref = reference(collection)
    except Exception as erreur:
        alertes.append(
            "Le nombre de fiches (%s) n'a pas pu etre compare : la reference est "
            "illisible dans PostgreSQL (%s). La base de connaissances n'est PAS en "
            "cause ; c'est la surveillance qui est aveugle." % (fiches, erreur))
        return {"ok": False, "fiches": fiches, "erreur": str(erreur)}

    if ref is None:
        # Premiere vue de cette collection : on ouvre la reference, on n'alerte pas.
        # C'est ce qui rend un changement de fournisseur indolore.
        fixer_reference(collection, fiches, "reference ouverte automatiquement")
        return {"ok": True, "fiches": fiches, "reference": fiches, "nouvelle": True}

    attendu = int(ref["fiches_attendues"])
    manquantes = attendu - fiches
    tolerance = int(_flottant("SURVEILLANCE_TOLERANCE", 0))
    etat = {"ok": manquantes <= tolerance, "fiches": fiches,
            "reference": attendu, "manquantes": max(manquantes, 0)}

    if not etat["ok"]:
        alertes.append(
            "BAISSE du nombre de fiches : %s au lieu de %s, soit %s de moins.\n"
            "Reference posee le %s (%s).\n"
            "Si la suppression est voulue, relever la reference via "
            "POST /v1/admin/surveillance/reference." % (
                fiches, attendu, manquantes, ref["fixee_le"], ref["note"] or "-"))
    elif fiches > attendu:
        # La base grandit : on releve la reference, sinon la prochaine baisse se
        # mesurerait a un repere perime.
        fixer_reference(collection, fiches, "relevee automatiquement a la hausse")
        etat["reference"] = fiches
    return etat


def verifier(envoyer: bool = True) -> dict:
    """Lance les quatre contrôles. Ne lève jamais : un défaut de la surveillance
    ne doit pas passer pour un défaut de la base, ni arrêter l'API."""
    horodatage = datetime.now(timezone.utc).isoformat(timespec="seconds")
    collection = E.collection_active()
    rapport: dict = {"at": horodatage, "collection": collection, "controles": {}}
    alertes: list = []

    # 1. La collection existe, et combien de fiches.
    try:
        qc = _client_qdrant()
        fiches = qc.count(collection, exact=True).count
    except Exception as erreur:
        rapport["etat"] = "alerte"
        rapport["controles"]["collection"] = {"ok": False, "erreur": str(erreur)}
        alertes.append(
            "La collection « %s » est injoignable ou absente : %s\n"
            "C'est exactement le signal du 25/11/2026. Verifier le cluster Qdrant, "
            "puis restaurer depuis _backups_qdrant/." % (collection, erreur))
        _alerter(rapport, alertes, envoyer)
        return rapport

    rapport["controles"]["fiches"] = _controle_fiches(collection, fiches, alertes)

    for nom, controle in (("coherence", lambda: _controle_coherence(qc, collection)),
                          ("temoin", lambda: _controle_temoin(qc, collection)),
                          ("stockage", _controle_stockage)):
        try:
            resultat = controle()
        except Exception as erreur:
            resultat = {"ok": False, "erreur": str(erreur)}
        rapport["controles"][nom] = resultat
        if not resultat.get("ok"):
            alertes.append(_phrase_alerte(nom, resultat))

    rapport["etat"] = "alerte" if alertes else "ok"
    _alerter(rapport, alertes, envoyer)
    return rapport


def _phrase_alerte(nom: str, r: dict) -> str:
    if "erreur" in r:
        return "Controle « %s » impossible : %s" % (nom, r["erreur"])
    if nom == "coherence":
        return ("INCOHERENCE : le fournisseur %s attend des vecteurs de dimension "
                "%s, la collection « %s » en a %s. La recherche rend des resultats "
                "faux SANS lever d'erreur." % (
                    r.get("fournisseur"), r.get("dimension_attendue"),
                    r.get("collection"), r.get("dimension")))
    if nom == "temoin":
        if "raison" in r:
            return "Question temoin non posee : %s" % r["raison"]
        return ("La question temoin ne retrouve plus sa fiche. Question : « %s ». "
                "Attendu dans le titre : « %s ». Remontees : %s.\n"
                "Le nombre de fiches peut etre juste alors que la recherche est "
                "cassee : c'est ce cas." % (
                    r.get("question"), r.get("attendu"), r.get("titres")))
    if nom == "stockage":
        return ("Stockage PostgreSQL a %s %% (%s Mo sur %s). L'autoscaling est "
                "desactive : une base pleine refuse les ecritures, donc les "
                "inscriptions." % (round(r.get("part", 0) * 100),
                                   r.get("utilise_mo"), r.get("limite_mo")))
    return "Controle « %s » en defaut : %s" % (nom, r)


def _alerter(rapport: dict, alertes: list, envoyer: bool) -> None:
    """Journalise toujours, envoie l'e-mail sous conditions. N'interrompt rien."""
    etat = rapport.get("etat", "alerte")
    collection = rapport["collection"]

    if not alertes:
        _LOG.info("surveillance ok — %s", rapport["controles"].get("fiches"))
    for ligne in alertes:
        _LOG.error("surveillance — %s", ligne.replace("\n", " "))

    # L'ordre compte. Le silence se juge sur l'état d'AVANT ce passage : enregistrer
    # d'abord ferait que la toute première alerte se tairait elle-même.
    doit_envoyer = bool(alertes) and envoyer
    if doit_envoyer:
        try:
            ref = reference(collection) or {}
            derniere = ref.get("derniere_alerte")
            if derniere and ref.get("dernier_etat") == etat:
                age_h = (datetime.now(timezone.utc) - derniere).total_seconds() / 3600
                if age_h < SILENCE_APRES_ALERTE_H:
                    _LOG.info("surveillance : alerte deja envoyee il y a %.1f h", age_h)
                    doit_envoyer = False
        except Exception:
            pass  # dans le doute on envoie : une alerte en trop vaut mieux qu'aucune

    try:
        _noter_passage(collection, etat, doit_envoyer)
    except Exception:
        _LOG.exception("surveillance : passage non enregistre")

    if not doit_envoyer:
        return

    adresses = destinataires()
    if not adresses:
        _LOG.error("surveillance : ALERTE sans destinataire "
                   "(SURVEILLANCE_EMAIL ou ADMIN_EMAILS a renseigner)")
        return
    if not _env("SMTP_FROM"):
        _LOG.error("surveillance : ALERTE sans expediteur (SMTP_FROM a renseigner)")
        return

    corps = ("Controle d'integrite de la base de connaissances Amiin.\n"
             "Collection : %s\nDate : %s\n\n%s\n\n— Amiin, surveillance automatique\n"
             % (collection, rapport["at"], "\n\n".join(alertes)))
    import auth
    for adresse in adresses:
        try:
            auth._send_email(adresse, "Amiin — ALERTE base de connaissances", corps)
        except Exception:
            _LOG.exception("surveillance : envoi impossible a %s", adresse)


# ── Minuteur ──────────────────────────────────────────────────────────────────

async def _boucle() -> None:
    intervalle = max(_flottant("SURVEILLANCE_INTERVAL_H", INTERVALLE_DEFAUT_H), 0.25)
    # Un premier contrôle peu après le démarrage, pas pendant : le démarrage est
    # déjà chargé, et un déploiement ne doit pas être ralenti par Qdrant.
    await asyncio.sleep(60)
    while True:
        try:
            # Travail bloquant (Qdrant, embeddings, PostgreSQL) hors de la boucle
            # d'événements, sans quoi l'API cesserait de répondre pendant ce temps.
            await asyncio.to_thread(verifier, True)
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOG.exception("surveillance : passage en echec")
        await asyncio.sleep(intervalle * 3600)


def demarrer() -> asyncio.Task | None:
    """Lance le minuteur. Retourne la tâche, ou None si la surveillance est coupée."""
    if not actif():
        _LOG.info("surveillance desactivee (SURVEILLANCE_ACTIVE=0)")
        return None
    return asyncio.create_task(_boucle(), name="surveillance")
