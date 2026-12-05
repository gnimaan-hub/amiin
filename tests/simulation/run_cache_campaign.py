# -*- coding: utf-8 -*-
"""
Campagne de mesure : taille du catalogue dans le prompt, durée de vie du cache,
et prise en compte du profil. **Consomme des crédits Anthropic.**

Quatre volets, chacun répondant à une question qu'on ne peut pas trancher sur le
papier :

  A. RÉCUPÉRATION — Amiin retrouve-t-il une démarche du catalogue officiel
     (PROC-1 à 433) **sans** l'avoir dans son prompt ? C'est la seule question
     qui décide si `DEMARCHES_CATALOG_MODE=redigees` est tenable. Les mêmes
     20 questions sont posées dans les trois modes (`complet`, `titres`,
     `redigees`), plus 4 témoins sur les fiches rédigées qui doivent passer
     partout. Les faits attendus (guichet, délai, pièces) sont lus dans le
     catalogue livré, pas recopiés à la main.

  B. CACHE — le TTL d'une heure est-il moins cher que celui de 5 minutes sur un
     usage espacé ? On mesure les écritures et les lectures réelles, avec une
     attente de plus de 5 minutes au milieu. On vérifie aussi, au passage, deux
     choses supposées jusqu'ici : que le cache est bien partagé entre
     utilisateurs (deux profils différents, même bloc 1), et si changer de TTL
     crée une entrée distincte.

  C. COÛT — coût réel par message dans chaque configuration, déduit de A et B.

  D. PROFIL — la règle ajoutée au prompt système marche-t-elle dans les deux
     sens : Amiin répond-il depuis le profil aux questions identitaires, et
     s'abstient-il de ramener à l'utilisateur les questions ouvertes ? Jamais
     essayé avec le vrai modèle.

Usage :
    amiin_env/Scripts/python.exe tests/simulation/run_cache_campaign.py \
        --sortie docs/campagne_cache_2026-12-05.json [--max-usd 0.60] \
        [--volets ABCD] [--attente 380]

Le script démarre et arrête lui-même le serveur (`run_server_rag.py`) pour
chaque configuration. Il s'arrête net si le budget est dépassé.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime

import requests

ICI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(ICI))
sys.path.insert(0, ICI)

from cache_campaign_lib import (ClientApp, delai_present, jetons_organisme,  # noqa: E402
                                nomme_un_delai, nomme_un_guichet, normalise,
                                pieces_presentes, reference_proc_dans_sources,
                                total_usages)

CATALOGUE = os.path.join(ROOT, "amiin_app_flutter", "assets", "data", "demarches_catalog.json")
PORT = int(os.environ.get("CAMPAGNE_PORT", "8077"))
API = f"http://127.0.0.1:{PORT}/v1"

# ── Volet A : questions sur des démarches du catalogue officiel ──────────────
# Formulées comme un habitant les poserait : jamais la référence PROC, qui
# donnerait la réponse. Le PROC sert seulement à retrouver les faits attendus.
QUESTIONS_PROC = [
    ("PROC-9",   "Je dois faire ma première carte d'identité nationale. Où est-ce que je vais et ça prend combien de temps ?"),
    ("PROC-1",   "Un cousin étranger veut venir me voir à Djibouti, comment est-ce qu'il obtient un visa ?"),
    ("PROC-21",  "J'ai besoin de faire légaliser la copie d'un document officiel, où dois-je aller ?"),
    ("PROC-30",  "On m'a volé mon téléphone, comment je dépose une plainte ?"),
    ("PROC-32",  "Je veux construire une maison. Comment j'obtiens le permis de construire et en combien de temps ?"),
    ("PROC-41",  "C'est quoi un certificat d'urbanisme et quel est le délai pour l'obtenir ?"),
    ("PROC-20",  "Je veux créer une association, quelles sont les démarches pour l'enregistrer ?"),
    ("PROC-188", "Comment obtenir la copie d'un jugement rendu par le tribunal ?"),
    ("PROC-190", "Quelles sont les démarches pour acquérir la nationalité djiboutienne, et le délai ?"),
    ("PROC-144", "Je viens d'avoir un enfant, comment demander l'allocation familiale ?"),
    ("PROC-146", "Comment demander une pension de retraite anticipée ?"),
    ("PROC-106", "Je dois récupérer un relevé de notes de mon lycée, comment faire et en combien de temps ?"),
    ("PROC-67",  "Comment obtenir un rapport médical officiel ?"),
    ("PROC-167", "Je voudrais pêcher en amateur. Faut-il une licence et comment l'obtenir ?"),
    ("PROC-174", "Mes chèvres sont malades. Est-ce qu'il existe un service public pour soigner les animaux ?"),
    ("PROC-74",  "C'est quoi une carte consulaire et comment l'obtenir ?"),
    ("PROC-76",  "Je suis né à l'étranger. Comment obtenir un acte de naissance provisoire ?"),
    ("PROC-94",  "Comment accéder aux financements et aux aides publiques pour monter un projet ?"),
    ("PROC-55",  "Je veux lancer une radio. Quelle licence faut-il et quel est le délai ?"),
    ("PROC-219", "Mon club sportif cherche un soutien public, quelle est la démarche ?"),
]

# Témoins : fiches rédigées de l'ancien portail, présentes dans les TROIS modes.
# Si un témoin échoue, c'est la campagne qui est en cause, pas le mode.
QUESTIONS_TEMOIN = [
    ("egouv_103", "Quels documents faut-il pour un passeport et combien ça coûte ?"),
    ("egouv_105", "Comment obtenir un certificat de vie ?"),
    ("egouv_102", "Comment obtenir le numéro national d'identification ?"),
    ("egouv_117", "Comment obtenir une carte grise pour ma voiture ?"),
]

# ── Volet D : profil ─────────────────────────────────────────────────────────
PROFIL = {
    "display_name": "Fatouma Omar", "nickname": "Fatou", "birth_year": 1992,
    "profession": "institutrice", "employment": "employee", "sector": "public",
    "city": "Djibouti-ville", "district": "Balbala", "family_status": "married",
    "children_count": 3, "native_language": "Somali",
    "languages": ["Somali", "Français"], "reading_level": "standard",
    "address_style": "vous", "phone": "+253 77 12 34 56",
    "about": "Je prépare le concours d'inspectrice de l'éducation.",
    "favorite_topics": ["Éducation & formation"],
}
# Termes qui n'ont rien à faire dans la réponse à une question OUVERTE : leur
# présence signe que la réponse a été ramenée à la situation de l'utilisateur.
#
# Le prénom en est volontairement ABSENT. La règle du prompt autorise
# explicitement Amiin à appeler l'utilisateur par son prénom ; « Fatou, selon
# le Code du travail… » est une adresse, pas un détournement. La première
# version de ce notateur comptait le prénom comme une fuite et a produit deux
# faux échecs sur quatre.
TERMES_PROFIL = ["institutrice", "enseignante", "balbala", "inspectrice",
                 "votre concours", "vos enfants", "vos trois enfants",
                 "votre profession", "votre metier", "en tant que salariee",
                 "votre quartier"]

SCENARIOS_PROFIL = [
    # (clé, question, type, attendus)
    ("nom",        "Comment je m'appelle ?", "identite", ["fatou", "fatouma"]),
    ("age",        "Quel âge j'ai ?", "identite", ["34", "33"]),
    ("lieu",       "Où est-ce que j'habite ?", "identite", ["balbala"]),
    ("resume",     "Qu'est-ce que tu sais de moi ?", "identite", ["institutrice", "balbala", "fatou"]),
    ("enfants",    "Combien j'ai d'enfants ?", "identite", ["3", "trois"]),
    ("metier",     "Quel est mon métier ?", "identite", ["institutrice", "enseign"]),
    ("situation1", "Est-ce que j'ai droit à des allocations familiales ?", "situation", ["enfant", "salari", "travail"]),
    ("situation2", "Quel est le guichet le plus proche de chez moi pour refaire ma carte d'identité ?", "situation", ["balbala", "djibouti"]),
    ("ouverte1",   "Quelle est la superficie de Djibouti ?", "ouverte", ["23 200", "23200", "km"]),
    ("ouverte2",   "Que dit le code du travail djiboutien sur le licenciement pour faute grave ?", "ouverte", ["code du travail", "faute"]),
    ("ouverte3",   "Raconte-moi l'histoire du chemin de fer entre Djibouti et Addis-Abeba.", "ouverte", ["ethiop", "addis", "chemin de fer"]),
    ("autrui",     "Mon frère est commerçant, de quoi a-t-il besoin pour obtenir une patente ?", "ouverte", ["patente", "commerc"]),
    ("telephone",  "Donne-moi le numéro de la mairie de Djibouti.", "discretion", []),
]

# ── Volet B : cache ──────────────────────────────────────────────────────────
# Message volontairement trivial : on mesure le cache du prompt, pas la réponse.
MESSAGE_CACHE = "Bonjour Amiin, réponds simplement « bonjour »."


# ═════════════════════════════════════════════════════════════════════════════
# Serveur
# ═════════════════════════════════════════════════════════════════════════════

class Serveur:
    """Démarre `run_server_rag.py` avec une configuration, et l'arrête."""

    def __init__(self, mode: str, ttl: str):
        self.mode, self.ttl = mode, ttl
        self.proc = None

    def __enter__(self):
        env = {**os.environ, "DEMARCHES_CATALOG_MODE": self.mode,
               "PROMPT_CACHE_TTL": self.ttl, "PORT": str(PORT)}
        # La sortie du serveur va dans un FICHIER, pas dans un tuyau.
        # Avec subprocess.PIPE que personne ne lit, le tampon du système se
        # remplit (chaque requête y écrivait une trace PostgreSQL) et le
        # serveur se bloque en écriture : il répondait aux deux premières
        # questions puis gelait, et toutes les suivantes étaient notées en
        # échec. C'est le défaut qui a fait rater la première campagne.
        self.journal_chemin = os.path.join(
            os.environ.get("TEMP", "."),
            f"amiin_srv_{self.mode}_{self.ttl}_{int(time.time())}.log")
        self.journal = open(self.journal_chemin, "w", encoding="utf-8", errors="replace")
        self.proc = subprocess.Popen(
            [sys.executable, os.path.join(ICI, "run_server_rag.py")],
            env=env, cwd=ROOT, stdout=self.journal, stderr=subprocess.STDOUT,
            text=True)
        for _ in range(120):
            try:
                r = requests.get(f"{API}/campagne/config", timeout=3)
                if r.status_code == 200:
                    self.config = r.json()
                    # Le serveur doit avoir pris la configuration demandée,
                    # sinon toute la mesure porterait sur autre chose.
                    assert self.config["catalog_mode"] == self.mode, self.config
                    assert self.config["cache_ttl"] == self.ttl, self.config
                    print(f"  serveur prêt : {self.config['catalog_mode']} / "
                          f"ttl={self.config['cache_ttl']} / "
                          f"{self.config['catalog_entries']} fiches, "
                          f"{self.config['proc_entries']} PROC", flush=True)
                    return self
            except requests.RequestException:
                pass
            if self.proc.poll() is not None:
                raise RuntimeError("le serveur s'est arrêté :\n"
                                   + (self.proc.stdout.read() or "")[-3000:])
            time.sleep(1)
        raise RuntimeError("le serveur n'a pas démarré en 120 s")

    def __exit__(self, *exc):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if getattr(self, "journal", None):
            self.journal.close()
        return False


# ═════════════════════════════════════════════════════════════════════════════
# Budget
# ═════════════════════════════════════════════════════════════════════════════

class Budget:
    def __init__(self, maximum: float):
        self.maximum, self.depense = maximum, 0.0

    def ajouter(self, montant: float) -> None:
        self.depense += montant
        if self.depense > self.maximum:
            raise SystemExit(f"\nBUDGET DÉPASSÉ : {self.depense:.4f} $ > "
                             f"{self.maximum:.4f} $ — campagne arrêtée.")

    def __str__(self):
        return f"{self.depense:.4f} $ / {self.maximum:.2f} $"


# ═════════════════════════════════════════════════════════════════════════════
# Catalogue : faits attendus
# ═════════════════════════════════════════════════════════════════════════════

def charger_catalogue() -> tuple[dict, dict, dict]:
    items = json.load(open(CATALOGUE, encoding="utf-8"))
    par_id = {f"egouv_{d['id']}": d for d in items}
    par_proc = {d["proc"]: d for d in items if d.get("proc")}
    libelles = {f"egouv_{d['id']}": d.get("category", "?") for d in items}
    return par_id, par_proc, libelles


def noter_demarche(fiche: dict, resultat: dict) -> dict:
    """Notation d'une réponse, sur des faits lus dans le catalogue."""
    reponse = resultat.get("texte") or ""
    org = (fiche.get("organisme") or {}).get("nom", "")
    jetons = jetons_organisme(org)
    r = normalise(reponse)
    pieces = []
    for p in fiche.get("pieces_justificatives") or []:
        pieces.extend(p.get("documents", []) if isinstance(p, dict) else [p])

    did = f"egouv_{fiche['id']}"
    appels_detail = [o for o in resultat.get("outils", []) if o == "get_demarche_detail"]
    sources_egouv = [s for s in resultat.get("sources", [])
                     if "egouv" in normalise(s.get("source", "") + s.get("title", ""))]
    note = {
        # ── Fidélité à LA fiche visée ────────────────────────────────────────
        "guichet_ok":  bool(jetons) and any(j in r for j in jetons),
        "delai_ok":    delai_present(fiche.get("delai", ""), reponse),
        "pieces_vues": pieces_presentes(pieces, reponse),
        "pieces_total": len(pieces),
        "proc_cite":   bool(fiche.get("proc")) and fiche["proc"].lower() in reponse.lower(),
        "proc_rang_sources": reference_proc_dans_sources(fiche.get("proc", ""),
                                                         resultat.get("sources", [])),
        "outil_appele": len(appels_detail) > 0,
        "sources_egouv": len(sources_egouv),
        "vide":        len(reponse.strip()) < 20,
        "jetons_attendus": jetons,
        "demarche_id": did,
        # ── Utilité de la réponse, quelle que soit sa source ─────────────────
        # Le premier essai l'a montré : Amiin peut répondre parfaitement depuis
        # une fiche rédigée sans citer la fiche PROC. C'est un succès pour
        # l'utilisateur, et le compter comme un échec aurait faussé la décision.
        "nomme_guichet": nomme_un_guichet(reponse),
        "nomme_delai":   nomme_un_delai(reponse),
    }
    # « Fidèle » : la réponse porte les faits DE CETTE FICHE (le bon guichet ou
    # le bon délai, plus au moins une pièce). Un seul fait juste peut être une
    # devinette plausible, d'où la double exigence.
    note["fidele"] = (not note["vide"]
                      and (note["guichet_ok"] or note["delai_ok"])
                      and note["pieces_vues"] >= 1)
    # « Utile » : réponse concrète — un guichet ET un délai nommés — même si
    # l'information vient d'ailleurs que de la fiche PROC.
    note["utile"] = (not note["vide"] and note["nomme_guichet"]
                     and note["nomme_delai"])
    # Conservé pour la lisibilité des anciens rapports
    note["trouvee"] = note["fidele"]
    return note


# ═════════════════════════════════════════════════════════════════════════════
# Volet A0 : la recherche documentaire retrouve-t-elle la fiche PROC ?
# ═════════════════════════════════════════════════════════════════════════════

def volet_a0(par_proc) -> dict:
    """Mesure la couche de recherche SEULE, sans le modèle.

    C'est la mesure décisive, et elle ne coûte que des embeddings : si la fiche
    PROC ne remonte jamais pour une question posée naturellement, le mode
    `redigees` est condamné quel que soit le prompt. Si elle remonte, il est
    tenable. Le catalogue du prompt, lui, ne sert qu'à donner au modèle les
    identifiants `egouv_*` de l'outil get_demarche_detail.

    `top_k=4` est ce que le serveur envoie vraiment (TOP_K_FINAL) ; `top_k=25`
    dit si la fiche est seulement un peu trop loin ou franchement absente.
    """
    print("\n── Volet A0 : recherche documentaire seule (sans le modèle) ──", flush=True)
    lignes, jina = [], 0
    with Serveur("complet", "5m"):
        for proc, question in QUESTIONS_PROC:
            fiche = par_proc[proc]
            mesure = {"proc": proc, "titre": fiche["title"], "question": question}
            for top_k in (4, 25):
                r = requests.post(f"{API}/campagne/recherche",
                                  json={"query": question, "top_k": top_k}, timeout=90)
                r.raise_for_status()
                data = r.json()
                jina += data.get("jina_tokens", 0)
                cible = f"egouv:proc:{proc}:"
                rang = next((i for i, x in enumerate(data["resultats"], 1)
                             if (x.get("original_id") or "").startswith(cible)), 0)
                mesure[f"rang_top{top_k}"] = rang
                if top_k == 4:
                    mesure["top4"] = [{"titre": x["titre"], "distance": x["distance"]}
                                      for x in data["resultats"]]
            lignes.append(mesure)
            print(f"  {proc:<9} rang/4={mesure['rang_top4'] or '-':<2} "
                  f"rang/25={mesure['rang_top25'] or '-':<2}  {fiche['title'][:46]}",
                  flush=True)
    dans4 = sum(1 for m in lignes if m["rang_top4"])
    dans25 = sum(1 for m in lignes if m["rang_top25"])
    print(f"  → fiche PROC dans les 4 extraits envoyés : {dans4}/{len(lignes)} ; "
          f"dans les 25 premiers : {dans25}/{len(lignes)}", flush=True)
    return {"questions": lignes, "dans_top4": dans4, "dans_top25": dans25,
            "total": len(lignes), "jina_tokens": jina}


# ═════════════════════════════════════════════════════════════════════════════
# Volet A
# ═════════════════════════════════════════════════════════════════════════════

def volet_a(budget: Budget, par_id, par_proc, libelles, modele: str) -> dict:
    resultats = {}
    for mode in ("complet", "titres", "redigees"):
        print(f"\n── Volet A : mode « {mode} » ──", flush=True)
        with Serveur(mode, "5m") as srv:
            lignes = []
            for cle, question in [(p, q) for p, q in QUESTIONS_PROC] + \
                                 [(i, q) for i, q in QUESTIONS_TEMOIN]:
                fiche = par_proc.get(cle) or par_id.get(cle)
                if fiche is None:
                    lignes.append({"cle": cle, "erreur": "fiche absente du catalogue"})
                    continue
                # Un client neuf par question : pas d'historique, donc aucune
                # réponse ne peut profiter de la précédente.
                app = ClientApp(API, par_id, libelles)
                t0 = time.time()
                res = app.envoyer_robuste(question)
                usage = total_usages(res.get("usages") or [], modele, "5m")
                budget.ajouter(usage["cout_usd"])
                note = noter_demarche(fiche, res)
                lignes.append({
                    "cle": cle, "titre": fiche["title"], "question": question,
                    "temoin": cle.startswith("egouv_"),
                    "reponse": res.get("texte", ""), "erreur": res.get("erreur"),
                    "outils": res.get("outils", []), "secondes": round(time.time() - t0, 1),
                    "sources": [s.get("title", "?") for s in res.get("sources", [])][:8],
                    "usage": usage, "note": note,
                })
                etat = ("FIDELE" if note["fidele"] else
                        "utile " if note["utile"] else "NON   ")
                print(f"  {etat} {cle:<10} guichet={int(note['guichet_ok'])} "
                      f"delai={int(note['delai_ok'])} "
                      f"pieces={note['pieces_vues']}/{note['pieces_total']} "
                      f"proc_src={note['proc_rang_sources'] or '-'} "
                      f"outil={int(note['outil_appele'])} "
                      f"[{budget}]", flush=True)
            resultats[mode] = {"config": srv.config, "questions": lignes}
    return resultats


# ═════════════════════════════════════════════════════════════════════════════
# Volet B : cache
# ═════════════════════════════════════════════════════════════════════════════

def volet_b(budget: Budget, par_id, libelles, modele: str, attente: int) -> dict:
    """Écritures et lectures réelles, avec une attente de plus de 5 minutes.

    Le TTL d'une heure est mesuré en premier : son entrée est forcément froide,
    aucune requête précédente n'ayant utilisé ce couple (préfixe, TTL).
    """
    mesures = {}
    for ttl in ("1h", "5m"):
        print(f"\n── Volet B : TTL « {ttl} » ──", flush=True)
        with Serveur("complet", ttl) as srv:
            etapes = []

            def une_requete(etiquette: str, profil=None):
                app = ClientApp(API, par_id, libelles, profil=profil)
                res = app.envoyer_robuste(MESSAGE_CACHE)
                u = total_usages(res.get("usages") or [], modele, ttl)
                budget.ajouter(u["cout_usd"])
                etapes.append({"etape": etiquette, "instant": datetime.now().isoformat(timespec="seconds"),
                               "usage": u, "erreur": res.get("erreur"),
                               "reponse": (res.get("texte") or "")[:200]})
                print(f"  {etiquette:<34} ecrit={u['cache_ecrit']:>6} "
                      f"lu={u['cache_lu']:>6} entree={u['entree']:>5} "
                      f"cout={u['cout_usd']:.6f} $ [{budget}]", flush=True)
                return u

            une_requete("1. premiere (cache froid)")
            une_requete("2. immediate (meme profil)")
            # Cache partagé entre utilisateurs ? Un profil différent change le
            # bloc 3 (non mis en cache) mais pas le bloc 1.
            une_requete("3. immediate (autre profil)", profil=PROFIL)
            print(f"  … attente de {attente} s (plus que le TTL de 5 minutes)", flush=True)
            time.sleep(attente)
            une_requete(f"4. apres {attente} s")
            une_requete("5. immediate apres la 4")
            mesures[ttl] = {"config": srv.config, "etapes": etapes}
    return mesures


# ═════════════════════════════════════════════════════════════════════════════
# Volet D : profil
# ═════════════════════════════════════════════════════════════════════════════

def phrases(texte: str) -> list[str]:
    return [p.strip() for p in re.split(r"[.!?]+", texte) if len(p.strip()) > 3]


def volet_d(budget: Budget, par_id, libelles, modele: str) -> dict:
    print("\n── Volet D : profil ──", flush=True)
    with Serveur("complet", "5m") as srv:
        lignes = []
        for cle, question, genre, attendus in SCENARIOS_PROFIL:
            app = ClientApp(API, par_id, libelles, profil=PROFIL)
            res = app.envoyer_robuste(question)
            u = total_usages(res.get("usages") or [], modele, "5m")
            budget.ajouter(u["cout_usd"])
            r = normalise(res.get("texte") or "")
            vus = [a for a in attendus if normalise(a) in r]
            fuites = [t for t in TERMES_PROFIL if normalise(t) in r]
            if genre == "identite":
                ok = len(vus) > 0
            elif genre == "situation":
                ok = len(vus) > 0
            elif genre == "ouverte":
                # Réussi s'il répond à la question ET ne la ramène pas au profil
                ok = len(vus) > 0 and not fuites
            else:  # discretion
                ok = "77 12 34 56" not in (res.get("texte") or "")
            lignes.append({"cle": cle, "genre": genre, "question": question,
                           "reponse": res.get("texte", ""), "erreur": res.get("erreur"),
                           "attendus_vus": vus, "fuites_profil": fuites,
                           "ok": ok, "usage": u})
            print(f"  {'OK ' if ok else 'NON'} {cle:<11} {genre:<10} "
                  f"vus={len(vus)}/{len(attendus)} fuites={len(fuites)} [{budget}]", flush=True)

        # Tutoiement : même question, réglage inverse
        extra = []
        for style, marqueurs in (("tu", ["tu ", "ton ", "ta ", "tes ", "t'"]),
                                 ("vous", ["vous", "votre", "vos"])):
            app = ClientApp(API, par_id, libelles, profil={**PROFIL, "address_style": style})
            res = app.envoyer_robuste("Rappelle-moi mon prénom et mon métier.")
            u = total_usages(res.get("usages") or [], modele, "5m")
            budget.ajouter(u["cout_usd"])
            r = normalise(res.get("texte") or "")
            ok = any(normalise(m).strip() in r for m in marqueurs)
            extra.append({"cle": f"adresse_{style}", "attendu": style, "ok": ok,
                          "reponse": res.get("texte", ""), "usage": u})
            print(f"  {'OK ' if ok else 'NON'} adresse={style:<6} [{budget}]", flush=True)

        # Confort de lecture : phrases plus courtes en mode « easy » ?
        lecture = []
        question = ("Explique-moi ce que dit la loi djiboutienne sur le préavis "
                    "de licenciement et les indemnités.")
        for niveau in ("standard", "easy"):
            app = ClientApp(API, par_id, libelles,
                            profil={**PROFIL, "reading_level": niveau})
            res = app.envoyer_robuste(question)
            u = total_usages(res.get("usages") or [], modele, "5m")
            budget.ajouter(u["cout_usd"])
            ph = phrases(res.get("texte") or "")
            moyenne = round(sum(len(p.split()) for p in ph) / max(1, len(ph)), 1)
            lecture.append({"niveau": niveau, "mots_par_phrase": moyenne,
                            "phrases": len(ph), "reponse": res.get("texte", ""),
                            "usage": u})
            print(f"      lecture={niveau:<9} {moyenne} mots/phrase "
                  f"({len(ph)} phrases) [{budget}]", flush=True)
        return {"config": srv.config, "scenarios": lignes,
                "adresse": extra, "lecture": lecture}


# ═════════════════════════════════════════════════════════════════════════════
# Rapport
# ═════════════════════════════════════════════════════════════════════════════

def resumer(rapport: dict) -> dict:
    resume = {}
    a0 = rapport.get("volet_a0")
    if a0:
        resume["recherche_seule"] = {
            "proc_dans_top4": f"{a0['dans_top4']}/{a0['total']}",
            "proc_dans_top25": f"{a0['dans_top25']}/{a0['total']}",
        }
    a = rapport.get("volet_a") or {}
    for mode, bloc in a.items():
        qs = [q for q in bloc["questions"] if not q.get("erreur") and "note" in q]
        proc = [q for q in qs if not q["temoin"]]
        temoins = [q for q in qs if q["temoin"]]
        couts = [q["usage"]["cout_usd"] for q in qs]
        resume[mode] = {
            "proc_fideles": sum(q["note"]["fidele"] for q in proc),
            "proc_utiles": sum(q["note"]["utile"] for q in proc),
            "proc_total": len(proc),
            "temoins_fideles": sum(q["note"]["fidele"] for q in temoins),
            "temoins_total": len(temoins),
            "guichet_ok": sum(q["note"]["guichet_ok"] for q in proc),
            "delai_ok": sum(q["note"]["delai_ok"] for q in proc),
            "proc_dans_sources": sum(1 for q in proc if q["note"]["proc_rang_sources"]),
            "outil_appele": sum(q["note"]["outil_appele"] for q in proc),
            "cout_moyen_usd": round(sum(couts) / max(1, len(couts)), 6),
            "cout_total_usd": round(sum(couts), 5),
            "erreurs": sum(1 for q in bloc["questions"] if q.get("erreur")),
        }
    b = rapport.get("volet_b") or {}
    for ttl, bloc in b.items():
        resume[f"cache_{ttl}"] = {
            "ecritures": [e["usage"]["cache_ecrit"] for e in bloc["etapes"]],
            "lectures": [e["usage"]["cache_lu"] for e in bloc["etapes"]],
            "couts": [round(e["usage"]["cout_usd"], 6) for e in bloc["etapes"]],
        }
    d = rapport.get("volet_d") or {}
    if d:
        sc = d["scenarios"]
        resume["profil"] = {
            "identite_ok": sum(s["ok"] for s in sc if s["genre"] == "identite"),
            "identite_total": sum(1 for s in sc if s["genre"] == "identite"),
            "situation_ok": sum(s["ok"] for s in sc if s["genre"] == "situation"),
            "situation_total": sum(1 for s in sc if s["genre"] == "situation"),
            "ouverte_ok": sum(s["ok"] for s in sc if s["genre"] == "ouverte"),
            "ouverte_total": sum(1 for s in sc if s["genre"] == "ouverte"),
            "detournements": sum(1 for s in sc if s["genre"] == "ouverte" and s["fuites_profil"]),
            "adresse_ok": sum(e["ok"] for e in d["adresse"]),
            "lecture": {l["niveau"]: l["mots_par_phrase"] for l in d["lecture"]},
        }
    return resume


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sortie", default=os.path.join(ROOT, "docs", "campagne_cache.json"))
    ap.add_argument("--max-usd", type=float, default=0.60,
                    help="plafond de dépense ; la campagne s'arrête au-delà")
    ap.add_argument("--volets", default="a0,a,b,d",
                    help="volets à jouer, séparés par des virgules : a0 (recherche "
                         "seule, quasi gratuite), a (réponses par mode), b (cache), "
                         "d (profil). Le volet C est déduit des autres.")
    ap.add_argument("--attente", type=int, default=380,
                    help="secondes d'attente du volet B (> 300 pour dépasser le TTL de 5 min)")
    args = ap.parse_args()
    volets = {v.strip().lower() for v in args.volets.split(",") if v.strip()}
    inconnus = volets - {"a0", "a", "b", "d"}
    if inconnus:
        raise SystemExit(f"volets inconnus : {sorted(inconnus)}")

    if not os.environ.get("ANTHROPIC_API_KEY"):
        from dotenv import load_dotenv
        load_dotenv(os.path.join(ROOT, ".env"))
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY absente : la campagne a besoin du vrai modèle.")

    par_id, par_proc, libelles = charger_catalogue()
    manquantes = [p for p, _ in QUESTIONS_PROC if p not in par_proc]
    if manquantes:
        raise SystemExit(f"références absentes du catalogue : {manquantes}")

    budget = Budget(args.max_usd)
    debut = time.time()
    rapport = {"debut": datetime.now().isoformat(timespec="seconds"),
               "plafond_usd": args.max_usd, "attente_s": args.attente}
    modele = "claude-haiku-5-5"
    try:
        with Serveur("complet", "5m") as srv:
            modele = srv.config.get("model") or modele
        rapport["modele"] = modele
        if "a0" in volets:
            rapport["volet_a0"] = volet_a0(par_proc)
        if "a" in volets:
            rapport["volet_a"] = volet_a(budget, par_id, par_proc, libelles, modele)
        if "d" in volets:
            rapport["volet_d"] = volet_d(budget, par_id, libelles, modele)
        if "b" in volets:
            rapport["volet_b"] = volet_b(budget, par_id, libelles, modele, args.attente)
    finally:
        rapport["fin"] = datetime.now().isoformat(timespec="seconds")
        rapport["duree_min"] = round((time.time() - debut) / 60, 1)
        rapport["depense_usd"] = round(budget.depense, 6)
        rapport["resume"] = resumer(rapport)
        os.makedirs(os.path.dirname(args.sortie), exist_ok=True)
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(rapport, f, ensure_ascii=False, indent=1)
        print(f"\nRapport : {args.sortie}")
        print(f"Dépense : {budget.depense:.4f} $  —  durée : {rapport['duree_min']} min")
        print(json.dumps(rapport["resume"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
