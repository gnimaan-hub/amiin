# -*- coding: utf-8 -*-
"""
Briques de la campagne de mesure du catalogue et du cache
(voir `run_cache_campaign.py`).

Deux responsabilités :
  1. **Imiter l'app** : envoyer un message comme `chat_controller.dart`, exécuter
     les outils côté client (dont `get_demarche_detail`, au format EXACT de
     `DemarchesService.getDemarcheDetailForAmiin`) et renvoyer les résultats dans
     une passe de suivi. Sans cette fidélité, la campagne mesurerait autre chose
     que ce que vit l'utilisateur.
  2. **Noter objectivement** : les faits attendus ne sont pas écrits à la main,
     ils sont LUS dans le catalogue livré. Une faute de frappe dans un délai
     recopié aurait suffi à produire un faux échec.

La notation automatique reste une aide : chaque réponse est enregistrée en
entier dans le rapport pour pouvoir être relue.
"""
from __future__ import annotations

import json
import re
import time
import unicodedata

import requests

DEVICE = {"X-Amiin-Device": "Campagne"}
OUTILS_LECTURE = {"get_events", "get_notes", "get_demarche_detail"}
ACTION_ACCEPTEE = "Action enregistrée : l'application l'exécute après cette réponse."
MAX_PASSES = 3          # _maxPasses dans chat_controller.dart


# ── Normalisation du texte pour la notation ──────────────────────────────────

def sans_accents(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def normalise(t: str) -> str:
    """Minuscules, sans accents, espaces et apostrophes unifiés."""
    t = sans_accents(t or "")
    t = t.replace("’", "'").replace("‘", "'")
    t = re.sub(r"[^a-z0-9'%]+", " ", t)
    return " ".join(t.split())


MOTS_VIDES = {
    "de", "du", "des", "la", "le", "les", "l", "et", "en", "a", "au", "aux",
    "d", "generale", "general", "direction", "service", "services", "nationale",
    "national", "ministere", "office", "bureau", "republique", "djibouti",
    "djiboutienne", "collectivites", "locales", "pour", "par",
}


def jetons_organisme(nom: str) -> list[str]:
    """Façons acceptables de nommer un guichet dans une réponse.

    Le catalogue écrit « Direction Générale de la Police Nationale (DGPN) » ;
    Amiin dira « la DGPN » ou « la police nationale ». On accepte le sigle entre
    parenthèses, et à défaut les mots porteurs de sens du nom complet.
    """
    jetons = []
    for sigle in re.findall(r"\(([A-Z][A-Za-z0-9&\-]{1,15})\)", nom):
        jetons.append(normalise(sigle))
    sans_sigle = re.sub(r"\([^)]*\)", " ", nom)
    mots = [m for m in normalise(sans_sigle).split() if m not in MOTS_VIDES and len(m) > 3]
    if mots:
        # Deux mots consécutifs : « police nationale », « aménagement territoire »
        jetons.append(" ".join(mots[:2]) if len(mots) > 1 else mots[0])
        jetons.extend(mots[:3])
    return [j for j in dict.fromkeys(jetons) if j]


UNITES = ("jour", "semaine", "mois", "heure", "an", "immediat", "seance")


def delai_present(delai: str, reponse: str) -> bool:
    """Le délai annoncé par le portail se retrouve-t-il dans la réponse ?

    On exige l'unité ET tous les nombres du délai (« 2 à 3 jours » ne doit pas
    être validé par « 3 jours »). Un délai sans chiffre (« Immédiat ») est
    cherché tel quel.
    """
    d, r = normalise(delai), normalise(reponse)
    if not d:
        return False
    nombres = re.findall(r"\d+", d)
    unite = next((u for u in UNITES if u in d), None)
    if not nombres:
        return any(mot in r for mot in d.split() if len(mot) > 4)
    if unite and unite not in r:
        return False
    return all(n in re.findall(r"\d+", r) for n in nombres)


def pieces_presentes(pieces: list[str], reponse: str) -> int:
    """Nombre de pièces justificatives reconnaissables dans la réponse."""
    r = normalise(reponse)
    trouvees = 0
    for piece in pieces:
        mots = [m for m in normalise(piece).split() if len(m) > 4 and m not in MOTS_VIDES]
        # Une pièce compte si son mot le plus distinctif apparaît
        if mots and any(m in r for m in mots[:3]):
            trouvees += 1
    return trouvees


# ── Fiche de démarche, au format exact renvoyé par l'app ─────────────────────

def fiche_pour_amiin(d: dict, libelle_categorie: str) -> str:
    """Réplique de `DemarchesService.getDemarcheDetailForAmiin` (Dart).

    Toute divergence ici ferait mesurer à la campagne un contexte que l'app
    n'envoie pas.
    """
    lignes = [f"# {d['title']}",
              f"Catégorie : {libelle_categorie}",
              "Type : " + ("Démarche (procédure)" if d.get("type") == "démarche"
                           else "Fiche d'information")]
    if d.get("beneficiaires"):
        lignes.append(f"Bénéficiaires : {d['beneficiaires']}")
    lignes.append(f"\n## Description\n{d.get('description', '')}")
    if d.get("conditions"):
        lignes.append(f"\n## Conditions\n{d['conditions']}")

    pieces = d.get("pieces_justificatives") or []
    if pieces:
        lignes.append("\n## Pièces justificatives")
        for p in pieces:
            if isinstance(p, dict):
                for doc in p.get("documents", []):
                    lignes.append(f"  [{p.get('cas', '')}] - {doc}")
            else:
                lignes.append(f"- {p}")

    etapes = d.get("etapes") or []
    if etapes:
        lignes.append("\n## Étapes")
        for i, e in enumerate(etapes, 1):
            desc = e.get("description", "") if isinstance(e, dict) else e
            lignes.append(f"{i}. {desc}")
    if d.get("delai"):
        lignes.append(f"\n## Délai\n{d['delai']}")
    if d.get("cout"):
        lignes.append(f"\n## Coût\n{d['cout']}")
    org = d.get("organisme") or {}
    if org.get("nom"):
        lignes.append(f"\n## Organisme compétent\n{org['nom']}")
        if org.get("adresse"):
            lignes.append(f"Adresse : {org['adresse']}")
        if org.get("horaires"):
            lignes.append(f"Horaires : {org['horaires']}")
        if org.get("contact"):
            lignes.append(f"Contact : {org['contact']}")
    if d.get("resultat"):
        lignes.append(f"\n## Résultat attendu\n{d['resultat']}")
    if d.get("url"):
        lignes.append(f"\nSource : {d['url']}")
    return "\n".join(lignes) + "\n"


# ── Client qui imite l'app ───────────────────────────────────────────────────

class ClientApp:
    """Un « téléphone » : historique, catalogue local, exécution des outils."""

    def __init__(self, api: str, catalogue: dict[str, dict], libelles: dict[str, str],
                 profil: dict | None = None, preferences: dict | None = None):
        self.api = api.rstrip("/")
        self.catalogue = catalogue        # 'egouv_100002' -> fiche
        self.libelles = libelles          # id -> libellé de catégorie
        self.profil = profil or {}
        self.preferences = preferences or {
            "tone": "neutral", "response_length": "balanced",
            "expertise_level": "standard", "ai_language": "fr",
            "show_sources": False, "currency": "DJF",
        }
        self.historique: list[dict] = []

    def _contexte(self) -> dict:
        """Même forme que `_buildClientContext` dans chat_controller.dart."""
        from datetime import datetime
        ctx: dict = {"now": datetime.now().isoformat(timespec="seconds"),
                     "recent_actions": []}
        if self.profil:
            ctx["profile"] = self.profil
        return ctx

    def _resultat_outil(self, tc: dict) -> dict:
        nom, entree = tc["name"], tc.get("input") or {}
        if nom == "get_demarche_detail":
            did = entree.get("demarche_id", "")
            fiche = self.catalogue.get(did)
            contenu = (fiche_pour_amiin(fiche, self.libelles.get(did, "?")) if fiche
                       else f"Démarche introuvable : {did}")
        elif nom in ("get_notes", "get_events"):
            contenu = "[]"
        else:
            contenu = ACTION_ACCEPTEE
        return {"tool_use_id": tc["id"], "content": contenu}

    def envoyer_robuste(self, message: str, essais: int = 2) -> dict:
        """Comme `envoyer`, mais une coupure réseau n'emporte pas la campagne.

        Le flux SSE peut rester muet assez longtemps pour dépasser le délai
        (reformulation + recherche + génération). Une question perdue serait
        notée comme un échec du mode testé, ce qui fausserait la comparaison :
        on réessaie une fois, puis on enregistre l'erreur telle quelle.
        """
        derniere = None
        for essai in range(1, essais + 1):
            try:
                res = self.envoyer(message)
                if not res.get("erreur"):
                    return res
                derniere = res
            except requests.RequestException as e:
                derniere = {"erreur": f"{type(e).__name__}: {e}", "texte": "",
                            "outils": [], "usages": [], "sources": [], "passes": 0}
            if essai < essais:
                # L'historique du client doit repartir propre : la question a
                # peut-être été à moitié jouée.
                self.historique = []
                time.sleep(5)
        return derniere

    def envoyer(self, message: str, timeout: int = 300) -> dict:
        """Un message utilisateur, passes d'outils comprises.

        Retourne le texte, les outils appelés, les sources et l'usage cumulé
        de toutes les passes — c'est l'usage qui porte la mesure du cache.
        """
        corps = {
            "message": message,
            "history": self.historique[-10:],
            "client_context": self._contexte(),
            "expand": True,
            "user_preferences": self.preferences,
        }
        texte, outils, sources, passes = "", [], [], 0
        usages: list[dict] = []
        appels: list[dict] = []
        resultats: list[dict] = []

        for passe in range(1, MAX_PASSES + 1):
            if appels:
                corps["pending_tool_uses"] = appels
                corps["tool_results"] = resultats
            r = requests.post(f"{self.api}/chat/stream", json=corps,
                              headers={**DEVICE, "Accept": "text/event-stream"},
                              stream=True, timeout=timeout)
            if r.status_code != 200:
                return {"erreur": f"HTTP {r.status_code} : {r.text[:300]}",
                        "texte": texte, "outils": outils, "usages": usages,
                        "sources": sources, "passes": passes}
            fin = None
            morceau = ""
            for ligne in r.iter_lines(decode_unicode=True):
                if not ligne or not ligne.startswith("data: "):
                    continue
                ev = json.loads(ligne[6:])
                if ev.get("type") == "token":
                    morceau += ev.get("text", "")
                elif ev.get("type") == "error":
                    return {"erreur": ev.get("detail", "erreur serveur"),
                            "texte": texte + morceau, "outils": outils,
                            "usages": usages, "sources": sources, "passes": passes}
                elif ev.get("type") == "done":
                    fin = ev
                    break
            passes = passe
            texte += morceau
            if fin is None:
                break
            usages.append(fin.get("usage") or {})
            sources.extend(fin.get("sources") or [])
            tool_calls = fin.get("tool_calls") or []
            outils.extend(tc["name"] for tc in tool_calls)
            lectures = [tc for tc in tool_calls if tc["name"] in OUTILS_LECTURE]
            if not lectures or passe == MAX_PASSES:
                break
            # Passe de suivi : comme l'app, on renvoie un résultat par appel
            appels = [{"id": tc["id"], "name": tc["name"], "input": tc.get("input") or {}}
                      for tc in tool_calls]
            resultats = [self._resultat_outil(tc) for tc in tool_calls]

        self.historique.append({"role": "user", "content": message[:12000]})
        self.historique.append({"role": "assistant", "content": texte[:12000]})
        return {"texte": texte, "outils": outils, "usages": usages,
                "sources": sources, "passes": passes, "erreur": None}


# ── Coût, aligné sur usage.py ────────────────────────────────────────────────

# Tarifs : copie de MODEL_PRICES dans usage.py, qui fait foi. On ne l'importe
# pas (usage.py tire auth.py, qui exige JWT_SECRET_KEY : un simple calcul de
# coût n'a pas à dépendre d'un secret). `test_prix_identiques_a_usage_py` dans
# tests/test_cache_campaign.py échoue si les deux tables divergent.
# Indispensable depuis la campagne qui COMPARE DES MODÈLES (fidélité du somali,
# 07/12/2026) : avec la table réduite à Haiku 5.5, Sonnet 5 était chiffré vingt
# fois trop bas sans qu'aucune erreur ne le signale.
PRIX = {
    "claude-haiku-4-5":  {"input": 1.00, "output": 5.00},
    "claude-sonnet-5":   {"input": 2.00, "output": 10.00},
    "claude-haiku-5-5":  {"input": 0.10, "output": 0.50},
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00},
}

RATIO_LECTURE, RATIO_ECRITURE_5M, RATIO_ECRITURE_1H = 0.10, 1.25, 2.00


def cout_usage(u: dict, modele: str, ttl: str) -> float:
    """Coût d'une passe. Le ratio d'écriture dépend du TTL : 1,25× à 5 minutes,
    2× à une heure (usage.py ne connaît que 1,25×, il sous-estimerait le 1h)."""
    p = next((v for k, v in sorted(PRIX.items(), key=lambda kv: -len(kv[0]))
              if modele == k or modele.startswith(k)),
             {"input": 2.00, "output": 10.00})   # inconnu : tarif prudent
    ecriture = RATIO_ECRITURE_1H if ttl == "1h" else RATIO_ECRITURE_5M
    entree = (u.get("claude_input", 0)
              + u.get("claude_cache_read", 0) * RATIO_LECTURE
              + u.get("claude_cache_write", 0) * ecriture)
    return (entree * p["input"] + u.get("claude_output", 0) * p["output"]) / 1_000_000


def total_usages(usages: list[dict], modele: str, ttl: str) -> dict:
    return {
        "cout_usd":    round(sum(cout_usage(u, modele, ttl) for u in usages), 8),
        "entree":      sum(u.get("claude_input", 0) for u in usages),
        "sortie":      sum(u.get("claude_output", 0) for u in usages),
        "cache_lu":    sum(u.get("claude_cache_read", 0) for u in usages),
        "cache_ecrit": sum(u.get("claude_cache_write", 0) for u in usages),
        "passes":      len(usages),
    }

# ── Qualité « absolue » d'une réponse, indépendante de la fiche visée ────────
# Le premier essai à vide l'a montré : à « on m'a volé mon téléphone », Amiin
# répond très bien depuis une fiche rédigée de la base, sans jamais citer la
# fiche PROC-30. Compter cela comme un échec aurait été un faux négatif. On
# mesure donc aussi, séparément, si la réponse est CONCRÈTE — quelle que soit
# sa source.

INSTITUTIONS = ("commissariat", "prefecture", "direction", "ministere", "mairie",
                "dgpn", "dgpf", "hopital", "tribunal", "greffe", "agence",
                "office", "bureau", "guichet", "cnss", "onead", "edd", "anpi",
                "police", "gendarmerie", "consulat", "ambassade", "douane",
                "service", "centre", "secretariat", "caisse")

def nomme_un_guichet(reponse: str) -> bool:
    r = normalise(reponse)
    return any(i in r for i in INSTITUTIONS)


def nomme_un_delai(reponse: str) -> bool:
    r = normalise(reponse)
    if re.search(r"\b(immediat|immediate|le jour meme|sur le champ|aussitot)\b", r):
        return True
    return bool(re.search(r"\b\d+\s*(a\s*\d+\s*)?(jour|semaine|mois|heure|an)", r))


def reference_proc_dans_sources(proc: str, sources: list[dict]) -> int:
    """Rang (1 = premier) de la fiche PROC visée parmi les sources retenues ;
    0 si elle n'y est pas. Les titres des chunks PROC portent « (PROC-n) »."""
    if not proc:
        return 0
    cible = f"({proc.lower()})"
    for i, s in enumerate(sources, 1):
        if cible in (s.get("titre") or s.get("title") or "").lower():
            return i
    return 0
