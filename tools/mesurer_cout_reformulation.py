# -*- coding: utf-8 -*-
"""Coût réel de la reformulation, mesuré question par question.

Ne suppose aucun tarif : utilise le compteur et la table de prix du projet
(`usage.UsageMeter`, `usage.MODEL_PRICES`), donc les mêmes chiffres que la
facturation de l'application. Deux postes par question reformulée :

  - un appel Claude Haiku (`expand_query`), compté par `add_claude` sur l'objet
    `usage` réel renvoyé par l'API ;
  - trois embeddings Jina de plus (les trois variantes), comptés par `add_jina`
    sur le nombre de jetons réel renvoyé par Jina.

Le vecteur de la question directe est calculé dans les deux cas : il n'entre
donc pas dans le surcoût.

À lancer depuis la racine du projet :

    python tools/mesurer_cout_reformulation.py [--echantillon N]

Reformule de force toutes les questions mesurées, quel que soit le seuil en
vigueur : le but est de connaître le prix d'une reformulation, pas celui du
réglage du jour. Dernier relevé dans
tests/rag_eval/resultats/cout_reformulation_2026-12-09.txt.
"""
import argparse
import io
import json
import os
import sys

os.environ.setdefault("JWT_SECRET_KEY", "cout-reformulation-mesure-seule-32-cars")
sys.path.insert(0, os.path.abspath("."))

for flux in (sys.stdout, sys.stderr):
    if hasattr(flux, "reconfigure"):
        flux.reconfigure(encoding="utf-8", errors="replace")

import amiin_api as api
import usage as usage_meter
from anthropic import Anthropic
from usage import UsageMeter


def _cle(nom):
    valeur = os.environ.get(nom)
    if valeur:
        return valeur
    for ligne in io.open(".env", encoding="utf-8", errors="replace"):
        ligne = ligne.strip()
        if ligne.startswith(nom + "="):
            return ligne.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def main():
    parseur = argparse.ArgumentParser()
    parseur.add_argument("--echantillon", type=int, default=0,
                         help="ne mesurer que les N premières questions (0 = toutes)")
    args = parseur.parse_args()

    api.embed_api_key = _cle("VOYAGE_API_KEY" if api.EMBED_PROVIDER == "voyage" else "JINA_API_KEY")
    api.claude_client = Anthropic(api_key=_cle("ANTHROPIC_API_KEY"))

    jeu = json.load(io.open("tests/rag_eval/questions.json", encoding="utf-8"))
    questions = jeu["questions"]
    if args.echantillon:
        questions = questions[:args.echantillon]

    print("Modele de reformulation : %s" % api.EXPAND_MODEL)
    prix = usage_meter._model_price(api.EXPAND_MODEL)
    print("Tarif applique (table du projet) : %s $/M entree, %s $/M sortie"
          % (prix["input"], prix["output"]))
    print("Tarif Jina : %s $/M jetons" % usage_meter._env_float("JINA_USD_PER_MILLION", 0.05))
    print("Seuil actuel de reformulation : %d caracteres" % api.LONGUEUR_MIN_REFORMULATION)
    print()

    compteur = UsageMeter()
    jetons_haiku_in = jetons_haiku_out = jetons_jina = 0
    echecs = 0

    # `expand_query` avale l'objet usage ; on le capte au passage par
    # `_log_usage`, que la fonction appelle avec l'usage reel.
    vrai_log = api._log_usage
    captures = []

    def log_capte(usage, label=""):
        captures.append(usage)
        return vrai_log(usage, label)

    api._log_usage = log_capte

    declenchees_55 = 0
    for i, q in enumerate(questions, 1):
        question = q["q"]
        if api._should_expand(question):
            declenchees_55 += 1
        captures.clear()
        variantes = api.expand_query(question, meter=compteur)
        if len(variantes) <= 1:
            echecs += 1
        for u in captures:
            jetons_haiku_in += u.input_tokens
            jetons_haiku_out += u.output_tokens
        extras = [v for v in variantes[1:] if v.strip()]
        if extras:
            _, jetons = api._embed_batch(extras)
            compteur.add_jina(jetons)
            jetons_jina += jetons
        if i % 25 == 0:
            print("  %d/%d questions mesurees..." % (i, len(questions)))

    api._log_usage = vrai_log

    n = len(questions)
    print()
    print("Mesure sur %d questions (reformulation forcee sur toutes)" % n)
    if echecs:
        print("  reformulations echouees (degradation propre) : %d" % echecs)
    print("  declenchees par la regle actuelle des 55 caracteres : %d / %d" % (declenchees_55, n))
    print()
    print("  jetons Haiku  : %d en entree, %d en sortie (moyenne %.0f + %.0f par question)"
          % (jetons_haiku_in, jetons_haiku_out, jetons_haiku_in / n, jetons_haiku_out / n))
    print("  jetons Jina   : %d pour les variantes (moyenne %.0f par question)"
          % (jetons_jina, jetons_jina / n))
    print()
    cout_total = compteur.cost_usd
    print("  SURCOUT TOTAL : %.4f $ pour %d questions" % (cout_total, n))
    print("  soit %.6f $ par question, ou %.3f $ pour 1 000 questions"
          % (cout_total / n, 1000 * cout_total / n))
    print()
    for volume in (1000, 5000, 20000, 100000):
        print("    %7d questions reformulees -> %7.2f $" % (volume, volume * cout_total / n))


if __name__ == "__main__":
    main()
